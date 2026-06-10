# StructuraScholar

> 📚 面向学术论文阅读、结构化分析与跨文献研究的全栈 Agent 系统

StructuraScholar 是一个面向学术论文阅读与分析的全栈 Agent 系统。它将 PDF 文献转成可交互的结构化阅读对象，并在此基础上提供四维信息抽取、跨论文对比矩阵、Gap 分析、RAG 问答、原文高亮批注与翻译等能力。

项目当前采用前后端分离架构：

- 后端：FastAPI + SQLAlchemy + SQLite
- 前端：React 18 + TypeScript + Vite + Tailwind CSS
- 解析链路：marker-pdf / PyMuPDF / OCR 回退
- LLM 接口：支持 Mock、Qwen、OpenAI 兼容接口、自定义兼容端点

## ✨ 核心能力

- 🗂️ 项目管理：新建项目、项目重命名、删除项目
- 📥 文献导入：支持本地 PDF、arXiv、DOI 导入
- 🧩 论文解析：章节树构建、图表资源抽取、原文 markdown 渲染
- 🎯 四维抽取：Problem、Method、Datasets、Metrics
- 🔎 证据溯源：每个维度可追溯至页码、章节节点、原文片段、图表资源
- 📊 对比矩阵：跨论文横向比较核心维度
- 🧠 Gap 分析：结合规则与 LLM 的研究空白挖掘
- 💬 RAG 问答：基于项目文献库的跨文献问答
- 📝 原文阅读：支持段落翻译、文内高亮、注释和笔记面板
- ⚙️ 模型设置：前端页面可直接配置 API Key、Base URL、模型名与连通性测试

## 🏗️ 系统架构

```text
frontend (React + Vite)
	-> 调用 /api/*
backend (FastAPI)
	-> 项目 / 文献 / 任务 / RAG / 设置 / 注释 / 翻译 路由
	-> PDF 解析与结构化抽取服务
	-> SQLite (structura.db)
	-> workspace/uploads, workspace/images, workspace/papers
```

解析路径遵循以下原则：

- 优先使用 marker-pdf 生成高质量 markdown 与版面结构
- marker 不可用或效果不稳定时，回退到 PyMuPDF / OCR
- 即使没有 marker markdown，也会从章节节点自动生成 fallback markdown，确保前端仍能统一使用原文阅读器而不是只打开 PDF

## 🗃️ 仓库结构

```text
.
├── backend/
│   ├── api/                # FastAPI 路由
│   ├── services/           # PDF 解析、抽取、RAG、OCR、LLM 等服务
│   ├── core/               # 异常处理等基础设施
│   ├── database.py         # SQLAlchemy 引擎与 Session
│   ├── models.py           # ORM 模型
│   ├── schemas.py          # Pydantic Schema
│   ├── init_db.py          # 初始化本地数据库
│   └── main.py             # FastAPI 入口
├── frontend/
│   ├── src/api/            # API 客户端
│   ├── src/components/     # UI 组件、项目组件、论文阅读组件
│   ├── src/pages/          # Home / Projects / ProjectDetail / PaperDetail / Settings
│   ├── src/types/          # 前后端共享接口类型
│   └── src/router.tsx      # 路由配置
├── docs/                   # API 契约、前端说明、LLM 集成文档
├── tests/                  # API 与解析链路测试
├── workspace/
│   ├── images/             # 图表抽取结果
│   └── uploads/            # 上传或导入的 PDF
├── openapi.json            # OpenAPI 导出
├── requirements.txt        # Python 依赖
└── structura.db            # SQLite 数据库文件
```

## 🧰 环境要求

- 🐍 Python 3.10+
- 🟢 Node.js 18+
- 📦 npm 9+

可选增强依赖：

- marker-pdf 相关模型与运行环境
- OCR 运行环境
- 可用的 LLM API Key

## 🚀 快速开始

### 1. 克隆并进入项目

```bash
git clone <your-repo-url>
cd Academic_Agent
```

### 2. 启动后端

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python backend/init_db.py
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

启动后可访问：

- 📘 OpenAPI 文档：http://localhost:8000/docs
- ❤️ 健康检查：http://localhost:8000/api/health

### 3. 启动前端

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

前端默认地址：

- http://localhost:5173

如果需要显式指定后端地址，可在 frontend 下创建 .env：

```bash
VITE_API_BASE_URL=http://localhost:8000
```

