from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend import schemas
from backend.database import get_db
from backend.services.reference_import_service import ReferenceImportError, ReferenceImportService


router = APIRouter(
    prefix="/api/projects/{project_id}/papers/{paper_id}/references",
    tags=["Reference Expansion Import (参考文献扩展导入)"],
)


def _service(db: Session) -> ReferenceImportService:
    return ReferenceImportService(db)


@router.post(
    "/discover",
    response_model=schemas.ReferenceDiscoverResponse,
    summary="发现 arXiv 参考文献候选",
    description="从已解析论文文本中提取 References，识别 arXiv ID 并查询官方 arXiv API 元数据。",
)
def discover_reference_candidates(
    project_id: int,
    paper_id: int,
    payload: schemas.ReferenceDiscoverRequest = schemas.ReferenceDiscoverRequest(),
    db: Session = Depends(get_db),
):
    try:
        return _service(db).discover_references_for_paper(
            project_id=project_id,
            source_paper_id=paper_id,
            max_references=payload.max_references,
            match_by_title=payload.match_by_title,
            include_low_confidence=payload.include_low_confidence,
        )
    except ReferenceImportError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)


@router.post(
    "/discover-citing",
    response_model=schemas.ReferenceDiscoverResponse,
    summary="发现引用当前论文的候选文献",
    description="通过 OpenAlex 查询向后引用，找到引用当前论文的新候选。",
)
def discover_citing_candidates(
    project_id: int,
    paper_id: int,
    payload: schemas.ReferenceCitingDiscoverRequest = schemas.ReferenceCitingDiscoverRequest(),
    db: Session = Depends(get_db),
):
    try:
        return _service(db).discover_citing_papers_for_paper(
            project_id=project_id,
            source_paper_id=paper_id,
            max_results=payload.max_results,
            include_existing=payload.include_existing,
        )
    except ReferenceImportError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)


@router.get(
    "/candidates",
    response_model=list[schemas.ReferenceCandidateResponse],
    summary="获取参考文献导入候选",
)
def list_reference_candidates(
    project_id: int,
    paper_id: int,
    match_status: str | None = Query(None, description="按 match_status 过滤"),
    import_status: str | None = Query(None, description="按 import_status 过滤"),
    db: Session = Depends(get_db),
):
    try:
        return _service(db).list_reference_candidates(
            project_id=project_id,
            source_paper_id=paper_id,
            match_status=match_status,
            import_status=import_status,
        )
    except ReferenceImportError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)


@router.post(
    "/import",
    response_model=schemas.ReferenceImportResponse,
    summary="导入用户确认的参考文献候选",
    description="只导入用户选择的候选。默认仅导入元数据，不下载 PDF，也不触发解析。",
)
def import_reference_candidates(
    project_id: int,
    paper_id: int,
    payload: schemas.ReferenceImportRequest,
    db: Session = Depends(get_db),
):
    try:
        return _service(db).import_selected_references(
            project_id=project_id,
            source_paper_id=paper_id,
            candidate_ids=payload.candidate_ids,
            download_pdf=payload.download_pdf,
            run_extraction=payload.run_extraction,
            build_kg=payload.build_kg,
            skip_existing=payload.skip_existing,
        )
    except ReferenceImportError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)


@router.get(
    "",
    response_model=schemas.PaperReferenceEdgeListResponse,
    summary="获取当前论文的引用边",
)
def list_reference_edges(
    project_id: int,
    paper_id: int,
    db: Session = Depends(get_db),
):
    try:
        items = _service(db).list_reference_edges(project_id=project_id, source_paper_id=paper_id)
        return schemas.PaperReferenceEdgeListResponse(items=items, total=len(items))
    except ReferenceImportError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)
