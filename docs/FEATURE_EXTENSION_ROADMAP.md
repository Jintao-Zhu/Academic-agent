# StructuraScholar 功能完善与拓展路线图

本文档整理当前系统可以继续完善、产品化和拓展的方向。目标是把系统从“可完成论文解析与分析”推进到“可持续支持一个完整研究项目”的工作台。

## 当前能力基础

系统已经具备较完整的学术文献分析主干：

- 项目管理：创建、重命名、删除项目，按场景组织文献。
- 文献导入：支持本地 PDF、arXiv、DOI 导入。
- 论文解析：章节树、Markdown 原文、图表资源、OCR/Vision 辅助分析。
- 结构化抽取：Problem、Method、Datasets、Metrics 四维抽取，并保存证据。
- 跨文献分析：对比矩阵、Gap 分析、RAG 问答。
- 知识图谱：实体、事实声明、证据链接、冲突事实等后端模型已具备。
- 参考文献扩展：可从 References 中发现候选文献，并支持导入。
- 阅读体验：原文阅读、段落翻译、高亮、笔记、图表查看。
- 评测基础：`eval/` 目录已有黄金集、指标和评测脚本雏形。

从代码现状看，后端能力比前端暴露出来的能力更多，尤其是上下文记忆、项目级 KG、参考文献网络和评测闭环，适合作为后续重点。

## 优先级概览

| 优先级 | 方向 | 价值 | 建议投入 |
| --- | --- | --- | --- |
| P0 | 上下文记忆工作台 | 让 RAG 从单轮问答变成持续研究会话 | 高 |
| P0 | RAG 检索质量升级 | 直接提升问答可信度和可用性 | 高 |
| P1 | 项目级知识图谱 | 支持方法、数据集、指标、结果的结构化研究 | 高 |
| P1 | 综述/报告生成 | 把分析结果转化为可交付产物 | 中高 |
| P1 | 参考文献网络与滚雪球检索 | 扩大文献覆盖，形成研究脉络 | 中 |
| P2 | 领域知识库可编辑化 | 从固定方向模板升级为通用领域底座 | 中 |
| P2 | 图表/表格多模态深挖 | 提升表格、结果图、架构图的证据价值 | 中 |
| P2 | 评测与工程质量闭环 | 保证长期迭代不退化 | 中高 |

## 1. 上下文记忆工作台

### 当前基础

后端已经有会话状态、对话轮次、摘要、长期记忆和上下文构建接口：

- `backend/models.py`: `SessionState`、`ConversationTurn`、`ConversationSummary`、`MemoryItem`
- `backend/api/context_router.py`: `/api/context/*`
- `backend/services/context_manager.py`
- `backend/services/conversation_memory_service.py`
- `backend/services/memory_store.py`

前端当前 RAG 主要是页面内临时消息列表，还没有充分使用 `session_id` 和长期记忆能力。

### 可完善功能

- 研究会话列表：按项目保存多个研究会话。
- 会话恢复：进入项目后可继续上次的综述、对比、Gap 分析。
- 记忆面板：展示系统保存的结论、偏好、约束、阶段摘要。
- 用户可编辑记忆：支持置顶、删除、修改错误记忆。
- 上下文调试面板：展示本轮回答使用了哪些摘要、记忆和证据。
- 任务状态栏：显示当前任务类型，例如 QA、compare、gap_analysis、report。

### 落地步骤

1. 前端 RAG 请求增加稳定 `session_id`，并传入 `current_task_type`、`output_mode`、`language`、`constraints`。
2. 新增项目页侧栏或独立 Tab：展示 `/api/context/projects/{project_id}/memories`。
3. 新增会话状态接口客户端封装：读取 `/api/context/sessions/{session_id}/state`。
4. 给记忆增加前端操作能力：置顶、归档、删除。必要时补充后端 PATCH/DELETE 接口。
5. 在 RAG 回答中展示 `context_pack` 的可折叠调试信息。

## 2. RAG 检索质量升级

### 当前基础

系统已有项目级索引和问答接口：

- `backend/api/rag_router.py`
- `backend/services/rag_service.py`
- `backend/services/embedding_service.py`
- `backend/services/evidence_packer.py`

默认 embedding 是 hash 向量，适合本地开发和测试，但真实语义检索质量有限。代码已支持切换到 `sentence-transformers`。

### 可完善功能

