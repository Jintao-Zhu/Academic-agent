# 文件位置：backend/api/paper_router.py
import os
import shutil
import threading
import json
from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.database import SessionLocal, get_db

router = APIRouter(
    prefix="/api/papers",
    tags=["Papers (文献管理)"]
)

UPLOAD_DIR = "workspace/uploads"


def _refresh_paper_index(db: Session, paper_id: int) -> None:
    """Vision/OCR/图表事实更新后，尽力刷新 RAG 索引。"""
    try:
        from backend.services.rag_service import index_paper
        index_paper(db, paper_id)
    except Exception:
        pass


def _convert_extraction(r, db: Session) -> dict:
    """将 PaperExtraction ORM 对象转换为带 evidence 的响应格式"""
    # 查询该 extraction 的所有证据行
    evidences = (
        db.query(models.ExtractionEvidence)
        .filter(models.ExtractionEvidence.paper_extraction_id == r.id)
        .order_by(models.ExtractionEvidence.id)
        .all()
    )

    # 按维度分组
    ev_by_dim = {'problem': [], 'method': [], 'datasets': [], 'metrics': []}
    for ev in evidences:
        dim = ev.dimension
        if dim in ev_by_dim:
            ev_by_dim[dim].append({
                'type': ev.evidence_type,
                'page': ev.page,
                'node_id': ev.node_id,
                'asset_id': ev.asset_id,
                'quote': ev.quote,
                'caption': ev.caption,
                'relevance_score': ev.relevance_score,
            })

    def _dim(text, page, node_id, quote, dim_name):
        return {
            'summary': text,
            'evidence': ev_by_dim.get(dim_name, []),
            # 向后兼容字段
            'text': text,
            'page': page,
            'node_id': node_id,
            'quote': quote,
        }

    return {
        'id': r.id,
        'paper_id': r.paper_id,
        'problem': _dim(r.problem_text, r.problem_page, r.problem_node_id, r.problem_quote, 'problem'),
        'method': _dim(r.method_text, r.method_page, r.method_node_id, r.method_quote, 'method'),
        'datasets': _dim(r.datasets_text, r.datasets_page, r.datasets_node_id, r.datasets_quote, 'datasets'),
        'metrics': _dim(r.metrics_text, r.metrics_page, r.metrics_node_id, r.metrics_quote, 'metrics'),
        'raw_llm_output': r.raw_llm_output,
        'confidence': r.confidence,
        'version': r.version,
        'created_at': r.created_at,
    }


@router.post(
    "/upload",
    response_model=schemas.PaperResponse,
    summary="上传 PDF 论文",
    description="上传一个 PDF 文件并关联到指定项目。文件会被校验格式和完整性。",
)
async def upload_paper(
    project_id: int = Form(..., description="关联的项目 ID"),
    file: UploadFile = File(..., description="PDF 文件"),
    db: Session = Depends(get_db),
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    os.makedirs(UPLOAD_DIR, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    safe_filename = f"{timestamp}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    file_size = os.path.getsize(file_path)
    if file_size == 0:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="上传的 PDF 文件为空")
    with open(file_path, "rb") as f:
        header = f.read(5)
    if header != b"%PDF-":
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="文件不是有效的 PDF 格式")

    db_paper = models.Paper(
        project_id=project_id,
        title=file.filename,
        pdf_path=file_path,
        status="uploaded",
        source_type="upload",
    )
    db.add(db_paper)
    db.commit()
    db.refresh(db_paper)
    return db_paper


