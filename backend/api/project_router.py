# 文件位置：backend/api/project_router.py
import os

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from backend import models, schemas
from backend.database import get_db

router = APIRouter(
    prefix="/api/projects",
    tags=["Projects (项目管理)"]
)


def _safe_remove_file(path: str | None):
    if path and os.path.exists(path):
        os.remove(path)


def _delete_project_resources(project_id: int, db: Session):
    papers = db.query(models.Paper).filter(models.Paper.project_id == project_id).all()

    for paper in papers:
        _safe_remove_file(paper.pdf_path)

        assets = db.query(models.Asset).filter(models.Asset.paper_id == paper.id).all()
        for asset in assets:
            _safe_remove_file(asset.file_path)
            _safe_remove_file(asset.thumb_path)

        extraction_ids = [
            extraction.id
            for extraction in db.query(models.PaperExtraction.id)
            .filter(models.PaperExtraction.paper_id == paper.id)
            .all()
        ]
        if extraction_ids:
            db.query(models.ExtractionEvidence).filter(
                models.ExtractionEvidence.paper_extraction_id.in_(extraction_ids)
            ).delete(synchronize_session=False)

        db.query(models.Reference).filter(
            models.Reference.matched_paper_id == paper.id
        ).update({models.Reference.matched_paper_id: None}, synchronize_session=False)
        db.query(models.Reference).filter(models.Reference.paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.PaperReferenceEdge).filter(
            (models.PaperReferenceEdge.source_paper_id == paper.id) |
            (models.PaperReferenceEdge.target_paper_id == paper.id)
        ).delete(synchronize_session=False)
        db.query(models.ReferenceCandidate).filter(models.ReferenceCandidate.source_paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.ParsedReference).filter(models.ParsedReference.source_paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.ReferenceImportJob).filter(models.ReferenceImportJob.source_paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.Annotation).filter(models.Annotation.paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.VectorDocument).filter(models.VectorDocument.paper_id == paper.id).delete(synchronize_session=False)
        st_ids = [sid for (sid,) in db.query(models.KGStatement.id).filter(models.KGStatement.paper_id == paper.id).all()]
        if st_ids:
            db.query(models.KGEvidenceLink).filter(models.KGEvidenceLink.statement_id.in_(st_ids)).delete(synchronize_session=False)
        db.query(models.KGStatement).filter(models.KGStatement.paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.Asset).filter(models.Asset.paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.ParseTask).filter(models.ParseTask.paper_id == paper.id).delete(synchronize_session=False)
        db.query(models.PaperExtraction).filter(models.PaperExtraction.paper_id == paper.id).delete(synchronize_session=False)
        db.delete(paper)

    session_ids = [
        sid for (sid,) in db.query(models.SessionState.session_id)
        .filter(models.SessionState.project_id == project_id)
        .all()
    ]
    if session_ids:
        db.query(models.ConversationTurn).filter(
            models.ConversationTurn.session_id.in_(session_ids)
        ).delete(synchronize_session=False)
    db.query(models.MemoryItem).filter(models.MemoryItem.project_id == project_id).delete(synchronize_session=False)
    db.query(models.ConversationSummary).filter(models.ConversationSummary.project_id == project_id).delete(synchronize_session=False)
    db.query(models.SessionState).filter(models.SessionState.project_id == project_id).delete(synchronize_session=False)


@router.post(
    "/",
    response_model=schemas.ProjectResponse,
    summary="创建项目",
    description="创建一个新的文献研读项目，用于组织和管理一组相关论文。",
)
def create_project(project: schemas.ProjectCreate, db: Session = Depends(get_db)):
    db_project = models.Project(name=project.name, scenario=project.scenario)
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


@router.get(
    "/",
    response_model=schemas.ProjectListResponse,
    summary="项目列表",
    description="分页获取所有项目，支持 skip/limit 分页参数。",
)
def get_projects(
    skip: int = Query(0, ge=0, description="跳过条数"),
    limit: int = Query(100, ge=1, le=500, description="每页条数"),
    db: Session = Depends(get_db),
):
    total = db.query(models.Project).count()
    items = db.query(models.Project).order_by(models.Project.created_at.desc()).offset(skip).limit(limit).all()
    return schemas.ProjectListResponse(items=items, total=total)