- 默认推荐真实语义 embedding 配置。
- 增加 reranker：先向量召回，再交叉编码器或 LLM 轻量重排。
- 检索过滤：按论文、年份、章节、证据类型、图表类型过滤。
- 引用级回答：每个关键句后绑定来源片段。
- 拒答机制强化：证据不足时明确拒答，并展示缺失证据类型。
- 索引健康检查：显示每篇论文 chunk 数、embedding 模型、最后索引时间。
- 自动重建索引：论文解析、OCR、Vision 更新后自动刷新相关向量文档。

### 落地步骤

1. 设置页增加 Embedding provider/model 配置说明。
2. RAG Tab 展示 `retrieval_stats`，让用户知道是否命中向量和 KG。
3. 扩展 `RAGQueryRequest`：支持 paper_ids、year_range、source_type、section_filter。
4. 改造 `_vector_retrieve`，增加过滤与二阶段重排。
5. 在评测集中加入 RAG 防幻觉和召回质量用例。

## 3. 项目级知识图谱

### 当前基础

后端已经有 KG 实体、事实、证据链接、归一字典和冲突状态：

- `KGEntity`
- `KGStatement`
- `KGEvidenceLink`
- `KGCanonicalDictionary`

前端当前已有 `KGTab`，但主要围绕单篇论文展示，图谱布局和审核能力还比较基础。

### 可完善功能

- 项目级图谱：展示多篇论文之间的方法、任务、数据集、指标、结果关系。
- 实体合并：同一方法或数据集的别名归一，例如 Diffusion Policy / diffusion policy。
- 事实审核：candidate、trusted、rejected 的人工确认工作流。
- 冲突事实面板：展示同一方法在同一数据集/指标上的不一致结果。
- Benchmark 查询：按方法、数据集、指标检索结果。
- 图谱驱动 Gap：根据覆盖不足的任务、数据集、指标生成研究空白。
- 图谱导出：GraphML、JSON、CSV。

### 落地步骤

1. 补充项目级 KG 查询接口，例如 `/api/kg/projects/{project_id}/graph`。
2. 前端 KGTab 从单篇选择扩展为“项目视图 + 单篇视图”。
3. 增加 statement 审核接口：PATCH status、编辑 evidence、合并实体。
4. 把 KG 查询结果加入 RAG 回答中的显式引用区域。
5. 增加 KG 质量评测：实体归一准确率、事实证据覆盖率、冲突识别率。

## 4. 综述与报告生成

### 当前基础

系统已经可以得到对比矩阵、Gap 分析、RAG 证据和 KG 事实，具备生成综述草稿的必要素材。

### 可完善功能

- Literature Review 大纲生成。
- Related Work 分节生成。
- 方法对比段落生成。
- Gap 分析报告生成。
- Markdown、Word、LaTeX 导出。
- BibTeX/RIS 引用导出。
- 报告生成任务化：长任务可暂停、继续和重试。
- 报告证据检查：每段必须有来源，缺来源时标记为待补证据。

### 落地步骤

1. 新增 `report` 任务类型的后端服务。
2. 基于 matrix、gap、rag sources、kg statements 生成结构化 report outline。
3. 前端新增“报告生成”Tab。
4. 支持用户编辑大纲后再生成正文。
5. 导出 Markdown，并逐步补充 Docx/LaTeX。

## 5. 参考文献网络与滚雪球检索

### 当前基础

系统已经有参考文献解析、候选匹配、导入和引用边：

- `ParsedReference`
- `ReferenceCandidate`
- `ReferenceImportJob`
- `PaperReferenceEdge`
- `ReferenceImportDialog`

### 可完善功能

- 向前引用：从当前论文 References 扩展。
- 向后引用：查询引用当前论文的新论文。
- 去重合并：按 DOI、arXiv ID、标题相似度去重。
- 文献推荐：根据项目主题和已有论文推荐高相关候选。
- 引用网络图：展示项目内外论文引用关系。
- 导入策略：只导入元数据、下载 PDF、自动解析、自动 KG 构建。
- 文献池分层：seed papers、cited papers、citing papers、recommended papers。

### 落地步骤

1. 给引用边增加项目级图视图接口。
2. 扩展 scholarly client，支持 OpenAlex/Crossref/Semantic Scholar 的引用查询。
3. 前端新增“引用网络”视图。
4. 增加候选评分：主题相关度、年份、引用数、匹配置信度。
5. 支持批量导入与任务队列进度。

## 6. 领域知识库可编辑化

