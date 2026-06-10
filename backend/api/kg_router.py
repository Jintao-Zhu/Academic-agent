from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.database import get_db
from backend.services.kg_builder import KGBuildService
from backend.services.kg_service import KGService


router = APIRouter(
    prefix="/api/kg",
    tags=["KG (学术事实图谱)"]
)


@router.post(
    "/papers/{paper_id}/build",
    response_model=schemas.KGBuildResponse,
    summary="为单篇论文构建知识图谱",
)
def build_paper_graph(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    result = KGBuildService(db).build_graph_for_paper(paper_id)
    return schemas.KGBuildResponse(
        paper_id=result.paper_id,
        extraction_id=result.extraction_id,
        candidates=result.candidates,
        trusted=result.trusted,
        rejected=result.rejected,
        conflicts=result.conflicts,
    )


@router.post(
    "/projects/{project_id}/rebuild",
    response_model=schemas.KGRebuildProjectResponse,
    summary="重建项目知识图谱",
)
def rebuild_project_graph(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = KGBuildService(db).rebuild_graph_for_all_papers(project_id=project_id)
    return schemas.KGRebuildProjectResponse(project_id=project_id, **result)


@router.get(
    "/papers/{paper_id}/facts",
    response_model=schemas.KGPaperFactsResponse,
    summary="查询论文图谱事实",
)
def get_paper_facts(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    facts = KGService(db).find_paper_facts(paper_id)
    return schemas.KGPaperFactsResponse(**facts)


@router.get(
    "/projects/{project_id}/graph",
    response_model=schemas.KGProjectGraphResponse,
    summary="查询项目级知识图谱",
)
def get_project_graph(
    project_id: int,
    status: str = Query("trusted", description="事实状态: trusted/candidate/rejected/all"),
    entity_types: Optional[str] = Query(None, description="逗号分隔实体类型，如 Method,Dataset,Metric,Evaluation"),
    limit: int = Query(250, ge=1, le=1000, description="最多读取的 statement 数"),
    db: Session = Depends(get_db),
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    parsed_types = None
    if entity_types:
        parsed_types = [item.strip() for item in entity_types.split(",") if item.strip()]
    result = KGService(db).get_project_graph(
        project_id=project_id,
        status=status,
        entity_types=parsed_types,
        limit=limit,
    )
    return schemas.KGProjectGraphResponse(**result)


@router.get(
    "/methods/results",
    response_model=schemas.KGMethodResultsResponse,
    summary="查询方法在数据集上的结果",
)
def get_method_results(
    method_name: str = Query(..., description="方法名"),
    dataset_name: str = Query(None, description="数据集名（可选）"),
    metric_name: str = Query(None, description="指标名（可选）"),
    db: Session = Depends(get_db),
):
    items = KGService(db).find_method_results(method_name, dataset_name, metric_name)
    return schemas.KGMethodResultsResponse(
        method=method_name,
        dataset=dataset_name,
        metric=metric_name,
        items=items,
    )


@router.get(
    "/conflicts",
    response_model=schemas.KGConflictListResponse,
    summary="查询 KG 冲突事实",
)
def get_conflicts(
    project_id: Optional[int] = Query(None, description="项目 ID（可选）"),
    paper_id: Optional[int] = Query(None, description="论文 ID（可选）"),
    limit: int = Query(50, ge=1, le=200, description="返回条数上限"),
    db: Session = Depends(get_db),
):
    items = KGService(db).find_conflicts(project_id=project_id, paper_id=paper_id, limit=limit)
    return schemas.KGConflictListResponse(items=items, total=len(items))
