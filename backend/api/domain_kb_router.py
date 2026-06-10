"""领域知识库接口。"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.database import get_db
from backend.services.domain_kb_service import get_domain_kb_service


router = APIRouter(
    prefix="/api/projects/{project_id}/domain-kb",
    tags=["Domain KB (项目级领域知识库)"]
)


@router.get(
    "/overview",
    response_model=schemas.DomainKBOverviewResponse,
    summary="获取项目级领域知识库总览",
)
def get_overview(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return schemas.DomainKBOverviewResponse(**get_domain_kb_service().get_overview(project))


@router.post(
    "/concepts",
    response_model=schemas.DomainKBMutationResponse,
    summary="新增或更新项目自定义概念",
)
def upsert_concept(
    project_id: int,
    payload: schemas.DomainKBConceptUpsertRequest,
    db: Session = Depends(get_db),
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        overview = get_domain_kb_service().upsert_concept(project, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return schemas.DomainKBMutationResponse(
        success=True,
        message="Concept saved",
        overview=schemas.DomainKBOverviewResponse(**overview),
    )


@router.delete(
    "/concepts/{concept_id}",
    response_model=schemas.DomainKBMutationResponse,
    summary="删除项目领域概念",
)
def delete_concept(project_id: int, concept_id: str, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    overview = get_domain_kb_service().delete_concept(project, concept_id)
    return schemas.DomainKBMutationResponse(
        success=True,
        message="Concept deleted",
        overview=schemas.DomainKBOverviewResponse(**overview),
    )


@router.get(
    "/suggestions",
    response_model=schemas.DomainKBSuggestionListResponse,
    summary="从项目 KG 推荐可加入知识库的概念",
)
def suggest_concepts(
    project_id: int,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    result = get_domain_kb_service().suggest_concepts_from_kg(db, project, limit=limit)
    return schemas.DomainKBSuggestionListResponse(**result)


@router.get(
    "/search",
    response_model=schemas.DomainKBSearchResponse,
    summary="检索领域知识库",
)
def search_domain_kb(
    project_id: int,
    q: str = Query(..., min_length=1, description="查询文本"),
    limit: int = Query(5, ge=1, le=10, description="返回条数上限"),
    db: Session = Depends(get_db),
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    result = get_domain_kb_service().search(project, q, limit=limit)
    return schemas.DomainKBSearchResponse(**result)
