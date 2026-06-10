# 错误模式追踪与修复指南

> 本文档记录系统在长期运行中发现的质量问题、根因分析和修复方案。
> 每次修改 Prompt 或算法后，请通过 `python eval/run_eval.py` 验证修复效果。

## 📊 错误模式分类体系

### 一级分类
- **抽取准确率低** (Extraction Accuracy)
- **溯源偏离** (Provenance Deviation)
- **防幻觉失效** (Hallucination)
- **检索召回失败** (Retrieval Failure)
- **空泛化输出** (Vague Output)

---

## 🔴 高优先级问题

### 问题 E001: 溯源错位
**表现:** 抽取的 Quote 正确，但 Page 标错了（页码偏差 1-3 页）

**根因分析:**
```
PDF 解析器（PyMuPDF）的局限性：
- 双栏布局时，page metadata 标签丢失
- 复杂排版（表格、图表）导致重新分页计算
- 扫描版 PDF （OCR后）的页码对齐不精确
```

**修复方案:**
```python
# 文件: backend/services/pdf_parser.py
# 优化方案：在每个 chunk 入库前，强制附加确定的 page_number

def _assign_page_numbers_to_chunks(chunks: List[str], pdf_path: str) -> List[Dict]:
    """
    使用精确的页码映射，而非依赖 PDF metadata
    """
    # 方案A (推荐): 基于字符位置映射回源 PDF
    page_mapping = _build_character_position_to_page_map(pdf_path)
    
    # 方案B: 使用规则引擎纠正
    for chunk in chunks:
        chunk['page_number'] = _infer_page_from_content(chunk, page_mapping)
    
    return chunks
```

**验证方式:**
```bash
python eval/run_eval.py --mode extraction
# 检查输出中的 provenance_precision 是否 >= 0.95
```

**修复难度:** ⭐⭐⭐ (中等)
**预期效果:** provenance_precision 从 0.7 → 0.95

---

### 问题 E002: Method 提取误包含 Baseline
**表现:** 系统提取的 Method 包含了论文对比的 Baseline 方法

**根因分析:**
```
LLM Prompt 的约束力不足：
- Prompt 没有明确要求"仅提取本论文的Method"
- LLM 容易将所有出现的技术都提取出来
- 缺少 Evidence Pattern 匹配（如"我们提出的..."）
```

**修复方案:**

```python
# 文件: backend/services/llm_client.py
# 升级 extraction prompt

EXTRACTION_PROMPT_V2 = """
你的任务是从学术论文中抽取四个维度的信息：Problem、Method、Datasets 和 Metrics。

【关键约束】
1. ⚠️  Method 必须是**本论文新提出的方法**，不包含对比的 Baseline。
   识别特征词：
   - 肯定因素: "我们提出", "我们的方法", "本文提议", "我们开发"
   - 否定因素: "基线", "相比之下", "虽然...但", "旧方法"
   
2. 每个维度必须有明确的页码和引用原文。

3. Quote 必须是论文中**逐字相同**的文字，不允许改写或总结。

【输出格式】
{
  "problem": {
    "text": "<完整描述>",
    "quote": "<原文 Quote>",
    "page": <页码>,
    "node_id": "<节点 ID>"
  },
  ...
}
"""

def extract_4d(self, text: str, page_texts: list, nodes: list):
    # 改进方案：
    # 1. First Pass: 用规则引擎识别 Method 的开始位置
    method_start_patterns = [
        r"we propose",
        r"our method",
        r"我们的方法",
        r"本文提议"
    ]
    
    # 2. Second Pass: 调用 LLM 时带上这个 hint
    prompt = EXTRACTION_PROMPT_V2 + f"\n【文中 Method 起点提示】方法部分从:'...{found_start}...' 开始"
    
    # 3. 后处理：过滤掉 Baseline 标记的部分
    result = self.llm.extract(prompt)
    result = self._filter_baseline_methods(result)
    
    return result
```

**验证方式:**
```bash
python eval/run_eval.py --mode extraction
# 查看 golden_dataset.json 中的 edge_case E002 评分
```

