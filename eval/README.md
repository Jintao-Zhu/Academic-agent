# Academic Agent 评测系统 (Evaluation Pipeline)

> "无 Eval，不 AI" —— 没有科学的评测体系，再聪明的算法也是纸上谈兵。

这是一套完整的**自动化 + 人工相结合的 AI 质量评测闭环**，帮助你从"玩具系统"升级为"生产级工具"。

## 📋 系统组成

```
eval/
├── golden_dataset.json       # 🏆 黄金评测集 (10-20篇标注论文 + 标准答案)
├── metrics.py               # 📊 评测指标定义 (ExtractionScore, RAGMetrics 等)
├── run_eval.py              # 🚀 主评测脚本 (自动化评测流程)
├── error_patterns.md        # 🔍 错误模式追踪与修复指南
├── config.py                # ⚙️  评测配置文件
├── reports/                 # 📈 历史报告存档
└── README.md                # 📖 本文件
```

## 🎯 核心理念

### 为什么需要评测系统？

```
❌ 错误做法：
  1. 手工选几篇论文，在界面上点点试试
  2. 看着 DEMO 跑通了，就觉得大功告成
  3. 用户反馈幻觉、错误时，才发现系统质量这么差
  → 信用破产，用户流失

✅ 正确做法：
  1. 精心挑选 10-20 篇"黄金标准"论文
  2. 人工编制每篇的标准答案 (Ground Truth)
  3. 建立自动化评测脚本，修改代码后一键验证
  4. 轨迹式跟踪每次修改的效果，避免回归
  → 信心十足，产品可靠
```

## 🚀 快速开始

### 1️⃣ 查看黄金评测集

```bash
# 查看有多少篇标注论文、各维度的标准答案
cat eval/golden_dataset.json | jq '.papers | length'
# 输出: 10 (当前已标注 10 篇，可继续扩展)

# 查看单篇论文的标准答案
cat eval/golden_dataset.json | jq '.papers[0]'
```

### 2️⃣ 运行快速评测（推荐用于本地开发）

```bash
# 快速模式：仅评测前 3 篇论文（2-3 分钟）
python eval/run_eval.py --mode quick --report-dir eval/reports

# 输出示例：
# ====== 评测报告 ======
# 📊 4D 抽取:
#   平均准确率: 82.5%
#   [g_001] 85.2%
#   [g_002] 78.3%
#   [g_003] 83.5%
#
# 💬 RAG 系统:
#   平均评分: 87.1%
#   防幻觉率: 95.3%
#
# 🏆 系统总体评分: 84.8%
# 质量等级: 🟡 测试级 (Beta)
```

### 3️⃣ 运行完整评测（上线前必做）

```bash
# 完整模式：评测全部黄金集（10-15 分钟）
python eval/run_eval.py --mode full --output json

# 输出示例：
# eval/reports/report_full_20240322_143000.json
```

### CI 质量门禁

```bash
# 总分低于 0.80 时退出码为 2，适合 CI 阻止回归合入
python eval/run_eval.py --mode ci --fail-under 0.80 --report-dir eval/reports
```

### 4️⃣ 查看历史报告 & 对比

```bash
# 列出所有历史报告
ls -lh eval/reports/

# 对比最近两次报告的评分变化
python eval/compare_reports.py \
  eval/reports/report_v1_84.5.json \
  eval/reports/report_v2_87.2.json \
  --fail-on-regression 0.05
# 输出: ✅ 提升 2.7% (从 84.5% → 87.2%)
```

### Pytest 分层命令

```bash
# 快速本地检查
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -m "(unit or api) and not slow and not network" -q

# 集成测试
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -m "integration and not slow and not network" -q

# 完整测试
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests -q
```

## 📊 评测指标详解

### 🔹 4D 抽取质量

#### Accuracy（准确率）
- **定义**: 提取的内容是否与标准答案一致
- **计算**: 内容相关性 (简化: 词汇重叠度)
- **目标**: > 85%

#### Provenance Precision（溯源精准度）
- **定义**: 提供的页码 + 节点 ID 是否精确指向目标段落
- **计算**: 页码正确率 × 节点 ID 正确率
- **目标**: > 95%