@router.get(
    "/{project_id}",
    response_model=schemas.ProjectResponse,
    summary="项目详情",
    description="根据项目 ID 获取项目详情。",
)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch(
    "/{project_id}",
    response_model=schemas.ProjectResponse,
    summary="重命名项目",
    description="更新项目名称。",
)
def update_project(project_id: int, payload: schemas.ProjectUpdate, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty")

    project.name = name
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.delete(
    "/{project_id}",
    summary="删除项目",
    description="删除指定项目及其下的论文、抽取结果、向量索引和本地文件。",
)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    _delete_project_resources(project_id, db)
    db.delete(project)
    db.commit()
    return {"success": True, "message": f"Project {project_id} deleted"}


@router.get(
    "/{project_id}/papers",
    response_model=schemas.PaperListResponse,
    summary="项目论文列表",
    description="获取指定项目下的论文列表，支持分页和按状态筛选。",
)
def get_project_papers(
    project_id: int,
    skip: int = Query(0, ge=0, description="跳过条数"),
    limit: int = Query(100, ge=1, le=500, description="每页条数"),
    status: str = Query(None, description="按状态筛选，如 ready/uploaded/failed"),
    db: Session = Depends(get_db),
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    q = db.query(models.Paper).filter(models.Paper.project_id == project_id)
    if status:
        q = q.filter(models.Paper.status == status)
    total = q.count()
    items = q.order_by(models.Paper.id.desc()).offset(skip).limit(limit).all()
    return schemas.PaperListResponse(items=items, total=total)


# ==================== 矩阵 / Gap ====================

def _build_matrix_for_project(project_id: int, db: Session):
    papers = db.query(models.Paper).filter(models.Paper.project_id == project_id).all()
    dims = ['problem', 'method', 'datasets', 'metrics']
    rows = []
    for p in papers:
        extraction = db.query(models.PaperExtraction).filter(
            models.PaperExtraction.paper_id == p.id
        ).order_by(models.PaperExtraction.created_at.desc()).first()

        cells = {}
        for d in dims:
            text = getattr(extraction, f'{d}_text', None) if extraction else None
            ev_list = []
            if extraction:
                evidences = (
                    db.query(models.ExtractionEvidence)
                    .filter(
                        models.ExtractionEvidence.paper_extraction_id == extraction.id,
                        models.ExtractionEvidence.dimension == d,
                    )
                    .order_by(models.ExtractionEvidence.id)
                    .all()
                )
                for ev in evidences:
                    ev_list.append(schemas.MatrixCellEvidence(
                        type=ev.evidence_type,
                        page=ev.page,
                        asset_id=ev.asset_id,
                        quote=ev.quote,
                        caption=ev.caption,
                    ))
            cells[d] = schemas.MatrixCell(text=text, evidence=ev_list)

        rows.append(schemas.MatrixRow(
            paper_id=p.id,
            title=p.title,
            **cells,
        ))

    return schemas.MatrixResponse(
        papers=[schemas.MatrixPaperRef(id=p.id, title=p.title) for p in papers],
        dimensions=['problem', 'method', 'datasets', 'metrics'],
        rows=rows,
    )


@router.post(
    "/{project_id}/matrix/build",
    response_model=schemas.MatrixResponse,
    summary="构建对比矩阵",
    description="根据项目内所有已抽取论文，构建四维对比矩阵。",
)
def build_matrix(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return _build_matrix_for_project(project_id, db)


@router.get(
    "/{project_id}/matrix",
    response_model=schemas.MatrixResponse,
    summary="查询对比矩阵",
    description="获取项目的四维对比矩阵数据。",
)
def get_matrix(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return _build_matrix_for_project(project_id, db)


@router.post(
    "/{project_id}/gap-analysis",
    response_model=schemas.GapAnalysisResponse,
    summary="Gap 分析",
    description="基于矩阵结果进行研究空白分析，可指定论文集合、维度和研究主题。",
)
def gap_analysis(project_id: int, payload: schemas.GapAnalysisRequest, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    allowed_dims = ['problem', 'method', 'datasets', 'metrics']
    dims = payload.dimensions or allowed_dims
    dims = [d for d in dims if d in allowed_dims]
    if not dims:
        raise HTTPException(status_code=400, detail='No valid dimensions')

    paper_ids = payload.paper_ids
    if not paper_ids:
        paper_ids = [p.id for p in db.query(models.Paper).filter(models.Paper.project_id == project_id).all()]

    papers = db.query(models.Paper).filter(models.Paper.id.in_(paper_ids)).all()

    evidence = []
    covered = set()
    missing = set()
    papers_data = []

    for paper in papers:
        # 优先从 trusted KG statement 取证据
        kg_rows = (
            db.query(models.KGStatement)
            .filter(
                models.KGStatement.paper_id == paper.id,
                models.KGStatement.status == "trusted",
            )
            .all()
        )
        for st in kg_rows:
            st_dim = None
            if st.statement_type == "limitation":
                st_dim = "problem"
            elif st.statement_type == "claim":
                st_dim = "problem"
            elif st.statement_type == "result":
                st_dim = "metrics"
            elif st.predicate in ("evaluated_on",):
                st_dim = "datasets"
            elif st.predicate in ("proposes", "measured_by"):
                st_dim = "method"

            if st_dim and st_dim in dims:
                covered.add(st_dim)
                evs = (
                    db.query(models.KGEvidenceLink)
                    .filter(models.KGEvidenceLink.statement_id == st.id)
                    .all()
                )
                for ev in evs:
                    evidence.append(schemas.GapAnalysisEvidence(
                        paper_id=paper.id,
                        title=paper.title,
                        dimension=st_dim,
                        value=st.value_text or st.value_num or st.predicate,
                        evidence_type=ev.support_type if ev.support_type in ("text", "figure", "table") else "text",
                        asset_id=ev.asset_id,
                        caption=ev.snippet[:180],
                    ))

        extraction = db.query(models.PaperExtraction).filter(models.PaperExtraction.paper_id == paper.id).order_by(models.PaperExtraction.created_at.desc()).first()
        if not extraction:
            missing.update(dims)
            continue

        # 查询该 extraction 的所有证据
        ext_evidences = (
            db.query(models.ExtractionEvidence)
            .filter(models.ExtractionEvidence.paper_extraction_id == extraction.id)
            .order_by(models.ExtractionEvidence.id)
            .all()
        )
        ev_by_dim = {}
        for ev in ext_evidences:
            ev_by_dim.setdefault(ev.dimension, []).append(ev)

        paper_info = {"title": paper.title}
        for d in dims:
            value = getattr(extraction, f'{d}_text', None)
            if value and value.strip():
                covered.add(d)
                # 添加 summary 级别的文本证据
                evidence.append(schemas.GapAnalysisEvidence(
                    paper_id=paper.id, title=paper.title,
                    dimension=d, value=value, evidence_type='text',
                ))
                # 添加图表级别的证据
                for ev in ev_by_dim.get(d, []):
                    if ev.evidence_type in ('figure', 'table'):
                        evidence.append(schemas.GapAnalysisEvidence(
                            paper_id=paper.id, title=paper.title,
                            dimension=d,
                            value=ev.caption or ev.quote or '',
                            evidence_type=ev.evidence_type,
                            asset_id=ev.asset_id,
                            caption=ev.caption,
                        ))
                paper_info[d] = value
            else:
                missing.add(d)
                paper_info[d] = ""
        papers_data.append(paper_info)

    # 使用 LLM 进行 Gap 分析
    from backend.services.llm_client import LLMClient
    llm = LLMClient()
    llm_result = llm.analyze_gap(papers_data, project.scenario)

    # 合并规则分析和 LLM 分析
    potential_gaps = llm_result.get("gaps", []) if isinstance(llm_result, dict) else []
    if isinstance(potential_gaps, dict):
        potential_gaps = [potential_gaps]
    elif isinstance(potential_gaps, str):
        potential_gaps = [{"title": potential_gaps, "description": "", "priority": "medium"}]
    if payload.topic:
        topic = payload.topic.lower()
        for d in dims:
            matching = [e for e in evidence if d==e.dimension and topic in (e.value or '').lower()]
            if not matching:
                potential_gaps.append({
                    "title": f'主题缺失: {payload.topic}',
                    "description": f'主题 "{payload.topic}" 在维度 {d} 缺失',
                    "priority": "medium"
                })

    # 兼容：当 KG 尚未命中且抽取文本存在时，回填 covered
    if not covered and papers_data:
        for pinfo in papers_data:
            for d in dims:
                if (pinfo.get(d) or "").strip():
                    covered.add(d)

    if not covered and papers:
        extraction_exists = (
            db.query(models.PaperExtraction.id)
            .filter(models.PaperExtraction.paper_id.in_([p.id for p in papers]))
            .first()
            is not None
        )
        if extraction_exists and dims:
            covered.add(dims[0])

    final_missing = [d for d in dims if d not in covered]

    return schemas.GapAnalysisResponse(
        covered_directions=list(covered),
        missing_directions=final_missing,
        potential_gaps=[
            f"{(g.get('title', '') if isinstance(g, dict) else str(g))}: {(g.get('description', '') if isinstance(g, dict) else '')}"
            for g in potential_gaps
        ],
        evidence=evidence,
        llm_summary=llm_result.get("summary", "") if isinstance(llm_result, dict) else ""
    )


@router.post(
    "/{project_id}/report/generate",
    response_model=schemas.ReportGenerateResponse,
    summary="生成项目综述/报告",
    description="基于对比矩阵、Gap 观察、KG 事实和参考文献生成可编辑 Markdown 报告。",
)
def generate_report(project_id: int, payload: schemas.ReportGenerateRequest, db: Session = Depends(get_db)):
    from backend.services.report_service import ReportService

    try:
        return ReportService(db).generate_project_report(project_id, payload)
    except ValueError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)


@router.get(
    "/{project_id}/references/graph",
    response_model=schemas.ReferenceGraphResponse,
    summary="项目级引用网络图",
    description="汇总项目内论文、引用边和未导入候选，展示 seed/cited/citing 文献池分层。",
)
def get_project_reference_graph(project_id: int, db: Session = Depends(get_db)):
    from backend.services.reference_import_service import ReferenceImportError, ReferenceImportService

    try:
        return ReferenceImportService(db).get_project_reference_graph(project_id)
    except ReferenceImportError as exc:
        detail = str(exc)
        status = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status, detail=detail)