### 当前基础

当前领域知识库是项目级入口，但内容仍是固定的“具身智能机械臂”知识骨架。

### 可完善功能

- 领域模板管理：机械臂、FHE、医学影像、LLM Agent 等。
- 项目自定义概念：用户可新增、编辑、删除概念。
- 自动扩展：从项目论文中抽取新概念并建议加入知识库。
- 概念证据绑定：每个概念关联论文、段落、图表、外部资料。
- 领域术语表：中英文别名、缩写、定义、常见混淆。
- 概念学习路径：按先修关系组织知识。

### 落地步骤

1. 将静态 `DOMAIN_KB` 迁移到数据库表或 JSON 配置文件。
2. 新增概念、分类、来源、关系的 CRUD 接口。
3. 前端知识库页支持编辑模式。
4. 从 KGEntity 自动推荐可加入知识库的概念。
5. 在 RAG 中优先注入项目领域知识库定义。

## 7. 图表与表格多模态深挖

### 当前基础

系统已经抽取 Asset，并支持 Vision 分析、OCR 识别、图表证据入库。

### 可完善功能

- 表格转结构化数据：CSV/JSON 导出。
- 结果表识别：自动抽取 method、dataset、metric、score。
- 架构图解析：识别 pipeline、module、input/output。
- 图片问答：针对单张图提问。
- 图表加入 KG：从结果表生成 KGStatement。
- 图表加入 RAG：OCR、caption、vision summary 一起索引。
- 图表质量标记：识别失败、低清晰度、疑似重复图片。

### 落地步骤

1. OCR/Vision 更新后自动触发 `index_paper` 刷新图表向量。
2. 新增表格解析服务，优先处理 `asset_type=table`。
3. 增加“从图表生成事实”按钮。
4. 在论文详情页支持图片放大、复制 OCR、导出表格。
5. 评测图表事实抽取准确率。

## 8. 评测与工程质量闭环

### 当前基础

`eval/` 已经包含黄金集、指标、评测脚本和错误模式文档。但完整测试可能存在慢用例或外部依赖，需要分层管理。

### 可完善功能

- 测试分层：unit、api、integration、slow、network。
- CI 快速检查：每次提交运行单元测试和关键 API 测试。
- 夜间评测：跑完整黄金集，生成报告。
- Eval Dashboard：展示抽取、RAG、Gap、KG 的趋势分数。
- 回归样例库：每次修复问题都加入对应样例。
- 质量门禁：低于阈值时阻止发布。

### 落地步骤

1. 给 pytest 增加 marker，并把慢测试和网络测试分离。
2. `eval/run_eval.py` 输出标准 JSON 报告到 `eval/reports/`。
3. 增加报告对比脚本，显示指标变化。
4. 把 RAG 和抽取失败案例加入 `eval/error_patterns.md`。
5. 在 README 中补充推荐测试命令。

## 建议实施顺序

### 第一阶段：让系统能连续研究

- RAG 请求接入 `session_id`。
- 前端增加记忆/摘要/上下文面板。
- RAG 展示检索统计和证据包。
- 默认推荐真实 embedding 配置。

### 第二阶段：让系统能结构化比较

- 项目级 KG 图谱。
- KG statement 审核与冲突处理。
- Benchmark 查询与方法结果表。
- KG 增强 Gap 分析。

### 第三阶段：让系统能产出成果

- 综述大纲生成。
- Related Work 草稿生成。
- 报告导出。
- 引用网络和 BibTeX/RIS 导出。

### 第四阶段：让系统能稳定迭代

- 测试分层。
- 自动评测报告。
- 黄金集扩展。
- 质量门禁。

## 推荐近期任务清单

下面是一组适合近期直接进入开发的任务：

1. 在 `RagTab` 中生成并传入项目级 `session_id`。
2. 给 `apiClient` 增加 context 相关接口封装。
3. 新增项目页“研究记忆”面板。
4. 在 RAG 回答下方展示 `retrieval_stats`。
5. 在设置页补充 Embedding 配置提示。
6. 新增项目级 KG graph 查询接口。
7. 将 `KGTab` 拆分为单篇图谱和项目图谱。
8. 为 pytest 增加 `slow` 和 `network` 标记。

如果只做一个最小闭环，建议优先选择：

> RAG 会话记忆 + 检索统计 + 真实 embedding 配置提示。

这条路线改动范围可控，但能立刻提升系统的研究连续性和回答可信度。