#### Quote Exactness（原文准确性，防幻觉）
- **定义**: Quote 是否是论文中**逐字相同**的原话
- **计算**: 原文字符匹配度
- **目标**: > 90%
- **🚨 关键**: 这是防止 LLM 幻觉的直接证据

### 🔹 RAG 系统质量（RAG 三元组评价体系）

#### Context Relevance（上下文相关性）
- **定义**: 检索器召回的文本是否包含回答问题所需的必需信息
- **计算**: 必需关键词在检索结果中的覆盖率
- **目标**: > 85%
- **反映**: 向量检索 (Embedding + Vector DB) 的质量

#### Groundedness（防幻觉）
- **定义**: LLM 的回答是否 100% 基于检索文本，没有自己加戏
- **计算**: 答案词汇中有多少来自检索文本
- **目标**: > 90%
- **🚨 关键**: 防止 LLM 虚构信息

#### Answer Relevance（回答相关性）
- **定义**: 回答是否真的解决了用户的问题
- **计算**: 问题关键词在答案中的覆盖率
- **目标**: > 80%

### 综合评分公式

```
系统总评 = 
  0.4 × 平均抽取精准度
  + 0.4 × 平均RAG评分
  + 0.2 × Gap分析评分
```

### 质量等级划分

| 等级 | 分数 | 状态 | 行动 |
|------|------|------|------|
| 🟢**Production** | 85-100% | 可用于生产 | 继续优化 |
| 🟡**Beta** | 70-84% | 测试阶段 | 需修复主要问题 |
| 🔴**Alpha** | 50-69% | 开发阶段 | 需大幅改进 |
| ❌**Prototype** | <50% | 原型级 | 不建议使用 |

## 🔧 修复工作流程

### 当发现问题时：

```bash
# 1️⃣ 运行评测，看哪里出问题了
python eval/run_eval.py --mode quick
# 输出: Quote Exactness 只有 65%（检测到幻觉！）

# 2️⃣ 查阅错误模式库
cat eval/error_patterns.md | grep -A 20 "H001"
# 看到: RAG 幻觉根因 → 拒答机制失效

# 3️⃣ 按修复方案修改代码
# 编辑 backend/services/rag_service.py
# 升级 RAG_PROMPT，添加拒答规则

# 4️⃣ 再次评测，验证修复效果
python eval/run_eval.py --mode quick
# 输出: Quote Exactness 从 65% → 88%（✅ 成功！）

# 5️⃣ 提交修改
git add backend/services/rag_service.py
git commit -m "fix: 修复 H001 - RAG 幻觉，防幻觉率 65% → 88%"
```

## 📈 错误模式快速导航

常见问题及修复方案，见 [error_patterns.md](error_patterns.md)：

| 代码 | 问题 | 修复难度 | 预期提升 |
|------|------|---------|---------|
| **E001** | 溯源错位（页码差） | ⭐⭐⭐ | 0.7→0.95 |
| **E002** | Method 包含 Baseline | ⭐⭐ | 0.65→0.88 |
| **H001** | RAG 幻觉 | ⭐⭐⭐ | 0.65→0.95 |
| **C001** | Quote 信息断裂 | ⭐⭐ | 0.7→0.92 |
| **G001** | Gap 空泛化 | ⭐⭐ | 0.5→0.8 |

👉 点击问题代码，查看详细修复指南和代码示例！

## 🏗️ 扩展黄金评测集

当前有 10 篇标注论文。要添加更多：

### 步骤 1: 选择代表性论文

```
选样策略（覆盖边界情况）：

【排版变体】
- 单栏标准版
- 双栏版
- 含大量图表的版面
- 老旧扫描版（测试 OCR）

【学科变体】
- 偏理论推导（公式多）
- 偏工程实现（实验多）
- 综述类文章

【难度变体】
- 简单模式：明确写了 "The problem we solve is..."
- 困难模式：通篇散落，需要总结概括
```

### 步骤 2: 人工标注

```json
{
  "paper_id": "g_004",
  "title": "新论文标题",
  "ground_truth": {
    "problem": {
      "text": "完整描述",
      "quote": "原文 Quote",
      "page": 1,
      "node_id": "section_id",
      "full_text_chunk": "... (整个段落，用于防幻觉检查)"
    },
    ...
  },
  "qa_pairs": [
    {
      "question": "问题1",
      "answer": "标准答案",
      "required_pages": [1, 2],
      "required_chunks": ["关键词1", "关键词2"]
    }
  ]
}
```

