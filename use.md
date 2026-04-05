# 后端（项目根目录）
source .venv/bin/activate
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# 前端
cd frontend && npm run dev -- --host 0.0.0.0 --port 5173