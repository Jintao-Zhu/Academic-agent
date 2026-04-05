# API 契约文档 v0.1.0

**状态：🔒 已冻结**
前端开发期间，以下接口结构不再变动。如需修改，必须升级版本号。

---

## 核心数据类型

### ProjectResponse
```json
{
  "id": 1,
  "name": "强化学习综述项目",
  "created_at": "2026-03-21T12:00:00Z"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | integer | ✓ | 项目 ID |
| name | string | ✓ | 项目名称 |
| created_at | datetime | ✓ | 创建时间 |

---

### PaperResponse
```json
{
  "id": 1,
  "project_id": 1,
  "title": "Deep Reinforcement Learning",
  "authors": "John Doe, Jane Smith",
  "publish_year": 2023,
  "pdf_path": "workspace/uploads/20260321_paper.pdf",
  "status": "ready",
  "doi": "10.1234/example",
  "abstract": "This paper presents...",
  "source_type": "upload",
  "parse_error": null,
  "page_count": 12,
  "language": "en",
  "updated_at": "2026-03-21T12:30:00Z"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | integer | ✓ | 论文 ID |
| project_id | integer | ✓ | 所属项目 ID |
| title | string | ✓ | 论文标题 |
| authors | string? | - | 作者（逗号分隔） |
| publish_year | integer? | - | 发表年份 |
| pdf_path | string | ✓ | PDF 文件路径 |
| status | PaperStatus | ✓ | 论文状态（见枚举） |
| doi | string? | - | DOI 标识 |
| abstract | string? | - | 摘要 |
| source_type | SourceType? | - | 来源类型（见枚举） |
| parse_error | string? | - | 解析错误信息 |
| page_count | integer? | - | PDF 页数 |
| language | string? | - | 语言代码 |
| updated_at | datetime? | - | 最后更新时间 |

**枚举：PaperStatus**
- `uploaded` - 已上传
- `queued` - 队列中
- `parsing` - 解析中
- `extracting` - 抽取中
- `ready` - 就绪
- `needs_review` - 需人工审核
- `failed` - 失败

**枚举：SourceType**
- `upload` - 本地上传
- `doi` - DOI 导入
- `arxiv` - arXiv 导入
- `url` - URL 导入

---

### ParseTaskResponse
```json
{
  "id": 1,
  "paper_id": 1,
  "task_type": "parse",
  "status": "success",
  "error_message": null,
  "started_at": "2026-03-21T12:00:00Z",
  "finished_at": "2026-03-21T12:01:30Z"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | integer | ✓ | 任务 ID |
| paper_id | integer | ✓ | 论文 ID |
| task_type | TaskType | ✓ | 任务类型（见枚举） |
| status | TaskStatus | ✓ | 任务状态（见枚举） |
| error_message | string? | - | 错误信息 |
| started_at | datetime? | - | 开始时间 |
| finished_at | datetime? | - | 结束时间 |

**枚举：TaskType**
- `parse` - 解析任务
- `extract` - 抽取任务
- `asset` - 资产提取任务

**枚举：TaskStatus**
- `queued` - 队列中
- `running` - 运行中
- `success` - 成功
- `failed` - 失败
- `needs_review` - 需审核

---

### PaperExtractionResponse
```json
{
  "id": 1,
  "paper_id": 1,
  "problem": {
    "text": "如何提高强化学习的样本效率",
    "page": 3,
    "node_id": 5,
    "quote": "Sample efficiency remains a key challenge..."
  },
  "method": {
    "text": "提出了基于模型的强化学习算法",
    "page": 5,
    "node_id": 8,
    "quote": "We propose a model-based approach..."
  },
  "datasets": {
    "text": "Atari 2600, MuJoCo",
    "page": 7,
    "node_id": 12,
    "quote": "Evaluated on Atari and MuJoCo benchmarks"
  },
  "metrics": {
    "text": "平均回报、样本复杂度",
    "page": 8,
    "node_id": 14,
    "quote": "Measured by average return and sample complexity"
  },
  "raw_llm_output": "{...}",
  "confidence": "0.85",
  "version": "v2",
  "created_at": "2026-03-21T12:05:00Z"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | integer | ✓ | 抽取记录 ID |
| paper_id | integer | ✓ | 所属论文 ID |
| problem | FieldWithProvenance | ✓ | 研究问题 |
| method | FieldWithProvenance | ✓ | 方法 |
| datasets | FieldWithProvenance | ✓ | 数据集 |
| metrics | FieldWithProvenance | ✓ | 评价指标 |
| raw_llm_output | string? | - | LLM 原始输出 |
| confidence | string? | - | 置信度（0.0-1.0） |
| version | string? | - | 抽取版本（v2/v2-fallback/v1-mock） |
| created_at | datetime | ✓ | 创建时间 |

**子类型：FieldWithProvenance**
```json
{
  "text": "抽取的文本内容",
  "page": 3,
  "node_id": 5,
  "quote": "原文引用片段"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| text | string? | - | 抽取文本 |
| page | integer? | - | 所在页码 |
| node_id | integer? | - | 所属章节节点 ID |
| quote | string? | - | 原文引用片段 |

---

### MatrixResponse
```json
{
  "papers": [
    {"paper_id": 1, "title": "Paper A"},
    {"paper_id": 2, "title": "Paper B"}
  ],
  "dimensions": ["problem", "method", "datasets", "metrics"],
  "rows": [
    {
      "paper_id": 1,
      "cells": {
        "problem": "样本效率问题",
        "method": "模型强化学习",
        "datasets": "Atari",
        "metrics": "平均回报"
      }
    }
  ]
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| papers | MatrixPaperRef[] | ✓ | 参与矩阵的论文列表 |
| dimensions | string[] | ✓ | 维度列表 |
| rows | MatrixRow[] | ✓ | 矩阵数据行 |

**子类型：MatrixPaperRef**
```json
{"paper_id": 1, "title": "Paper Title"}
```

**子类型：MatrixRow**
```json
{
  "paper_id": 1,
  "cells": {
    "problem": "文本内容",
    "method": "文本内容"
  }
}
```

---

### GapAnalysisResponse
```json
{
  "covered_directions": ["problem", "method"],
  "missing_directions": ["datasets"],
  "potential_gaps": [
    "数据集多样性不足: 现有研究多集中在英文数据集",
    "实时性能优化: 缺少针对实时场景的优化方法"
  ],
  "evidence": [
    {
      "paper_id": 1,
      "title": "Paper A",
      "dimension": "problem",
      "value": "样本效率问题"
    }
  ],
  "llm_summary": "当前研究主要集中在离线场景，实时性和多语言支持是潜在突破点。"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| covered_directions | string[] | ✓ | 已覆盖的维度 |
| missing_directions | string[] | ✓ | 缺失的维度 |
| potential_gaps | string[] | ✓ | 潜在研究空白 |
| evidence | GapAnalysisEvidence[] | ✓ | 证据列表 |
| llm_summary | string? | - | LLM 生成的总体分析摘要 |

**子类型：GapAnalysisEvidence**
```json
{
  "paper_id": 1,
  "title": "Paper Title",
  "dimension": "problem",
  "value": "文本内容"
}
```

---

### RAGQueryResponse
```json
{
  "answer": "基于检索到的文档，深度强化学习主要解决样本效率问题...",
  "sources": [
    {
      "paper_id": 1,
      "paper_title": "Paper A",
      "node_id": 5,
      "page": 3,
      "content": "Sample efficiency is...",
      "score": 0.95
    }
  ]
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| answer | string | ✓ | 生成的回答 |
| sources | RAGSource[] | ✓ | 溯源列表 |

**子类型：RAGSource**
```json
{
  "paper_id": 1,
  "paper_title": "Paper Title",
  "node_id": 5,
  "page": 3,
  "content": "文档片段内容",
  "score": 0.95
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| paper_id | integer | ✓ | 论文 ID |
| paper_title | string | ✓ | 论文标题 |
| node_id | integer? | - | 章节节点 ID |
| page | integer? | - | 页码 |
| content | string | ✓ | 文档片段内容 |
| score | number | ✓ | 相似度分数（0-1） |

---

## API 端点清单

### 项目管理
- `POST /api/projects/` - 创建项目
- `GET /api/projects/` - 项目列表
- `GET /api/projects/{id}` - 项目详情
- `DELETE /api/projects/{id}` - 删除项目

### 论文管理
- `POST /api/papers/upload` - 上传 PDF
- `POST /api/papers/import` - 导入论文（DOI/arXiv/URL）
- `GET /api/papers/{id}` - 论文详情
- `GET /api/projects/{id}/papers` - 项目下的论文列表
- `DELETE /api/papers/{id}` - 删除论文

### 解析与抽取
- `POST /api/papers/{id}/parse` - 触发解析
- `POST /api/papers/{id}/extract` - 触发 4D 抽取
- `GET /api/papers/{id}/extraction` - 获取抽取结果
- `GET /api/papers/{id}/nodes` - 获取章节树

### 对比与分析
- `POST /api/projects/{id}/matrix/build` - 构建对比矩阵
- `GET /api/projects/{id}/matrix` - 获取对比矩阵
- `POST /api/projects/{id}/gap-analysis` - Gap 分析

### RAG 检索
- `POST /api/projects/{id}/rag/index` - 构建向量索引
- `POST /api/projects/{id}/rag/query` - 检索问答

### 任务管理
- `GET /api/tasks/{id}` - 任务详情
- `GET /api/papers/{id}/tasks` - 论文的任务列表

---

## 版本控制

- **v0.1.0** (2026-03-21) - 初始冻结版本
  - 核心 7 个响应类型已固定
  - 前端开发期间不再变动

## 变更策略

1. **字段新增**：向后兼容，可直接添加可选字段
2. **字段删除/重命名**：需升级大版本号
3. **枚举值新增**：向后兼容
4. **枚举值删除**：需升级大版本号
