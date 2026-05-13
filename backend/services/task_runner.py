import logging
from datetime import datetime
from sqlalchemy.orm import Session
from backend import models
from .pdf_parser import PDFParser
from .ocr_service import OCRService
from .section_builder import SectionBuilder
from .asset_extractor import AssetExtractor
from .extraction_service import ExtractionService

logger = logging.getLogger("structura.task_runner")


class TaskRunner:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _build_markdown_from_nodes(nodes) -> str:
        blocks = []
        for index, node in enumerate(nodes or []):
            title = (getattr(node, 'title', None) or '').strip()
            content = (getattr(node, 'content', None) or '').strip()
            if not title and not content:
                continue

            if index == 0 and not title and content:
                lines = [line.strip() for line in content.splitlines() if line.strip()]
                if lines:
                    front_title = lines[0]
                    if 12 <= len(front_title) <= 220:
                        blocks.append(f"# {front_title}")
                        rest = '\n'.join(lines[1:]).strip()
                        if rest:
                            blocks.append(rest)
                        continue

            if title:
                level = max(1, min(6, (getattr(node, 'level', 0) or 0) + 1))
                blocks.append(f"{'#' * level} {title}")
            if content:
                blocks.append(content)

        return '\n\n'.join(blocks).strip()

    @staticmethod
    def _build_markdown_from_pages(pages) -> str:
        blocks = []
        for page in pages or []:
            if not isinstance(page, dict):
                continue
            page_no = page.get('page')
            page_text = (page.get('text') or '').strip()
            if not page_text:
                continue
            anchor = f"<span id=\"page-{page_no}-0\"></span>\n\n" if page_no else ''
            heading = f"## Page {page_no}\n\n" if page_no else ''
            blocks.append(f"{anchor}{heading}{page_text}".strip())

        return '\n\n'.join(blocks).strip()

    @classmethod
    def _ensure_markdown_content(cls, preferred_markdown: str | None, nodes, pages, raw_text: str | None) -> str:
        if preferred_markdown and preferred_markdown.strip():
            return preferred_markdown.strip()

        node_markdown = cls._build_markdown_from_nodes(nodes)
        if node_markdown:
            return node_markdown

        page_markdown = cls._build_markdown_from_pages(pages)
        if page_markdown:
            return page_markdown

        return (raw_text or '').strip()

    def run_parse(self, task: models.ParseTask):
        task.status = 'running'
        task.started_at = datetime.utcnow()
        self.db.add(task)
        paper = self.db.query(models.Paper).get(task.paper_id)
        if paper:
            # 阶段1：版面分析/OCR
            paper.status = 'parsing'
            self.db.add(paper)
        self.db.commit()
        logger.info(f"Task {task.id} started for paper {task.paper_id}")

        try:
            return self._do_parse(task)
        except Exception as e:
            logger.exception(f"Task {task.id} failed: {e}")
            task.status = 'failed'
            task.error_message = str(e)[:2000]
            task.finished_at = datetime.utcnow()
            paper = self.db.query(models.Paper).get(task.paper_id)
            if paper:
                paper.status = 'failed'
                paper.parse_error = str(e)[:2000]
            self.db.commit()
            return task

    def _do_parse(self, task: models.ParseTask):
        paper = self.db.query(models.Paper).get(task.paper_id)
        if not paper:
            task.status = 'failed'
            task.error_message = 'Paper not found'
            task.finished_at = datetime.utcnow()
            self.db.commit()
            return task

        parser = PDFParser()
        ocr = OCRService()

        # ──────── 优先 marker-pdf 转换 ────────
        marker_result = parser.parse_with_marker(paper.pdf_path, paper.id)
        preferred_markdown = None
        if marker_result:
            logger.info("Paper %s: marker-pdf succeeded, %d pages", paper.id, marker_result['page_count'])
            text = marker_result['text']
            page_count = marker_result['page_count']
            pages = marker_result['pages']
            preferred_markdown = marker_result.get('markdown')
        else:
            # ──────── 回退：PyMuPDF + OCR ────────
            logger.info("Paper %s: marker-pdf unavailable, falling back to PyMuPDF", paper.id)
            result = parser.extract_text(paper.pdf_path)
            page_count = result.get('page_count', 0)

            if result.get('text') and not result.get('quality_low'):
                text = result['text']
                pages = result.get('pages', [])
            else:
                if ocr.is_scanned_pdf(paper.pdf_path):
                    logger.info("Paper %s detected as scanned PDF, running full OCR", paper.id)
                    ocr_result = ocr.ocr_scanned_pdf(paper.pdf_path)
                else:
                    logger.info("Paper %s entering layout-aware OCR fallback", paper.id)
                    ocr_result = ocr.ocr_image(paper.pdf_path)
                text = ocr_result.get('text', '')
                page_count = ocr_result.get('page_count', page_count)
                pages = ocr_result.get('pages', result.get('pages', []))

        # 阶段2：LLM 定向抽取
        paper.page_count = page_count
        paper.language = paper.language or 'unknown'
        paper.status = 'extracting'

        self.db.add(paper)
        self.db.commit()

        # 构造章节节点
        nodes = SectionBuilder.split_into_nodes(text)
        self.db.query(models.DocumentNode).filter(models.DocumentNode.paper_id == paper.id).delete()
        self.db.commit()

        for n in nodes:
            node = models.DocumentNode(
                paper_id=paper.id,
                level=n['level'],
                order_index=n['order_index'],
                title=n['title'],
                content=n['content'],
                summary_cache=n['summary_cache']
            )
            self.db.add(node)
        self.db.commit()
        persisted_nodes = (
            self.db.query(models.DocumentNode)
            .filter(models.DocumentNode.paper_id == paper.id)
            .order_by(models.DocumentNode.order_index)
            .all()
        )

        paper.markdown_content = self._ensure_markdown_content(
            preferred_markdown,
            persisted_nodes,
            pages,
            text,
        )
        self.db.add(paper)
        self.db.commit()

        # 资产抽取（从 PDF 提取图片）
        pdf_assets = AssetExtractor.extract_assets_from_pdf(paper.pdf_path, paper.id)
        # 清理旧资产（按 paper_id 或 node_id）
        self.db.query(models.Asset).filter(
            (models.Asset.paper_id == paper.id) |
            models.Asset.node_id.in_([n.id for n in persisted_nodes])
        ).delete(synchronize_session=False)
        self.db.commit()

        for a in pdf_assets:
            # 按页码匹配最近的节点
            node_id = self._match_node_by_page(persisted_nodes, a.get('page'))
            asset = models.Asset(
                paper_id=paper.id,
                node_id=node_id,
                asset_type=a.get('asset_type', 'figure'),
                page=a.get('page'),
                caption=a.get('caption'),
                file_path=a.get('file_path') or '',
                bbox_json=a.get('bbox_json'),
                raw_text=a.get('raw_text'),
                structured_content_json=a.get('structured_content_json'),
                parse_status='success',
                parser_version='pymupdf-pdfplumber-v2',
            )
            self.db.add(asset)
        self.db.commit()
        asset_count = len(pdf_assets)
        fig_count = sum(1 for a in pdf_assets if a.get('asset_type') == 'figure')
        tbl_count = sum(1 for a in pdf_assets if a.get('asset_type') == 'table')
        logger.info(f"Paper {paper.id}: extracted {asset_count} assets ({fig_count} figures, {tbl_count} tables)")

        # 四维抽取（pages 是 [{'page':1,'text':'...'},...]，提取纯文本列表）
        extract_service = ExtractionService()
        project = self.db.query(models.Project).filter(models.Project.id == paper.project_id).first()
        scenario = project.scenario if project else models.ProjectScenario.general
        page_texts = [p["text"] if isinstance(p, dict) else (p or "") for p in pages]

        # 查询已持久化的 assets，传给抽取服务
        persisted_assets = (
            self.db.query(models.Asset)
            .filter(models.Asset.paper_id == paper.id)
            .all()
        )

        extracted = extract_service.extract(
            text, page_texts, persisted_nodes, scenario,
            assets=persisted_assets,
        )

        # 每次重解析前清理历史抽取和证据
        self.db.query(models.ExtractionEvidence).filter(
            models.ExtractionEvidence.paper_extraction_id.in_(
                self.db.query(models.PaperExtraction.id).filter(
                    models.PaperExtraction.paper_id == paper.id
                )
            )
        ).delete(synchronize_session=False)
        self.db.query(models.PaperExtraction).filter(models.PaperExtraction.paper_id == paper.id).delete()
        self.db.commit()

        # 写 PaperExtraction（summary 写入 *_text 字段，保持向后兼容）
        first_node = persisted_nodes[0] if persisted_nodes else None
        default_node_id = first_node.id if first_node else None

        def _dim_summary(dim_data):
            if isinstance(dim_data, dict):
                return dim_data.get('summary', dim_data.get('text', ''))
            return ''

        def _dim_first_text_evidence(dim_data, fallback_node_id):
            """从 evidence 中取第一条 text 类型的证据信息"""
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

        paper_extraction = models.PaperExtraction(
            paper_id=paper.id,
            problem_text=_dim_summary(prob),
            problem_page=prob_page,
            problem_node_id=prob_nid,
            problem_quote=prob_quote,
            method_text=_dim_summary(meth),
            method_page=meth_page,
            method_node_id=meth_nid,
            method_quote=meth_quote,
            datasets_text=_dim_summary(data),
            datasets_page=data_page,
            datasets_node_id=data_nid,
            datasets_quote=data_quote,
            metrics_text=_dim_summary(metr),
            metrics_page=metr_page,
            metrics_node_id=metr_nid,
            metrics_quote=metr_quote,
            raw_llm_output=extracted.get('raw_llm_output'),
            confidence=extracted.get('confidence'),
            version=extracted.get('version')
        )
        self.db.add(paper_extraction)
        self.db.commit()
        self.db.refresh(paper_extraction)

        # 写 ExtractionEvidence 行
        evidence_count = 0
        for dim_name in ['problem', 'method', 'datasets', 'metrics']:
            dim_data = extracted.get(dim_name, {})
            if not isinstance(dim_data, dict):
                continue
            for ev in dim_data.get('evidence', []):
                ev_type = ev.get('type', 'text')
                evidence = models.ExtractionEvidence(
                    paper_extraction_id=paper_extraction.id,
                    dimension=dim_name,
                    evidence_type=ev_type,
                    page=ev.get('page'),
                    node_id=ev.get('node_id'),
                    asset_id=ev.get('asset_id'),
                    quote=ev.get('quote'),
                    caption=ev.get('caption'),
                    relevance_score=ev.get('relevance_score'),
                )
                self.db.add(evidence)
                evidence_count += 1
        self.db.commit()
        logger.info(f"Paper {paper.id}: wrote {evidence_count} evidence records")

        # 构建论文级知识图谱（失败不影响主流程可用性）
        try:
            from backend.services.kg_builder import KGBuildService
            KGBuildService(self.db).build_graph_for_paper(paper.id)
        except Exception as kg_err:
            logger.warning("Paper %s: KG build skipped due to error: %s", paper.id, kg_err)

        paper.status = 'ready'
        self.db.add(paper)

        task.status = 'success'
        task.finished_at = datetime.utcnow()

        node_count = self.db.query(models.DocumentNode).filter(models.DocumentNode.paper_id == paper.id).count()
        elapsed = (task.finished_at - task.started_at).total_seconds()
        logger.info(
            f"Task {task.id} completed: "
            f"pages={paper.page_count}, nodes={node_count}, "
            f"elapsed={elapsed:.2f}s"
        )

        self.db.commit()
        return task

    @staticmethod
    def _match_node_by_page(nodes, page):
        """按页码匹配最近的章节节点。

        利用节点在全文中的位置估算其所在页码，
        每页约 3000 字符（学术论文双栏密排）。
        """
        if not nodes:
            return None
        if page is None:
            return nodes[0].id

        CHARS_PER_PAGE = 3000
        cumulative = 0
        best_node = nodes[0]
        for n in nodes:
            content_len = len(n.content or "")
            node_start_page = cumulative // CHARS_PER_PAGE + 1
            node_end_page = (cumulative + content_len) // CHARS_PER_PAGE + 1
            if node_start_page <= page <= node_end_page:
                best_node = n
                break
            if node_start_page > page:
                break
            best_node = n
            cumulative += content_len
        return best_node.id