### 步骤 3: 添加到黄金集

```bash
# 编辑 golden_dataset.json
vim eval/golden_dataset.json

# 添加新论文到 papers[] 数组

# 验证 JSON 格式
python -m json.tool eval/golden_dataset.json > /dev/null

# 运行评测（会自动包括新论文）
python eval/run_eval.py --mode full
```

## 🔄 CI/CD 集成

### GitHub Actions 示例

```yaml
# .github/workflows/eval.yml
name: Evaluation Pipeline

on: [push, pull_request]

jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run evaluation
        run: python eval/run_eval.py --mode ci --output json
      
      - name: Check results
        run: |
          python eval/check_thresholds.py eval/report_latest.json
          # 如果任何指标不达标，exit 1
      
      - name: Upload report
        uses: actions/upload-artifact@v3
        with:
          name: eval-report
          path: eval/reports/
```

每一次 PR 的修改都会自动评测，防止质量回归！

## 💡 高级用法

### 自定义评测脚本

```python
from eval.run_eval import EvaluationPipeline
from eval.metrics import ExtractionScore, DimensionType

# 1. 初始化
pipeline = EvaluationPipeline()

# 2. 运行评测
report = pipeline.run_evaluation(mode='quick')

# 3. 访问结果
print(f"提取准确率: {report.avg_extraction_score:.2%}")
print(f"RAG防幻觉率: {report.avg_rag_score:.2%}")

# 4. 自定义后处理
if report.avg_extraction_score < 0.80:
    print("⚠️  警告：准确率过低，需要修复")
    for metric in report.extraction_metrics:
        if metric.overall_score < 0.75:
            print(f"  - {metric.paper_id}: {metric.overall_score:.2%}")

# 5. 保存报告
pipeline.save_report(report, output_format='json')
```

### 监控面板集成

```python
# 上传报告到监控系统
from eval.uploader import upload_to_dashboard

pipeline.save_report(report)
upload_to_dashboard(
    report=report,
    dashboard_url="https://eval.yourdomain.com",
    api_key="YOUR_API_KEY"
)
```

## 📚 建议的评测频率

```
开发阶段:
  - 每次修改完 Prompt → python eval/run_eval.py --mode quick
  
测试阶段:
  - 每天下班前 → python eval/run_eval.py --mode full
  - 存档报告，对比趋势

上线前:
  - 完整评测至少 3 次
  - 系统总评分 ≥ 85%
  - 没有 Critical 级错误

上线后:
  - 每周基准线评测（与生产数据对标）
  - 及时响应用户反馈的新问题
```

## 🎓 参考文献

这套评测体系参考了业界最佳实践：

- **RAG 评估**: Gao et al., 2023 - "[Retrieval-Augmented Generation for Large Language Models](https://arxiv.org/abs/2005.11401)"
- **防幻觉**: Wang et al., 2023 - "[On Hallucination and Predictive Uncertainty in Conditional Language Generation](https://arxiv.org/abs/2210.03543)"
- **LLM 评测**: Liang et al., 2022 - "[Holistic Evaluation of Language Models](https://crfm.stanford.edu/helm/)"

## 🚨 常见问题 (FAQ)

**Q: 黄金评测集太小了，只有 10 篇论文，代表性够吗？**

A: 够！精而小 > 大而杂。10-20 篇精心标注的"边界论文"，比 100 篇随意标注的更有价值。随着系统成熟，再扩展到 50-100 篇。

**Q: 评测脚本运行很慢，怎么优化？**

A: 用 `--mode quick` 进行本地开发迭代，只在 PR 或上线前用 `--mode full`。

**Q: 评分一直上不了 85%，怎么办？**

A: 按优先级修复错误模式。从 Critical 级开始 (H001, E002)，这两个通常能直接提升 10-15%。

**Q: 报告应该保留多久？**

A: 至少 3 个月，或保留最近 30 次报告。用来追踪长期趋势。

---

**更新时间**: 2026-03-22
**维护者**: Academic Agent Team
**反馈**: Issues 或 Discussions