**修复难度:** ⭐⭐ (简单)
**预期效果:** accuracy 从 0.65 → 0.88

---

### 问题 H001: RAG 幻觉（使用预训练知识回答）
**表现:** 用户问了论文库中没提到的问题，AI 还是用预训练知识胡编乱造

**根因分析:**
```
RAG Prompt 的拒答机制失效：
- Prompt 没有明确的"找不到就拒答"规则
- LLM 的默认行为是尽量回答
- 缺少外壳检查（confidence threshold）
```

**修复方案:**

```python
# 文件: backend/services/rag_service.py

RAG_PROMPT_V2 = """
你是一个严谨的不知道就说不知道的研究助手。

【绝对规则】
如果你在下面的【参考片段】中**找不到**充分的证据回答问题，
必须严格回复：
   "未在当前文献库中找到相关支撑，建议添加更多论文或提问方式调整"

禁止使用任何你的预训练知识来补充答案！

【参考片段】
{context}

【用户问题】
{question}

【你的回答】（如果无法从参考片段中完全回答，必须拒答）
"""

class RAGQuerier:
    def query(self, question: str, context_paper_ids: list) -> tuple:
        # 1. 检索
        retrieved = self._retrieve(question, context_paper_ids)
        
        # 2. 如果检索结果太少，直接拒答
        if len(retrieved) < 2:
            return ("未在当前文献库中找到相关支撑", retrieved)
        
        # 3. LLM 回答
        answer = self.llm.query(RAG_PROMPT_V2.format(
            context='\n'.join([r['text'] for r in retrieved]),
            question=question
        ))
        
        # 4. 后处理：检测拒答标志
        if "未在当前文献库" in answer:
            return (answer, retrieved)
        
        # 5. 置信度检查：如果回答超出检索范围太多，标记警告
        confidence = self._check_answer_confidence(answer, retrieved)
        if confidence < 0.7:
            logger.warning(f"[高风险回答] 置信度仅 {confidence:.1%}: {answer[:50]}...")
            answer = f"⚠️ [低置信度] {answer}"
        
        return (answer, retrieved)
    
    def _check_answer_confidence(self, answer: str, retrieved: list) -> float:
        """检查答案的置信度（0-1）"""
        # 简单实现：答案中的词汇有多少来自检索结果
        answer_words = set(answer.lower().split())
        retrieved_words = set()
        for r in retrieved:
            retrieved_words.update(r['text'].lower().split())
        
        overlap = len(answer_words & retrieved_words) / len(answer_words) if answer_words else 0
        return overlap
```

**验证方式:**
```bash
python eval/run_eval.py --mode rag
# 检查 groundedness 是否 >= 0.9（防幻觉率 > 90%）
```

**修复难度:** ⭐⭐⭐ (中等)
**预期效果:** groundedness 从 0.65 → 0.95

---

### 问题 H002: RAG 召回命中但证据排序靠后
**表现:** 正确证据存在于向量库，但排序在 Top-K 之外，回答引用了较弱或无关片段。

**根因分析:**
```
- 查询词与论文中的术语不一致，例如“泛化” vs “out-of-distribution”
- hash embedding 或轻量 embedding 的语义召回能力有限
- 表格、图注、OCR 文本未被纳入或权重不足
- KG 命中与向量命中没有合并排序
```

**修复方案:**
```python
# 文件: backend/services/rag_service.py
# 1. 保留 hybrid 检索：vector_score + lexical_score
# 2. 针对 table/figure 增加 source_type 过滤和权重
# 3. 对 KG 命中的实体相关片段做 rerank boost
# 4. 在前端展示 retrieval_stats，定位是召回不足还是阈值过严
```

**验证方式:**
```bash
python eval/run_eval.py --mode rag --report-dir eval/reports
python eval/compare_reports.py eval/reports/base.json eval/reports/current.json --fail-on-regression 0.05
```

