# 后端（项目根目录）
source .venv/bin/activate
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# 前端
cd frontend && npm run dev -- --host 0.0.0.0 --port 5173

# 可选：启用真实语义嵌入（推荐，用于专业知识库问答）
# pip install -r requirements.txt
# export EMBEDDING_PROVIDER=sentence-transformers
# export EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
# export RAG_MIN_RETRIEVAL_SCORE=0.2

# 领域知识库（具身智能机械臂）
# 页面：/knowledge-base
# 页面：/projects/{project_id}/knowledge-base
# 接口：GET /api/projects/{project_id}/domain-kb/overview
# 接口：GET /api/projects/{project_id}/domain-kb/search?q=机械臂方向的核心概念有哪些？
# 领域知识库已改为项目级能力，不再绑定整个系统的单一方向。