## 🤖 模型配置

系统默认支持 Mock 模式，便于本地联调。接入真实模型有两种方式。

### 方式一：前端设置页

启动系统后进入设置页，填写：

- Provider
- API Key
- Base URL
- Model
- Timeout

系统会把配置持久化到项目根目录的 llm_settings.json。

### 方式二：环境变量

```bash
export LLM_PROVIDER=qwen
export LLM_API_KEY=your-key
export LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
export LLM_MODEL=qwen-plus
```

更多说明见 docs/LLM_INTEGRATION.md。

## 🧭 典型使用流程

### 1. 新建项目

在前端创建项目并选择分析场景：

- Literature Review
- Benchmark Comparison
- Gap Discovery
- General Analysis

### 2. 导入论文

支持三种方式：

- 上传本地 PDF
- 输入 arXiv ID
- 输入 DOI

### 3. 触发解析

解析完成后会生成：

- 章节节点
- 原文 markdown
- 图表资源
- 四维抽取结果

### 4. 进行分析

你可以在项目页继续：

- 查看文献列表
- 生成对比矩阵
- 执行 Gap 分析
- 进行跨文献 RAG 对话

### 5. 进入论文详情页

在单篇论文页中可以：

- 查看抽取报告
- 阅读原文
- 高亮与批注
- 逐段翻译
- 查看图表资源和 OCR / Vision 结果

## 🛠️ 开发命令

### 后端测试

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests -q
```

说明：某些 Linux 环境可能存在系统级 pytest 插件污染，建议保留 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1。

推荐的分层测试命令：

```bash
# 快速本地检查：单元 + API，排除慢用例和真实网络
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -m "(unit or api) and not slow and not network" -q

# 关键集成链路：RAG / KG / 报告等，仍排除慢用例
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -m "integration and not slow and not network" -q

# 完整测试
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests -q
```

### 自动评测

```bash
# 快速黄金集评测，并输出标准 JSON 到 eval/reports/
python eval/run_eval.py --mode quick --report-dir eval/reports

# CI 质量门禁：低于 0.80 返回非零退出码
python eval/run_eval.py --mode ci --fail-under 0.80 --report-dir eval/reports

# 对比两次评测报告
python eval/compare_reports.py eval/reports/report_quick_old.json eval/reports/report_quick_new.json --fail-on-regression 0.05
```

### 前端构建

```bash
cd frontend
npm run build
```

### 前端预览

```bash
cd frontend
npm run preview
```

## 🔌 关键 API

当前后端已实现的主要接口包括：

- /api/projects
- /api/papers
- /api/tasks
- /api/settings/llm
- /api/projects/{project_id}/matrix
- /api/projects/{project_id}/gap-analysis
- /api/projects/{project_id}/rag/*
- /api/papers/{paper_id}/annotations
- /api/papers/{paper_id}/translate

完整契约见：

- docs/API_CONTRACT.md
- openapi.json

## 🗄️ 数据与文件说明

- 🧾 structura.db：本地 SQLite 数据库
- 📂 workspace/uploads：原始 PDF
- 🖼️ workspace/images：抽取出的图表资源
- 📄 workspace/papers：marker 渲染出的图片资源
- 🔐 llm_settings.json：用户在设置页保存的模型配置

## 🌟 当前实现特点

- 前端为浅色现代化界面，不依赖暗色主题
- 论文详情页支持 markdown 回退渲染，避免因 marker 缺失而退化为仅 PDF 打开
- 项目支持重命名和删除
- 删除项目时会级联清理论文、抽取结果、向量文档和本地文件

## ⚠️ 已知事项

- marker / OCR / Vision 能力受本机环境与模型依赖影响
- RAG 与 Gap 分析的质量依赖解析结果和 LLM 配置
- Vite 构建可能提示大 chunk 警告，但当前不影响正常运行
- Pydantic v2 下部分 schema 仍使用 class Config，会产生弃用警告，但不影响当前功能

## 📎 相关文档

- docs/API_CONTRACT.md
- docs/API_CONTRACT_CHECKLIST.md
- docs/FRONTEND_API_USAGE.md
- docs/FRONTEND_PAGES_IMPLEMENTATION.md
- docs/LLM_INTEGRATION.md

## 📄 License

当前仓库未声明开源许可证。如需对外发布，建议补充明确的 LICENSE 文件。
