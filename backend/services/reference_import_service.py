"""Reference expansion import orchestration."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
import logging
import os
import threading
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend import models
from backend.database import SessionLocal
from backend.services.arxiv_client import ArxivClient, ArxivPaperMetadata
from backend.services.citation_matcher import match_reference_to_arxiv, normalize_title
from backend.services.import_service import UPLOAD_DIR, _download_pdf, _sanitize_filename
from backend.services.reference_parser import (
    ParsedReferenceData,
    extract_references_section,
    is_title_searchable_reference,
    normalize_arxiv_id,
    parse_reference_entry,
    split_reference_entries,
)
from backend.services.scholarly_client import ScholarlyClient

logger = logging.getLogger("structura.reference_import")

DEFAULT_MAX_REFERENCES = 50
HARD_MAX_REFERENCES = 100
TITLE_SEARCH_MAX_RESULTS = 5
CITING_SEARCH_MAX_RESULTS = 50


class ReferenceImportError(ValueError):
    pass


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _json_loads(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except Exception:
        return fallback


def _full_text_for_paper(db: Session, paper: models.Paper) -> str:
    if paper.markdown_content and paper.markdown_content.strip():
        return paper.markdown_content
    nodes = (
        db.query(models.DocumentNode)
        .filter(models.DocumentNode.paper_id == paper.id)
        .order_by(models.DocumentNode.order_index)
        .all()
    )
    return "\n\n".join(
        f"{node.title or ''}\n{node.content or ''}".strip()
        for node in nodes
        if (node.title or node.content)
    )


def _metadata_from_candidate(candidate: models.ReferenceCandidate) -> ArxivPaperMetadata:
    return ArxivPaperMetadata(
        arxiv_id=candidate.arxiv_id or "",
        title=candidate.title or "",
        authors=_json_loads(candidate.authors_json, []),
        summary=candidate.summary,
        published_at=candidate.published_at,
        updated_at=candidate.updated_at,
        categories=_json_loads(candidate.categories_json, []),
        abs_url=candidate.abs_url,
        pdf_url=candidate.pdf_url,
        doi=candidate.doi,
        license=candidate.license,
        source=candidate.source or "arxiv",
    )


def _metadata_to_paper_json(
    candidate: models.ReferenceCandidate,
    source_paper_id: int,
) -> str:
    direction = _candidate_direction_from_source(candidate.source)
    return _json_dumps(
        {
            "source": candidate.source or "arxiv",
            "arxiv_id": normalize_arxiv_id(candidate.arxiv_id, strip_version=True),
            "arxiv_id_version": normalize_arxiv_id(candidate.arxiv_id),
            "abs_url": candidate.abs_url,
            "pdf_url": candidate.pdf_url,
            "doi": candidate.doi,
            "license": candidate.license,
            "categories": _json_loads(candidate.categories_json, []),
            "reference_candidate_id": candidate.id,
            "source_paper_id": source_paper_id,
            "imported_via": "backward_citation" if direction == "backward" else "reference_expansion",
            "citation_direction": direction,
            "imported_at": datetime.utcnow().isoformat(),
        }
    )


def _paper_source_type_for_candidate(candidate: models.ReferenceCandidate) -> str:
    if candidate.arxiv_id:
        return "arxiv"
    if candidate.doi:
        return "doi"
    return "url"


def _candidate_direction_from_source(source: str | None) -> str:
    return "backward" if source in {"openalex_citing", "semantic_scholar_citing"} else "forward"


def _keep_match(status: str, include_low_confidence: bool) -> bool:
    if status == "high_confidence":
        return True
    if include_low_confidence and status in {"low_confidence", "ambiguous"}:
        return True
    return False


class ReferenceImportService:
    def __init__(
        self,
        db: Session,
        arxiv_client: ArxivClient | None = None,
        scholarly_client: ScholarlyClient | None = None,
    ):
        self.db = db
        self.arxiv_client = arxiv_client or ArxivClient()
        self.scholarly_client = scholarly_client or ScholarlyClient()

    def _get_project_and_source(self, project_id: int, source_paper_id: int) -> tuple[models.Project, models.Paper]:
        project = self.db.query(models.Project).filter(models.Project.id == project_id).first()
        if not project:
            raise ReferenceImportError("Project not found")
        paper = (
            self.db.query(models.Paper)
            .filter(models.Paper.id == source_paper_id, models.Paper.project_id == project_id)
            .first()
        )
        if not paper:
            raise ReferenceImportError("Paper not found in project")
        return project, paper

    def discover_references_for_paper(
        self,
        project_id: int,
        source_paper_id: int,
        max_references: int = DEFAULT_MAX_REFERENCES,
        match_by_title: bool = False,
        include_low_confidence: bool = True,
    ) -> dict:
        _, paper = self._get_project_and_source(project_id, source_paper_id)
        max_refs = min(max(1, int(max_references or DEFAULT_MAX_REFERENCES)), HARD_MAX_REFERENCES)
        options = {
            "max_references": max_refs,
            "match_by_title": bool(match_by_title),
            "include_low_confidence": bool(include_low_confidence),
            "mode": "arxiv_id_exact_plus_title_search" if match_by_title else "arxiv_id_exact",
        }

        job = models.ReferenceImportJob(
            project_id=project_id,
            source_paper_id=source_paper_id,
            status="running",
            options_json=_json_dumps(options),
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        try:
            text = _full_text_for_paper(self.db, paper)
            if not text.strip():
                raise ReferenceImportError("论文尚未解析出文本，请先完成 PDF 解析")

            ref_section = extract_references_section(text)
            entries = split_reference_entries(ref_section)[:max_refs]
            parsed_refs: list[models.ParsedReference] = []
            matched = 0

            for entry in entries:
                parsed = parse_reference_entry(entry)
                parsed_ref = self._upsert_parsed_reference(project_id, source_paper_id, parsed)
                parsed_refs.append(parsed_ref)

                candidates: list[ArxivPaperMetadata] = []
                lookup_label = parsed.arxiv_id or parsed.title or parsed.raw_text[:80]
                try:
                    if parsed.arxiv_id:
                        metadata = self.arxiv_client.get_by_id(parsed.arxiv_id)
                        candidates = [metadata] if metadata else []
                    elif parsed.doi:
                        metadata = self.scholarly_client.get_crossref_by_doi(parsed.doi)
                        candidates = [metadata] if metadata else []
                    elif match_by_title and is_title_searchable_reference(parsed):
                        candidates = self.scholarly_client.search_openalex_by_title(
                            parsed.title,
                            max_results=TITLE_SEARCH_MAX_RESULTS,
                        )
                except Exception as exc:
                    logger.warning("arXiv lookup failed for %s: %s", lookup_label, exc)
                    continue
                if not candidates:
                    continue

                match = match_reference_to_arxiv(parsed, candidates)
                if not match.metadata or not _keep_match(match.status, include_low_confidence):
                    continue

                self._upsert_candidate(
                    project_id=project_id,
                    source_paper_id=source_paper_id,
                    parsed_reference_id=parsed_ref.id,
                    metadata=match.metadata,
                    confidence=match.confidence,
                    status=match.status,
                    is_selected_default=match.is_selected_default,
                )
                matched += 1

            job.status = "completed"
            job.total_references = len(entries)
            job.matched_count = matched
            job.updated_at = datetime.utcnow()
            self.db.add(job)
            self.db.commit()

            candidates = self.list_reference_candidates(project_id, source_paper_id)
            return {
                "job_id": job.id,
                "status": job.status,
                "total_references": job.total_references,
                "matched_count": job.matched_count,
                "high_confidence_count": sum(1 for c in candidates if c["match_status"] == "high_confidence"),
                "low_confidence_count": sum(1 for c in candidates if c["match_status"] == "low_confidence"),
                "ambiguous_count": sum(1 for c in candidates if c["match_status"] == "ambiguous"),
                "existing_count": sum(1 for c in candidates if c["import_status"] == "existing"),
                "candidates": candidates,
            }
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:2000]
            job.updated_at = datetime.utcnow()
            self.db.add(job)
            self.db.commit()
            raise

    def discover_citing_papers_for_paper(
        self,
        project_id: int,
        source_paper_id: int,
        max_results: int = 20,
        include_existing: bool = True,
    ) -> dict:
        """Discover papers that cite the current paper using OpenAlex."""
        _, paper = self._get_project_and_source(project_id, source_paper_id)
        max_refs = min(max(1, int(max_results or 20)), CITING_SEARCH_MAX_RESULTS)
        options = {
            "max_results": max_refs,
            "include_existing": bool(include_existing),
            "mode": "openalex_citing",
        }

        job = models.ReferenceImportJob(
            project_id=project_id,
            source_paper_id=source_paper_id,
            status="running",
            options_json=_json_dumps(options),
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        try:
            meta = _json_loads(paper.metadata_json, {})
            candidates = self.scholarly_client.search_openalex_citing(
                doi=paper.doi or meta.get("doi"),
                title=paper.title,
                openalex_id=meta.get("openalex_id") or meta.get("openalex_work_id"),
                max_results=max_refs,
            )
            matched = 0
            for metadata in candidates:
                if not metadata or not metadata.title:
                    continue
                metadata.source = "openalex_citing"
                parsed = ParsedReferenceData(
                    raw_text=f"Citing paper discovered by OpenAlex for paper:{source_paper_id}: {metadata.title}",
                    title=metadata.title,
                    authors=metadata.authors,
                    year=metadata.year,
                    doi=metadata.doi,
                    arxiv_id=metadata.arxiv_id,
                    parse_status="parsed",
                )
                parsed_ref = self._upsert_parsed_reference(project_id, source_paper_id, parsed)
                row = self._upsert_candidate(
                    project_id=project_id,
                    source_paper_id=source_paper_id,
                    parsed_reference_id=parsed_ref.id,
                    metadata=metadata,
                    confidence=0.90,
                    status="high_confidence",
                    is_selected_default=True,
                )
                if include_existing or row.import_status != "existing":
                    matched += 1

            job.status = "completed"
            job.total_references = len(candidates)
            job.matched_count = matched
            job.updated_at = datetime.utcnow()
            self.db.add(job)
            self.db.commit()

            all_candidates = self.list_reference_candidates(project_id, source_paper_id)
            citing_candidates = [
                c for c in all_candidates
                if c.get("source") == "openalex_citing" and (include_existing or c.get("import_status") != "existing")
            ]
            return {
                "job_id": job.id,
                "status": job.status,
                "total_references": job.total_references,
                "matched_count": len(citing_candidates),
                "high_confidence_count": sum(1 for c in citing_candidates if c["match_status"] == "high_confidence"),
                "low_confidence_count": sum(1 for c in citing_candidates if c["match_status"] == "low_confidence"),
                "ambiguous_count": sum(1 for c in citing_candidates if c["match_status"] == "ambiguous"),
                "existing_count": sum(1 for c in citing_candidates if c["import_status"] == "existing"),
                "candidates": citing_candidates,
            }
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:2000]
            job.updated_at = datetime.utcnow()
            self.db.add(job)
            self.db.commit()
            raise

    def _upsert_parsed_reference(
        self,
        project_id: int,
        source_paper_id: int,
        parsed: ParsedReferenceData,
    ) -> models.ParsedReference:
        existing = (
            self.db.query(models.ParsedReference)
            .filter(
                models.ParsedReference.project_id == project_id,
                models.ParsedReference.source_paper_id == source_paper_id,
                models.ParsedReference.raw_text == parsed.raw_text,
            )
            .first()
        )
        row = existing or models.ParsedReference(
            project_id=project_id,
            source_paper_id=source_paper_id,
            raw_text=parsed.raw_text,
        )
        row.title = parsed.title
        row.authors_json = _json_dumps(parsed.authors)
        row.year = parsed.year
        row.doi = parsed.doi
        row.arxiv_id = normalize_arxiv_id(parsed.arxiv_id, strip_version=True)
        row.parse_status = parsed.parse_status
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def _upsert_candidate(
        self,
        project_id: int,
        source_paper_id: int,
        parsed_reference_id: int,
        metadata: ArxivPaperMetadata,
        confidence: float,
        status: str,
        is_selected_default: bool,
    ) -> models.ReferenceCandidate:
        arxiv_key = normalize_arxiv_id(metadata.arxiv_id, strip_version=True)
        source = metadata.source or "arxiv"
        query = self.db.query(models.ReferenceCandidate).filter(
            models.ReferenceCandidate.project_id == project_id,
            models.ReferenceCandidate.source_paper_id == source_paper_id,
            models.ReferenceCandidate.source == source,
        )
        if arxiv_key:
            query = query.filter(models.ReferenceCandidate.arxiv_id == arxiv_key)
        elif metadata.doi:
            query = query.filter(models.ReferenceCandidate.doi == metadata.doi)
        else:
            query = query.filter(
                models.ReferenceCandidate.parsed_reference_id == parsed_reference_id,
                models.ReferenceCandidate.title == metadata.title,
            )
        existing = query.first()
        row = existing or models.ReferenceCandidate(
            project_id=project_id,
            source_paper_id=source_paper_id,
            parsed_reference_id=parsed_reference_id,
            source=source,
        )
        row.parsed_reference_id = parsed_reference_id
        row.arxiv_id = arxiv_key
        row.title = metadata.title
        row.authors_json = _json_dumps(metadata.authors)
        row.summary = metadata.summary
        row.published_at = metadata.published_at
        row.updated_at = metadata.updated_at
        row.categories_json = _json_dumps(metadata.categories)
        row.abs_url = metadata.abs_url
        row.pdf_url = metadata.pdf_url
        row.doi = metadata.doi
        row.license = metadata.license
        row.source = source
        row.match_confidence = f"{confidence:.4f}"
        row.match_status = status

        existing_paper = self.deduplicate_by_arxiv_id(project_id, arxiv_key)
        if not existing_paper and metadata.doi:
            existing_paper = self.deduplicate_by_doi(project_id, metadata.doi)
        if not existing_paper and metadata.title:
            existing_paper = self.deduplicate_by_title(project_id, metadata.title)

        if existing_paper:
            row.is_selected_default = 0
            if row.import_status in (None, "pending", "skipped"):
                row.import_status = "existing"
        else:
            row.is_selected_default = 1 if is_selected_default and status == "high_confidence" else 0
            if row.import_status == "existing":
                row.import_status = "pending"

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def list_reference_candidates(
        self,
        project_id: int,
        source_paper_id: int,
        match_status: str | None = None,
        import_status: str | None = None,
    ) -> list[dict]:
        self._get_project_and_source(project_id, source_paper_id)
        query = self.db.query(models.ReferenceCandidate).filter(
            models.ReferenceCandidate.project_id == project_id,
            models.ReferenceCandidate.source_paper_id == source_paper_id,
        )
        if match_status:
            query = query.filter(models.ReferenceCandidate.match_status == match_status)
        if import_status:
            query = query.filter(models.ReferenceCandidate.import_status == import_status)

        rows = query.order_by(models.ReferenceCandidate.id).all()
        return [self._serialize_candidate(row) for row in rows]

    def _serialize_candidate(self, candidate: models.ReferenceCandidate) -> dict:
        existing = None
        if candidate.arxiv_id:
            existing = self.deduplicate_by_arxiv_id(candidate.project_id, candidate.arxiv_id)
        if not existing and candidate.doi:
            existing = self.deduplicate_by_doi(candidate.project_id, candidate.doi)
        if not existing and candidate.title:
            existing = self.deduplicate_by_title(candidate.project_id, candidate.title)

        edge = (
            self.db.query(models.PaperReferenceEdge)
            .filter(models.PaperReferenceEdge.reference_candidate_id == candidate.id)
            .first()
        )
        if edge:
            existing = self.db.get(models.Paper, edge.target_paper_id) or existing

        published_year = candidate.published_at.year if candidate.published_at else None
        return {
            "id": candidate.id,
            "project_id": candidate.project_id,
            "source_paper_id": candidate.source_paper_id,
            "parsed_reference_id": candidate.parsed_reference_id,
            "arxiv_id": candidate.arxiv_id,
            "title": candidate.title,
            "authors": _json_loads(candidate.authors_json, []),
            "summary": candidate.summary,
            "published_at": candidate.published_at,
            "updated_at": candidate.updated_at,
            "year": published_year,
            "categories": _json_loads(candidate.categories_json, []),
            "abs_url": candidate.abs_url,
            "pdf_url": candidate.pdf_url,
            "doi": candidate.doi,
            "license": candidate.license,
            "source": candidate.source,
            "match_confidence": float(candidate.match_confidence or 0),
            "match_status": candidate.match_status,
            "is_selected_default": bool(candidate.is_selected_default),
            "import_status": candidate.import_status,
            "existing_paper_id": existing.id if existing else None,
            "created_at": candidate.created_at,
            "imported_at": candidate.imported_at,
        }

    def import_selected_references(
        self,
        project_id: int,
        source_paper_id: int,
        candidate_ids: list[int],
        download_pdf: bool = False,
        run_extraction: bool = False,
        build_kg: bool = False,
        skip_existing: bool = True,
    ) -> dict:
        self._get_project_and_source(project_id, source_paper_id)
        if not candidate_ids:
            raise ReferenceImportError("candidate_ids cannot be empty")

        candidates = (
            self.db.query(models.ReferenceCandidate)
            .filter(
                models.ReferenceCandidate.project_id == project_id,
                models.ReferenceCandidate.source_paper_id == source_paper_id,
                models.ReferenceCandidate.id.in_(candidate_ids),
            )
            .order_by(models.ReferenceCandidate.id)
            .all()
        )
        found_ids = {c.id for c in candidates}
        missing = [cid for cid in candidate_ids if cid not in found_ids]
        if missing:
            raise ReferenceImportError(f"Candidate not found: {missing}")

        effective_download_pdf = bool(download_pdf or build_kg)
        effective_run_extraction = bool(run_extraction or build_kg)
        imported: list[int] = []
        reused: list[int] = []
        edge_ids: list[int] = []
        failed: list[dict] = []
        queued_tasks: list[int] = []
        kg_built: list[int] = []
        kg_failed: list[dict] = []

        for candidate in candidates:
            try:
                paper, created = self._paper_for_candidate(project_id, source_paper_id, candidate, skip_existing)
                if paper.id in reused or paper.id in imported:
                    pass
                elif created:
                    imported.append(paper.id)
                else:
                    reused.append(paper.id)

                if effective_download_pdf and not paper.pdf_path:
                    self._download_candidate_pdf(candidate, paper)

                if effective_run_extraction and paper.pdf_path:
                    if build_kg and self._has_extraction(paper.id):
                        try:
                            self._build_kg_now(paper.id)
                            kg_built.append(paper.id)
                        except Exception as kg_exc:
                            logger.exception("Reference candidate KG build failed candidate=%s", candidate.id)
                            kg_failed.append({"candidate_id": candidate.id, "error": str(kg_exc)})
                    else:
                        task = self._queue_parse_task(paper)
                        if task:
                            queued_tasks.append(task.id)
                elif build_kg:
                    try:
                        self._build_kg_now(paper.id)
                        kg_built.append(paper.id)
                    except Exception as kg_exc:
                        logger.exception("Reference candidate KG build failed candidate=%s", candidate.id)
                        kg_failed.append({"candidate_id": candidate.id, "error": str(kg_exc)})

                if _candidate_direction_from_source(candidate.source) == "backward":
                    edge = self._ensure_edge(
                        source_paper_id=paper.id,
                        target_paper_id=source_paper_id,
                        candidate=candidate,
                        source="backward_citation",
                    )
                else:
                    edge = self._ensure_edge(
                        source_paper_id=source_paper_id,
                        target_paper_id=paper.id,
                        candidate=candidate,
                    )
                edge_ids.append(edge.id)
                candidate.import_status = "imported"
                candidate.imported_at = datetime.utcnow()
                self.db.add(candidate)
                self.db.commit()
            except Exception as exc:
                logger.exception("Reference candidate import failed candidate=%s", candidate.id)
                candidate.import_status = "failed"
                self.db.add(candidate)
                self.db.commit()
                failed.append({"candidate_id": candidate.id, "error": str(exc)})

        return {
            "status": "partial_success" if failed or kg_failed else "success",
            "imported_count": len(imported),
            "reused_count": len(reused),
            "failed_count": len(failed),
            "created_paper_ids": imported,
            "reused_paper_ids": reused,
            "edge_ids": edge_ids,
            "queued_task_ids": queued_tasks,
            "download_pdf": effective_download_pdf,
            "run_extraction": effective_run_extraction,
            "build_kg": bool(build_kg),
            "kg_built_paper_ids": kg_built,
            "kg_failed_count": len(kg_failed),
            "failures": failed,
        }

    def _paper_for_candidate(
        self,
        project_id: int,
        source_paper_id: int,
        candidate: models.ReferenceCandidate,
        skip_existing: bool,
    ) -> tuple[models.Paper, bool]:
        existing = self.deduplicate_by_arxiv_id(project_id, candidate.arxiv_id)
        if not existing and candidate.doi:
            existing = self.deduplicate_by_doi(project_id, candidate.doi)
        if not existing and candidate.title:
            existing = self.deduplicate_by_title(project_id, candidate.title)
        if existing and skip_existing:
            return existing, False

        metadata = _metadata_from_candidate(candidate)
        paper = models.Paper(
            project_id=project_id,
            title=metadata.title or f"arXiv:{candidate.arxiv_id}",
            authors=", ".join(metadata.authors) if metadata.authors else None,
            publish_year=metadata.year,
            abstract=metadata.summary,
            doi=metadata.doi,
            pdf_path="",
            status="needs_review",
            source_type=_paper_source_type_for_candidate(candidate),
            metadata_json=_metadata_to_paper_json(candidate, source_paper_id),
        )
        self.db.add(paper)
        self.db.commit()
        self.db.refresh(paper)
        return paper, True

    def _download_candidate_pdf(self, candidate: models.ReferenceCandidate, paper: models.Paper) -> None:
        if not candidate.pdf_url:
            raise ReferenceImportError("candidate has no pdf_url")
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        safe_name = _sanitize_filename(paper.title or candidate.arxiv_id or f"paper_{paper.id}")
        dest = os.path.join(UPLOAD_DIR, f"{timestamp}_{safe_name}.pdf")
        if not _download_pdf(candidate.pdf_url, dest):
            raise ReferenceImportError("PDF download failed")
        paper.pdf_path = dest
        paper.status = "uploaded"
        self.db.add(paper)
        self.db.commit()

    def _has_extraction(self, paper_id: int) -> bool:
        return (
            self.db.query(models.PaperExtraction.id)
            .filter(models.PaperExtraction.paper_id == paper_id)
            .first()
            is not None
        )

    def _build_kg_now(self, paper_id: int) -> None:
        from backend.services.kg_builder import KGBuildService

        KGBuildService(self.db).build_graph_for_paper(paper_id)

    def _queue_parse_task(self, paper: models.Paper) -> Optional[models.ParseTask]:
        existing_running = (
            self.db.query(models.ParseTask)
            .filter(
                models.ParseTask.paper_id == paper.id,
                models.ParseTask.task_type == "parse",
                models.ParseTask.status.in_(["queued", "running"]),
            )
            .first()
        )
        if existing_running:
            return existing_running

        task = models.ParseTask(paper_id=paper.id, task_type="parse", status="queued")
        paper.status = "queued"
        self.db.add(task)
        self.db.add(paper)
        self.db.commit()
        self.db.refresh(task)

        def _run_parse_background(task_id: int):
            local_db = SessionLocal()
            try:
                task_row = local_db.query(models.ParseTask).filter(models.ParseTask.id == task_id).first()
                if not task_row:
                    return
                from backend.services.task_runner import TaskRunner

                TaskRunner(local_db).run_parse(task_row)
            finally:
                local_db.close()

        thread = threading.Thread(target=_run_parse_background, args=(task.id,), daemon=True)
        thread.start()
        return task

    def _ensure_edge(
        self,
        source_paper_id: int,
        target_paper_id: int,
        candidate: models.ReferenceCandidate,
        source: str = "reference_import",
    ) -> models.PaperReferenceEdge:
        edge = (
            self.db.query(models.PaperReferenceEdge)
            .filter(
                models.PaperReferenceEdge.project_id == candidate.project_id,
                models.PaperReferenceEdge.source_paper_id == source_paper_id,
                models.PaperReferenceEdge.target_paper_id == target_paper_id,
                models.PaperReferenceEdge.relation_type == "cites",
            )
            .first()
        )
        if edge:
            return edge
        edge = models.PaperReferenceEdge(
            project_id=candidate.project_id,
            source_paper_id=source_paper_id,
            target_paper_id=target_paper_id,
            parsed_reference_id=candidate.parsed_reference_id,
            reference_candidate_id=candidate.id,
            confidence=candidate.match_confidence,
            source=source,
        )
        self.db.add(edge)
        self.db.commit()
        self.db.refresh(edge)
        return edge

    def deduplicate_by_arxiv_id(self, project_id: int, arxiv_id: str | None) -> Optional[models.Paper]:
        key = normalize_arxiv_id(arxiv_id, strip_version=True)
        if not key:
            return None
        papers = self.db.query(models.Paper).filter(models.Paper.project_id == project_id).all()
        for paper in papers:
            meta = _json_loads(paper.metadata_json, {})
            paper_id = normalize_arxiv_id(meta.get("arxiv_id"), strip_version=True)
            versioned = normalize_arxiv_id(meta.get("arxiv_id_version"), strip_version=True)
            if paper_id == key or versioned == key:
                return paper
        return None

    def deduplicate_by_doi(self, project_id: int, doi: str | None) -> Optional[models.Paper]:
        key = (doi or "").strip().lower()
        if not key:
            return None
        papers = self.db.query(models.Paper).filter(models.Paper.project_id == project_id).all()
        for paper in papers:
            if (paper.doi or "").strip().lower() == key:
                return paper
            meta = _json_loads(paper.metadata_json, {})
            if (meta.get("doi") or "").strip().lower() == key:
                return paper
        return None

    def deduplicate_by_title(self, project_id: int, title: str | None) -> Optional[models.Paper]:
        normalized = normalize_title(title)
        if not normalized:
            return None
        papers = self.db.query(models.Paper).filter(models.Paper.project_id == project_id).all()
        for paper in papers:
            if normalize_title(paper.title) == normalized:
                return paper
        return None

    def get_project_reference_graph(self, project_id: int) -> dict:
        project = self.db.query(models.Project).filter(models.Project.id == project_id).first()
        if not project:
            raise ReferenceImportError("Project not found")

        papers = (
            self.db.query(models.Paper)
            .filter(models.Paper.project_id == project_id)
            .order_by(models.Paper.id)
            .all()
        )
        edges = (
            self.db.query(models.PaperReferenceEdge)
            .filter(models.PaperReferenceEdge.project_id == project_id)
            .order_by(models.PaperReferenceEdge.id)
            .all()
        )
        candidates = (
            self.db.query(models.ReferenceCandidate)
            .filter(models.ReferenceCandidate.project_id == project_id)
            .order_by(models.ReferenceCandidate.id)
            .all()
        )

        incoming = Counter(edge.target_paper_id for edge in edges)
        outgoing = Counter(edge.source_paper_id for edge in edges)
        nodes: list[dict] = []
        graph_edges: list[dict] = []

        for paper in papers:
            nodes.append(self._paper_graph_node(paper, incoming[paper.id], outgoing[paper.id]))

        represented_candidates = {edge.reference_candidate_id for edge in edges if edge.reference_candidate_id}
        for edge in edges:
            graph_edges.append({
                "id": f"edge:{edge.id}",
                "edge_type": "paper_edge",
                "source_id": f"paper:{edge.source_paper_id}",
                "target_id": f"paper:{edge.target_paper_id}",
                "relation_type": edge.relation_type,
                "source_paper_id": edge.source_paper_id,
                "target_paper_id": edge.target_paper_id,
                "candidate_id": edge.reference_candidate_id,
                "confidence": float(edge.confidence or 0),
                "source": edge.source,
                "import_status": "imported",
            })

        for candidate in candidates:
            if candidate.id in represented_candidates and candidate.import_status == "imported":
                continue
            candidate_node_id = f"candidate:{candidate.id}"
            direction = _candidate_direction_from_source(candidate.source)
            nodes.append(self._candidate_graph_node(candidate, direction))
            if direction == "backward":
                source_id = candidate_node_id
                target_id = f"paper:{candidate.source_paper_id}"
            else:
                source_id = f"paper:{candidate.source_paper_id}"
                target_id = candidate_node_id
            graph_edges.append({
                "id": f"candidate-edge:{candidate.id}",
                "edge_type": "candidate_edge",
                "source_id": source_id,
                "target_id": target_id,
                "relation_type": "cites",
                "source_paper_id": candidate.source_paper_id if direction == "forward" else None,
                "target_paper_id": candidate.source_paper_id if direction == "backward" else None,
                "candidate_id": candidate.id,
                "confidence": float(candidate.match_confidence or 0),
                "source": candidate.source or "reference_candidate",
                "import_status": candidate.import_status,
            })

        layer_counts = Counter(node["pool_layer"] for node in nodes)
        source_counts = Counter((node.get("source") or "unknown") for node in nodes)
        import_counts = Counter((candidate.import_status or "pending") for candidate in candidates)
        return {
            "project_id": project_id,
            "nodes": nodes,
            "edges": graph_edges,
            "stats": {
                "papers": len(papers),
                "paper_edges": len(edges),
                "candidates": len(candidates),
                "pending_candidates": sum(1 for c in candidates if c.import_status == "pending"),
                "by_layer": dict(layer_counts),
                "by_source": dict(source_counts),
                "by_import_status": dict(import_counts),
            },
        }

    def _paper_graph_node(self, paper: models.Paper, incoming_count: int, outgoing_count: int) -> dict:
        meta = _json_loads(paper.metadata_json, {})
        layer = "seed"
        if meta.get("citation_direction") == "backward" or meta.get("imported_via") == "backward_citation":
            layer = "citing"
        elif meta.get("imported_via") == "reference_expansion":
            layer = "cited"
        elif incoming_count > 0 and outgoing_count == 0:
            layer = "cited"
        arxiv_id = normalize_arxiv_id(meta.get("arxiv_id"), strip_version=True)
        return {
            "id": f"paper:{paper.id}",
            "node_type": "paper",
            "paper_id": paper.id,
            "candidate_id": None,
            "title": paper.title,
            "authors": paper.authors,
            "year": paper.publish_year,
            "doi": paper.doi or meta.get("doi"),
            "arxiv_id": arxiv_id,
            "source": paper.source_type or meta.get("source") or "paper",
            "status": paper.status,
            "pool_layer": layer,
            "import_status": "imported",
            "match_status": None,
            "confidence": 1.0,
            "abs_url": meta.get("abs_url"),
            "pdf_url": meta.get("pdf_url"),
        }

    def _candidate_graph_node(self, candidate: models.ReferenceCandidate, direction: str) -> dict:
        return {
            "id": f"candidate:{candidate.id}",
            "node_type": "candidate",
            "paper_id": None,
            "candidate_id": candidate.id,
            "title": candidate.title or "Untitled candidate",
            "authors": ", ".join(_json_loads(candidate.authors_json, [])) or None,
            "year": candidate.published_at.year if candidate.published_at else None,
            "doi": candidate.doi,
            "arxiv_id": candidate.arxiv_id,
            "source": candidate.source,
            "status": candidate.match_status,
            "pool_layer": "citing_candidate" if direction == "backward" else "cited_candidate",
            "import_status": candidate.import_status,
            "match_status": candidate.match_status,
            "confidence": float(candidate.match_confidence or 0),
            "abs_url": candidate.abs_url,
            "pdf_url": candidate.pdf_url,
        }

    def list_reference_edges(self, project_id: int, source_paper_id: int) -> list[dict]:
        self._get_project_and_source(project_id, source_paper_id)
        edges = (
            self.db.query(models.PaperReferenceEdge)
            .filter(
                models.PaperReferenceEdge.project_id == project_id,
                models.PaperReferenceEdge.source_paper_id == source_paper_id,
            )
            .order_by(models.PaperReferenceEdge.id)
            .all()
        )
        items: list[dict] = []
        for edge in edges:
            target = self.db.get(models.Paper, edge.target_paper_id)
            candidate = self.db.get(models.ReferenceCandidate, edge.reference_candidate_id) if edge.reference_candidate_id else None
            target_meta = _json_loads(target.metadata_json if target else None, {})
            items.append(
                {
                    "id": edge.id,
                    "project_id": edge.project_id,
                    "source_paper_id": edge.source_paper_id,
                    "target_paper_id": edge.target_paper_id,
                    "target_title": target.title if target else None,
                    "target_authors": target.authors if target else None,
                    "target_year": target.publish_year if target else None,
                    "arxiv_id": (candidate.arxiv_id if candidate else None) or target_meta.get("arxiv_id"),
                    "abs_url": (candidate.abs_url if candidate else None) or target_meta.get("abs_url"),
                    "pdf_url": (candidate.pdf_url if candidate else None) or target_meta.get("pdf_url"),
                    "confidence": float(edge.confidence or 0),
                    "relation_type": edge.relation_type,
                    "source": edge.source,
                    "import_status": candidate.import_status if candidate else None,
                    "created_at": edge.created_at,
                }
            )
        return items
