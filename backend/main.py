# 文件位置：backend/main.py (修改后)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

# 导入刚刚写的路由
from backend.api import project_router
from backend.api import paper_router
from backend.api import task_router
from backend.api import rag_router
from backend.api import kg_router
from backend.api import domain_kb_router
from backend.api import settings_router
from backend.api import annotation_router
from backend.api import translate_router
from backend.api import context_router
from backend.api import reference_import_router

from backend.core.exceptions import register_exception_handlers

# 初始化 FastAPI 实例
app = FastAPI(
    title="StructuraScholar API",
    description="学术文献结构化分析 Agent 后端。支持 PDF 上传、章节树构建、四维要素抽取、对比矩阵和 Gap 分析。",
    version="0.1.0",
)
register_exception_handlers(app)

# 配置 CORS，允许前端 Vue/React (通常在 5173 或 3000 端口) 跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # 开发阶段允许所有源，生产环境需严格配置
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 【核心变动】：把拆分出去的路由注册进主 APP
app.include_router(project_router.router)
app.include_router(paper_router.router)
app.include_router(task_router.router)
app.include_router(rag_router.router)
app.include_router(kg_router.router)
app.include_router(domain_kb_router.router)
app.include_router(settings_router.router)
app.include_router(annotation_router.router)
app.include_router(translate_router.router)
app.include_router(context_router.router)
app.include_router(reference_import_router.router)

# 提供 workspace/images 下的图片静态文件服务
os.makedirs("workspace/images", exist_ok=True)
app.mount("/api/images", StaticFiles(directory="workspace/images"), name="images")

# 提供 marker-pdf 转换产生的论文图片
os.makedirs("workspace/papers", exist_ok=True)
app.mount("/api/static/papers", StaticFiles(directory="workspace/papers"), name="paper_images")

# 一个简单的健康检查接口
@app.get("/api/health", summary="健康检查", description="检查后端服务是否正常运行。")
async def health_check():
    return {"status": "success", "message": "StructuraScholar Backend is running!"}