**修复难度:** ⭐⭐⭐ (中等)
**预期效果:** context_relevance 稳定提升，RAG 答案减少“证据不足”的误拒答。

---

### 问题 E003: 结构化抽取结果可读但综述不可用
**表现:** 4D 抽取字段有内容，但报告生成只复述表格，缺少研究脉络、方法分类和有引用的综合判断。

**根因分析:**
```
- 报告生成直接拼模板，缺少 evidence bundle 到段落的综合生成步骤
- 引用编号与段落结论没有强绑定
- 缺少章节级质量检查，LLM 可能忘记引用来源
```

**修复方案:**
```python
# 文件: backend/services/report_service.py
# 1. 先构造 Evidence Bundle：paper metadata + 4D extraction + KG facts + citations
# 2. 调用 LLM 生成章节 JSON sections
# 3. 保留结构化对比表作为附录，而非主体
# 4. 后处理检查每节是否含引用；缺失时追加“证据来源”
```

**验证方式:**
```bash
python eval/run_eval.py --mode quick --report-dir eval/reports
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests/test_report_api.py -q
```

**修复难度:** ⭐⭐ (简单)
**预期效果:** 报告从“资料汇总”升级为“可审阅综述草稿”。

---

## 🟡 中优先级问题

### 问题 C001: Chunking 策略导致信息断裂
**表现:** 抽取的 Quote 只有一半，句子被从中间切断

**根因分析:**
```
当前分块策略：
- 固定字符数切分 (e.g., 512 chars/chunk)
- 不考虑语义边界
- 导致重要语句被分割到两个 chunk
```

**修复方案:**

```python
# 文件: backend/services/pdf_parser.py

def intelligent_chunking(text: str, strategy: str = 'semantic') -> List[str]:
    """
    智能分块：
    - semantic: 按段落（\n\n）和句子（。/！/?）切分
    - sliding: 引入 overlap 以保证上下文完整性
    """
    if strategy == 'semantic':
        # 步骤：先按段落切，再按句子切
        paragraphs = text.split('\n\n')
        chunks = []
        
        for para in paragraphs:
            sentences = re.split(r'([。！？！\n]+)', para)  # 保留分隔符
            current_chunk = ""
            
            for sent in sentences:
                if len(current_chunk) + len(sent) < 1000:  # 加大 chunk size
                    current_chunk += sent
                else:
                    if current_chunk:
                        chunks.append(current_chunk)
                    current_chunk = sent
            
            if current_chunk:
                chunks.append(current_chunk)
        
        # 引入 overlap（20% 重叠）
        chunks_with_overlap = []
        for i, chunk in enumerate(chunks):
            if i > 0:
                # 保留前一个 chunk 的后 20%
                overlap = chunks[i-1][-200:]  # 简化为最后 200 字
                chunks_with_overlap.append(overlap + chunk)
            else:
                chunks_with_overlap.append(chunk)
        
        return chunks_with_overlap
    
    return text.split('\n\n')
```

**修复难度:** ⭐⭐ (简单)
**预期效果:** quote_exactness 从 0.7 → 0.92

---

### 问题 G001: Gap 分析空泛化
**表现:** AI 输出"未来可在更大数据集验证"这类废话

**根因分析:**
```
Gap Analysis Prompt 缺少具体约束：
- 没有要求"必须与对比矩阵挂钩"
- LLM 的通用废话发作
- 缺少实例驱动提示（Few-shot examples）
```

**修复方案:**

