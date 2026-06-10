# 文件位置：backend/api/rag_router.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.database import get_db
from backend.services.rag_service import index_paper, query_project

router = APIRouter(
    prefix="/api",
    tags=["RAG (检索问答)"]
)


@router.post(
    "/papers/{paper_id}/index",
    response_model=schemas.IndexPaperResponse,
    summary="构建论文向量索引",
    description="将论文的 DocumentNode 内容切分为 chunk 并生成嵌入向量，存入 vector_documents 表。需要论文已完成解析。",
)
def create_paper_index(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    # 检查是否有解析过的节点
    node_count = db.query(models.DocumentNode).filter(
        models.DocumentNode.paper_id == paper_id
    ).count()
    if node_count == 0:
        raise HTTPException(status_code=400, detail="论文尚未解析，请先执行 /parse")

    chunks = index_paper(db, paper_id)
    return schemas.IndexPaperResponse(
        paper_id=paper_id,
        chunks_created=chunks,
        message=f"成功创建 {chunks} 个文档块索引",
    )


@router.post(
    "/projects/{project_id}/rag/index",
    summary="构建项目级向量索引",
    description="为项目下所有已解析论文批量创建向量索引。",
)
def create_project_index(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    papers = db.query(models.Paper).filter(models.Paper.project_id == project_id).all()
    indexed_papers = 0
    for paper in papers:
        node_count = db.query(models.DocumentNode).filter(models.DocumentNode.paper_id == paper.id).count()
        if node_count == 0:
            continue
        index_paper(db, paper.id)
        indexed_papers += 1

    return {"indexed_papers": indexed_papers}


@router.post(
    "/projects/{project_id}/rag/query",
    response_model=schemas.RAGQueryResponse,
    summary="RAG 检索问答",
    description="在项目范围内检索相关文档片段并回答问题。返回 answer + sources（含溯源信息：论文、页码、节点、原文）。",
)
def rag_query(project_id: int, payload: schemas.RAGQueryRequest,
              db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = query_project(
        db=db,
        project_id=project_id,
        question=payload.question,
        top_k=payload.top_k,
        requested_paper_ids=payload.paper_ids,
        source_types=payload.source_types,
        min_score=payload.min_score,
        retrieval_mode=payload.retrieval_mode or "hybrid",
        session_id=payload.session_id,
        current_task_type=payload.current_task_type,
        output_mode=payload.output_mode,
        language=payload.language,
        constraints=payload.constraints,
    )
    return schemas.RAGQueryResponse(
        answer=result["answer"],
        sources=[schemas.RAGSource(**s) for s in result["sources"]],
        evidence_pack=result.get("evidence_pack"),
        graph_statements=result.get("graph_statements"),
        retrieval_stats=result.get("retrieval_stats"),
        context_pack=result.get("context_pack"),
    )