@router.get(
    "/{paper_id}",
    response_model=schemas.PaperResponse,
    summary="论文详情",
    description="根据论文 ID 获取论文元数据和状态。",
)
def get_paper(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


@router.get(
    "/{paper_id}/pdf",
    summary="获取论文 PDF 文件",
    description="直接返回论文的 PDF 文件用于前端内嵌阅读。",
)
def get_paper_pdf(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    if not paper.pdf_path or not os.path.exists(paper.pdf_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    return FileResponse(
        paper.pdf_path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@router.get(
    "/{paper_id}/assets/{asset_id}/file",
    summary="获取资源文件",
    description="返回 asset 关联的图片文件，用于前端展示。",
)
def get_asset_file(paper_id: int, asset_id: int, db: Session = Depends(get_db)):
    asset = (
        db.query(models.Asset)
        .filter(models.Asset.id == asset_id, models.Asset.paper_id == paper_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not asset.file_path or not os.path.exists(asset.file_path):
        raise HTTPException(status_code=404, detail="Asset file not found")

    ext = os.path.splitext(asset.file_path)[1].lower()
    mime_map = {
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp",
    }
    mime = mime_map.get(ext, "application/octet-stream")
    return FileResponse(asset.file_path, media_type=mime)


@router.get(
    "/{paper_id}/assets/{asset_id}/table/export",
    summary="导出表格资源",
    description="将 table asset 导出为 CSV 或结构化 JSON，便于复用实验结果表。",
)
def export_asset_table(
    paper_id: int,
    asset_id: int,
    format: str = Query("csv", pattern="^(csv|json)$", description="导出格式: csv/json"),
    db: Session = Depends(get_db),
):
    asset = (
        db.query(models.Asset)
        .filter(models.Asset.id == asset_id, models.Asset.paper_id == paper_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.asset_type != "table":
        raise HTTPException(status_code=400, detail="仅支持 table 类型资源导出")

    from backend.services.asset_deep_dive_service import AssetDeepDiveService
    service = AssetDeepDiveService(db)
    table = service.extract_table(asset)
    if not table.get("headers") and not table.get("rows"):
        raise HTTPException(status_code=400, detail="该表格没有可导出的结构化内容")

    if format == "json":
        return JSONResponse(table)

    csv_text = service.table_to_csv(table)
    filename = f"paper_{paper_id}_asset_{asset_id}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/{paper_id}/assets/{asset_id}/deep-analyze",
    response_model=schemas.AssetDeepDiveResponse,
    summary="深挖单个图表资源",
    description="对 table/figure asset 做结构化解析、结果事实识别和质量标记。",
)
def deep_analyze_asset(
    paper_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
):
    asset = (
        db.query(models.Asset)
        .filter(models.Asset.id == asset_id, models.Asset.paper_id == paper_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    from backend.services.asset_deep_dive_service import AssetDeepDiveService
    service = AssetDeepDiveService(db)
    analysis = service.analyze_asset(asset)

    # 如果是文本兜底得到的表格，也落回结构化字段，让 RAG 后续可以检索到更干净的表格内容。
    if asset.asset_type == "table" and analysis["table"].get("headers"):
        asset.structured_content_json = json.dumps(analysis["table"], ensure_ascii=False)
        asset.parse_status = "success"
        asset.parser_version = "asset_deep_dive_v1"
        db.add(asset)
        db.commit()
        _refresh_paper_index(db, paper_id)

    return analysis


@router.post(
    "/{paper_id}/assets/{asset_id}/kg-facts",
    response_model=schemas.AssetKGFactBuildResponse,
    summary="从图表生成 KG 候选事实",
    description="从结果表中识别 method/dataset/metric/score，并写入 statement-based KG。",
)
def build_asset_kg_facts(
    paper_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
):
    asset = (
        db.query(models.Asset)
        .filter(models.Asset.id == asset_id, models.Asset.paper_id == paper_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.asset_type != "table":
        raise HTTPException(status_code=400, detail="当前仅支持 table 资源生成结果事实")

    from backend.services.asset_deep_dive_service import AssetDeepDiveService
    result = AssetDeepDiveService(db).build_kg_facts(asset)
    _refresh_paper_index(db, paper_id)
    return result


@router.delete(
    "/{paper_id}",
    summary="删除论文",
    description="删除指定论文及其关联的章节树、资源和抽取结果。同时删除本地 PDF 文件。",
)
def delete_paper(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    # 删除本地 PDF
    if paper.pdf_path and os.path.exists(paper.pdf_path):
        os.remove(paper.pdf_path)

    # 删除抽取结果
    db.query(models.PaperExtraction).filter(models.PaperExtraction.paper_id == paper_id).delete()
    db.query(models.PaperReferenceEdge).filter(
        (models.PaperReferenceEdge.source_paper_id == paper_id) |
        (models.PaperReferenceEdge.target_paper_id == paper_id)
    ).delete(synchronize_session=False)
    db.query(models.ReferenceCandidate).filter(models.ReferenceCandidate.source_paper_id == paper_id).delete(synchronize_session=False)
    db.query(models.ParsedReference).filter(models.ParsedReference.source_paper_id == paper_id).delete(synchronize_session=False)
    db.query(models.ReferenceImportJob).filter(models.ReferenceImportJob.source_paper_id == paper_id).delete(synchronize_session=False)
    st_ids = [sid for (sid,) in db.query(models.KGStatement.id).filter(models.KGStatement.paper_id == paper_id).all()]
    if st_ids:
        db.query(models.KGEvidenceLink).filter(models.KGEvidenceLink.statement_id.in_(st_ids)).delete(synchronize_session=False)
    db.query(models.KGStatement).filter(models.KGStatement.paper_id == paper_id).delete(synchronize_session=False)
    # 删除任务
    db.query(models.ParseTask).filter(models.ParseTask.paper_id == paper_id).delete()

    db.delete(paper)
    db.commit()
    return {"success": True, "message": f"Paper {paper_id} deleted"}


@router.post(
    "/{paper_id}/parse",
    response_model=schemas.ParseTaskResponse,
    summary="触发论文解析",
    description="创建解析任务，对 PDF 执行文本提取、章节树构建和四维要素抽取。支持同步/异步模式。",
)
def parse_paper(
    paper_id: int,
    async_mode: bool = Query(False, description="是否异步解析，true 时立即返回 queued"),
    db: Session = Depends(get_db),
):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    task = models.ParseTask(paper_id=paper_id, task_type='parse', status='queued')
    db.add(task)
    paper.status = 'queued'
    paper.parse_error = None
    db.add(paper)
    db.commit()
    db.refresh(task)

    def _run_parse_background(tid: int):
        local_db = SessionLocal()
        try:
            task_row = local_db.query(models.ParseTask).filter(models.ParseTask.id == tid).first()
            if not task_row:
                return
            from backend.services.task_runner import TaskRunner
            TaskRunner(local_db).run_parse(task_row)
        finally:
            local_db.close()

    if async_mode:
        # 异步执行，接口立即返回 queued 状态，便于前端展示阶段流
        th = threading.Thread(target=_run_parse_background, args=(task.id,), daemon=True)
        th.start()
        db.refresh(task)
        return task

    # 保持默认同步语义，兼容现有测试和调用方
    from backend.services.task_runner import TaskRunner
    task = TaskRunner(db).run_parse(task)
    db.refresh(task)
    return task


@router.get(
    "/{paper_id}/tasks",
    response_model=List[schemas.ParseTaskResponse],
    summary="论文任务列表",
    description="获取指定论文的任务队列，用于前端状态追踪。",
)
def get_paper_tasks(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    tasks = (
        db.query(models.ParseTask)
        .filter(models.ParseTask.paper_id == paper_id)
        .order_by(models.ParseTask.id.desc())
        .all()
    )
    return tasks


@router.get(
    "/{paper_id}/nodes",
    response_model=List[schemas.DocumentNodeResponse],
    summary="章节树",
    description="获取论文解析后的章节节点列表（邻接列表结构）。",
)
def get_paper_nodes(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return db.query(models.DocumentNode).filter(models.DocumentNode.paper_id == paper_id).all()


@router.get(
    "/{paper_id}/assets",
    response_model=List[schemas.AssetResponse],
    summary="资源列表",
    description="获取论文中提取的图片、表格等多模态资源。",
)
def get_paper_assets(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    # 优先按 paper_id 查询（新数据），兼容按 node_id 查旧数据
    from sqlalchemy import or_
    node_ids = [n.id for n in db.query(models.DocumentNode).filter(models.DocumentNode.paper_id == paper_id).all()]
    return db.query(models.Asset).filter(
        or_(
            models.Asset.paper_id == paper_id,
            models.Asset.node_id.in_(node_ids) if node_ids else False,
        )
    ).all()


@router.get(
    "/{paper_id}/extraction",
    response_model=List[schemas.PaperExtractionResponse],
    summary="四维抽取结果",
    description="获取论文的 Problem/Method/Datasets/Metrics 抽取结果，每条包含溯源信息（页码、节点、原文引用）。",
)
def get_paper_extraction(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    rows = (
        db.query(models.PaperExtraction)
        .filter(models.PaperExtraction.paper_id == paper_id)
        .order_by(models.PaperExtraction.created_at.desc())
        .all()
    )

    return [_convert_extraction(r, db) for r in rows]


@router.post(
    "/{paper_id}/extract",
    response_model=schemas.PaperExtractionResponse,
    summary="重新抽取四维要素",
    description="使用当前 LLM 配置对已解析论文重新运行四维抽取（Problem/Method/Datasets/Metrics），替换旧结果。",
)
def re_extract_paper(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    if paper.status not in ("ready", "needs_review"):
        raise HTTPException(status_code=400, detail=f"论文状态为 {paper.status}，需先完成解析")

    # 从已有节点重建文本
    nodes = (
        db.query(models.DocumentNode)
        .filter(models.DocumentNode.paper_id == paper_id)
        .order_by(models.DocumentNode.order_index)
        .all()
    )
    if not nodes:
        raise HTTPException(status_code=400, detail="论文没有解析出章节节点，请先重新解析")

    text = "\n\n".join(
        f"{n.title or ''}\n{n.content or ''}" for n in nodes
    ).strip()

    # 尝试从 PDF 获取分页文本
    page_texts: list = []
    if paper.pdf_path:
        try:
            from backend.services.pdf_parser import PDFParser
            parse_result = PDFParser().extract_text(paper.pdf_path)
            raw_pages = parse_result.get("pages", [])
            page_texts = [p["text"] if isinstance(p, dict) else (p or "") for p in raw_pages]
        except Exception:
            pass

    # 查询已有 assets
    assets = db.query(models.Asset).filter(models.Asset.paper_id == paper.id).all()

    project = db.query(models.Project).filter(models.Project.id == paper.project_id).first()
    scenario = project.scenario if project else models.ProjectScenario.general

    from backend.services.extraction_service import ExtractionService
    extracted = ExtractionService().extract(text, page_texts, nodes, scenario, assets=assets)

    first_node = nodes[0] if nodes else None
    default_node_id = first_node.id if first_node else None

    def _dim_summary(dim_data):
        if isinstance(dim_data, dict):
            return dim_data.get('summary', dim_data.get('text', ''))
        return ''

    def _dim_first_text_evidence(dim_data, fallback_node_id):
        if not isinstance(dim_data, dict):
            return None, fallback_node_id, ''
        evidences = dim_data.get('evidence', [])
        for ev in evidences:
            if ev.get('type') == 'text':
                return ev.get('page'), ev.get('node_id') or fallback_node_id, ev.get('quote', '')
        return None, fallback_node_id, ''

    prob = extracted.get('problem', {})
    meth = extracted.get('method', {})
    data = extracted.get('datasets', {})
    metr = extracted.get('metrics', {})

    prob_page, prob_nid, prob_quote = _dim_first_text_evidence(prob, default_node_id)
    meth_page, meth_nid, meth_quote = _dim_first_text_evidence(meth, default_node_id)
    data_page, data_nid, data_quote = _dim_first_text_evidence(data, default_node_id)
    metr_page, metr_nid, metr_quote = _dim_first_text_evidence(metr, default_node_id)

    # 删除旧证据和旧抽取结果
    db.query(models.ExtractionEvidence).filter(
        models.ExtractionEvidence.paper_extraction_id.in_(
            db.query(models.PaperExtraction.id).filter(
                models.PaperExtraction.paper_id == paper.id
            )
        )
    ).delete(synchronize_session=False)
    db.query(models.PaperExtraction).filter(models.PaperExtraction.paper_id == paper.id).delete()

    paper_extraction = models.PaperExtraction(
        paper_id=paper.id,
        problem_text=_dim_summary(prob),
        problem_page=prob_page, problem_node_id=prob_nid, problem_quote=prob_quote,
        method_text=_dim_summary(meth),
        method_page=meth_page, method_node_id=meth_nid, method_quote=meth_quote,
        datasets_text=_dim_summary(data),
        datasets_page=data_page, datasets_node_id=data_nid, datasets_quote=data_quote,
        metrics_text=_dim_summary(metr),
        metrics_page=metr_page, metrics_node_id=metr_nid, metrics_quote=metr_quote,
        raw_llm_output=extracted.get('raw_llm_output'),
        confidence=extracted.get('confidence'),
        version=extracted.get('version')
    )
    db.add(paper_extraction)
    db.commit()
    db.refresh(paper_extraction)

    # 写 ExtractionEvidence
    for dim_name in ['problem', 'method', 'datasets', 'metrics']:
        dim_data = extracted.get(dim_name, {})
        if not isinstance(dim_data, dict):
            continue
        for ev in dim_data.get('evidence', []):
            evidence = models.ExtractionEvidence(
                paper_extraction_id=paper_extraction.id,
                dimension=dim_name,
                evidence_type=ev.get('type', 'text'),
                page=ev.get('page'),
                node_id=ev.get('node_id'),
                asset_id=ev.get('asset_id'),
                quote=ev.get('quote'),
                caption=ev.get('caption'),
                relevance_score=ev.get('relevance_score'),
            )
            db.add(evidence)
    db.commit()

    # 抽取刷新后同步刷新 KG
    try:
        from backend.services.kg_builder import KGBuildService
        KGBuildService(db).build_graph_for_paper(paper_id)
    except Exception:
        pass

    return _convert_extraction(paper_extraction, db)


@router.get(
    "/{paper_id}/evidences",
    response_model=List[schemas.ExtractionEvidenceResponse],
    summary="抽取证据列表",
    description="获取论文最新抽取的所有证据（文本、图、表），可按维度过滤。",
)
def get_paper_evidences(
    paper_id: int,
    dimension: str = Query(None, description="过滤维度: problem/method/datasets/metrics"),
    db: Session = Depends(get_db),
):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    # 取最新一条 extraction
    latest = (
        db.query(models.PaperExtraction)
        .filter(models.PaperExtraction.paper_id == paper_id)
        .order_by(models.PaperExtraction.created_at.desc())
        .first()
    )
    if not latest:
        return []

    q = db.query(models.ExtractionEvidence).filter(
        models.ExtractionEvidence.paper_extraction_id == latest.id
    )
    if dimension:
        q = q.filter(models.ExtractionEvidence.dimension == dimension)
    return q.order_by(models.ExtractionEvidence.id).all()


@router.post(
    "/import",
    response_model=schemas.PaperImportResponse,
    summary="导入外部论文",
    description="通过 DOI、arXiv ID 或 URL 导入外部论文。自动获取元数据并下载 PDF，然后进入现有解析流水线。",
)
def import_paper(payload: schemas.PaperImportRequest, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not any([payload.doi, payload.arxiv_id, payload.url]):
        raise HTTPException(status_code=400, detail="必须提供 doi、arxiv_id 或 url 中的至少一个")

    from backend.services.import_service import import_paper as do_import
    paper, metadata = do_import(
        db,
        project_id=payload.project_id,
        doi=payload.doi,
        arxiv_id=payload.arxiv_id,
        url=payload.url,
    )

    source_type = paper.source_type or "url"

    # 导入成功且拿到 PDF 后，自动入解析队列（异步）
    if paper.pdf_path:
        task = models.ParseTask(paper_id=paper.id, task_type='parse', status='queued')
        paper.status = 'queued'
        db.add(task)
        db.add(paper)
        db.commit()

        def _run_parse_background(tid: int):
            local_db = SessionLocal()
            try:
                task_row = local_db.query(models.ParseTask).filter(models.ParseTask.id == tid).first()
                if not task_row:
                    return
                from backend.services.task_runner import TaskRunner
                TaskRunner(local_db).run_parse(task_row)
            finally:
                local_db.close()

        th = threading.Thread(target=_run_parse_background, args=(task.id,), daemon=True)
        th.start()

    return schemas.PaperImportResponse(
        paper_id=paper.id,
        title=paper.title,
        source_type=source_type,
        status=paper.status,
        message=f"论文已导入 (source={source_type})",
        metadata=metadata or None,
    )


@router.get(
    "/{paper_id}/references",
    response_model=schemas.ReferenceListResponse,
    summary="参考文献列表",
    description="获取论文提取出的参考文献条目列表。",
)
def get_paper_references(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    refs = (
        db.query(models.Reference)
        .filter(models.Reference.paper_id == paper_id)
        .order_by(models.Reference.order_index)
        .all()
    )
    return schemas.ReferenceListResponse(items=refs, total=len(refs))


@router.post(
    "/{paper_id}/references/extract",
    response_model=schemas.ReferenceListResponse,
    summary="提取参考文献",
    description="从论文全文中提取参考文献并写入数据库。需要论文已完成解析。",
)
def extract_paper_references(paper_id: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    node_count = db.query(models.DocumentNode).filter(
        models.DocumentNode.paper_id == paper_id
    ).count()
    if node_count == 0:
        raise HTTPException(status_code=400, detail="论文尚未解析，请先执行 /parse")

    from backend.services.reference_service import extract_references
    refs = extract_references(db, paper_id)
    return schemas.ReferenceListResponse(items=refs, total=len(refs))


# ==========================
# Vision 分析
# ==========================

@router.post(
    "/{paper_id}/vision-analyze",
    response_model=schemas.VisionAnalysisResponse,
    summary="Vision 分析论文图片",
    description="对论文中所有 figure 类型 asset 运行多模态 vision 模型分析，输出 visual_summary、detected_labels、figure_role。已分析过的会跳过（除非 force=true）。",
)
def vision_analyze_paper(
    paper_id: int,
    force: bool = Query(False, description="是否强制重新分析已有结果的图片"),
    db: Session = Depends(get_db),
):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    figures = (
        db.query(models.Asset)
        .filter(models.Asset.paper_id == paper_id, models.Asset.asset_type == "figure")
        .all()
    )
    if not figures:
        return schemas.VisionAnalysisResponse(
            paper_id=paper_id, analyzed=0, results=[], message="论文中没有 figure 类型的资源"
        )

    from backend.services.vision_service import VisionService
    import json as _json

    vs = VisionService()
    results = []

    for asset in figures:
        # 跳过已分析的（除非 force）
        if asset.visual_summary and not force:
            results.append(schemas.VisionAnalysisResult(
                asset_id=asset.id,
                visual_summary=asset.visual_summary,
                detected_labels=_json.loads(asset.detected_labels_json) if asset.detected_labels_json else [],
                figure_role=asset.figure_role or "other",
            ))
            continue

        if not asset.file_path:
            continue

        analysis = vs.analyze_figure(asset.file_path, caption=asset.caption)

        # 持久化到 Asset
        asset.visual_summary = analysis.get("visual_summary", "")
        labels = analysis.get("detected_labels", [])
        asset.detected_labels_json = _json.dumps(labels, ensure_ascii=False)
        asset.figure_role = analysis.get("figure_role", "other")
        asset.vision_model = vs.vision_model or "mock"
        db.add(asset)

        results.append(schemas.VisionAnalysisResult(
            asset_id=asset.id,
            visual_summary=asset.visual_summary,
            detected_labels=labels,
            figure_role=asset.figure_role,
        ))

    db.commit()
    _refresh_paper_index(db, paper_id)

    return schemas.VisionAnalysisResponse(
        paper_id=paper_id,
        analyzed=len(results),
        results=results,
        message=f"成功分析 {len(results)} 张图片",
    )


@router.post(
    "/{paper_id}/assets/{asset_id}/vision-analyze",
    response_model=schemas.VisionAnalysisResult,
    summary="Vision 分析单张图片",
    description="对指定 asset 运行 vision 模型分析。",
)
def vision_analyze_single(
    paper_id: int,
    asset_id: int,
    db: Session = Depends(get_db),
):
    asset = (
        db.query(models.Asset)
        .filter(models.Asset.id == asset_id, models.Asset.paper_id == paper_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.asset_type != "figure":
        raise HTTPException(status_code=400, detail="仅支持 figure 类型的 asset")
    if not asset.file_path:
        raise HTTPException(status_code=400, detail="该 asset 没有关联文件")

    from backend.services.vision_service import VisionService
    import json as _json

    vs = VisionService()
    analysis = vs.analyze_figure(asset.file_path, caption=asset.caption)

    asset.visual_summary = analysis.get("visual_summary", "")
    labels = analysis.get("detected_labels", [])
    asset.detected_labels_json = _json.dumps(labels, ensure_ascii=False)
    asset.figure_role = analysis.get("figure_role", "other")
    asset.vision_model = vs.vision_model or "mock"
    db.add(asset)
    db.commit()
    _refresh_paper_index(db, paper_id)

    return schemas.VisionAnalysisResult(
        asset_id=asset.id,
        visual_summary=asset.visual_summary,
        detected_labels=labels,
        figure_role=asset.figure_role,
    )


# ==========================
# OCR 分析
# ==========================

@router.post(
    "/{paper_id}/ocr-analyze",
    summary="OCR 分析论文图片中的文字",
    description="对论文中所有 figure 类型 asset 运行 OCR 识别图内文字。",
)
def ocr_analyze_paper(
    paper_id: int,
    force: bool = Query(False, description="是否强制重新分析"),
    db: Session = Depends(get_db),
):
    paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    figures = (
        db.query(models.Asset)
        .filter(models.Asset.paper_id == paper_id, models.Asset.asset_type == "figure")
        .all()
    )

    from backend.services.ocr_service import OCRService
    analyzed = 0

    for asset in figures:
        if asset.ocr_text and not force:
            continue
        if not asset.file_path:
            continue

        result = OCRService.ocr_image(asset.file_path)
        if result.get("text"):
            asset.ocr_text = result["text"]
            asset.ocr_engine = result.get("engine", "unknown")
            db.add(asset)
            analyzed += 1

    db.commit()
    _refresh_paper_index(db, paper_id)

    return {
        "paper_id": paper_id,
        "analyzed": analyzed,
        "total_figures": len(figures),
        "message": f"成功 OCR 识别 {analyzed} 张图片中的文字",
    }