```python
# 文件: backend/services/gap_analysis.py

GAP_ANALYSIS_PROMPT_V2 = """
你需要基于对比矩阵，识别研究空白。

【强制约束】
1. 每个 Gap 必须明确指出**两篇或以上论文在哪个维度的差异**
   格式：
   - 论文A 在 [维度] 上的不足：[具体问题]
   - 论文B [维度] 上虽然有改进，但仍然 [具体问题]
   → 因此 Gap：[具体可行的方向]

2. 禁止使用如下空泛表述：
   ❌ "未来可以..."
   ❌ "可以尝试..."
   ❌ "在更大数据集上验证"
   ✅ "相比论文A使用的ImageNet，应该尝试在[具体数据集]上验证"

3. 必须引用对比矩阵中的具体数据对比

【对比矩阵】
{matrix_data}

【识别到的 Gaps】
"""

def analyze_gaps(self, matrix: MatrixData) -> List[Gap]:
    prompt = GAP_ANALYSIS_PROMPT_V2.format(
        matrix_data=self._format_matrix_for_prompt(matrix)
    )
    
    gaps = self.llm.analyze(prompt)
    
    # 后处理：过滤空泛化内容
    filtered_gaps = [
        g for g in gaps 
        if not self._is_vague(g.description)
    ]
    
    return filtered_gaps

def _is_vague(self, text: str) -> bool:
    """检查是否是空泛化表述"""
    vague_patterns = [
        r"未来可以",
        r"可以尝试",
        r"更大.*数据集",
        r"未来工作",
        r"值得研究"
    ]
    
    for pattern in vague_patterns:
        if re.search(pattern, text):
            logger.warning(f"检测到空泛化: {text[:50]}...")
            return True
    
    return False
```

**修复难度:** ⭐⭐ (简单)
**预期效果:** specificity 从 0.5 → 0.8

---

## 🟢 低优先级问题

### 问题 D001: Datasets 识别错误率高
**表现:** "我们使用 ImageNet" → 提取成 "ImageNet dataset"，但漏掉了使用的任务

**根因分析:**
```
Datasets 维度的定义模糊：
- 是只写数据集名称，还是包括任务？
- 没有模板规范
```

**修复方案:**

```python
# 强化 Ground Truth 中的 Datasets 定义：
# 格式: [数据集名称] + [对应的评估任务/指标]

GOLDEN_DATASET 中：
"datasets": {
  "text": "ImageNet classification, COCO object detection",
  "quote": "ImageNet for classification and COCO for detection",
  "full_context": "we evaluate on ImageNet for image classification...",
  ...
}
```

---

## 📋 错误模式速查表

| 错误代码 | 表现 | 根因 | 修复方案 | 难度 | 预期提升 |
|---------|------|------|---------|------|---------|
| **E001** | 溯源错位（页码差 1-3） | PDF 解析弱 | 优化页码映射 | ⭐⭐⭐ | 0.7→0.95 |
| **E002** | Method 含 Baseline | Prompt 约束弱 | 升级 Prompt | ⭐⭐ | 0.65→0.88 |
| **C001** | Quote 信息断裂 | Chunking 过小 | 智能分块+overlap | ⭐⭐ | 0.7→0.92 |
| **H001** | RAG 幻觉 | 拒答机制失效 | 强化拒答规则 | ⭐⭐⭐ | 0.65→0.95 |
| **G001** | Gap 空泛化 | Prompt 示例少 | Few-shot examples | ⭐⭐ | 0.5→0.8 |
| **D001** | Datasets 混乱 | 定义模糊 | 规范模板 | ⭐ | 0.6→0.8 |

---

## 🔄 修复流程

每次修改后：

```bash
# 1. 快速验证（3篇论文）
python eval/run_eval.py --mode quick

# 2. 如果问题明显改进，运行完整评测
python eval/run_eval.py --mode full --output json

# 3. 对比报告
diff eval/report_20240101_120000.json eval/report_20240101_130000.json

# 4. 如果整体评分提升 > 5%，提交修改
git commit -m "fix: 修复 $(错误代码) - 提升评分从 X% 到 Y%"
```

---

## 📈 目标评分

| 指标 | 当前 | 目标 | 难度 |
|------|------|------|------|
| **抽取准确率** | TBD | > 85% | 高 |
| **溯源精准度** | TBD | > 95% | 中 |
| **防幻觉率** | TBD | > 90% | 高 |
| **系统总评** | TBD | > 80% | 中 |
| **质量等级** | Beta | Production | - |

---

**持续更新中...** 🚀

每个季度回顾一次此表，删除已修复的问题，添加新发现的问题。
