"""Project-level literature review and report generation."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from backend import models, schemas
from backend.services.kg_service import KGService
from backend.services.llm_client import LLMClient


DIMENSION_LABELS_ZH = {
    "problem": "研究问题",
    "method": "方法",
    "datasets": "数据集",
    "metrics": "指标",
}

DIMENSION_LABELS_EN = {
    "problem": "Problem",
    "method": "Method",
    "datasets": "Datasets",
    "metrics": "Metrics",
}


def _clip(value: str | None, limit: int = 420) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "..."


def _json_loads(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except Exception:
        return fallback


class ReportService:
    def __init__(self, db: Session):
        self.db = db

    def generate_project_report(
        self,
        project_id: int,
        payload: schemas.ReportGenerateRequest,
    ) -> schemas.ReportGenerateResponse:
        project = self.db.query(models.Project).filter(models.Project.id == project_id).first()
        if not project:
            raise ValueError("Project not found")

        papers = self._select_papers(project_id, payload.paper_ids)
        sources = self._source_refs(papers, payload.citation_style)
        source_by_id = {s.paper_id: s for s in sources}
        latest_extractions = self._latest_extractions([p.id for p in papers])
        language = "en" if payload.language == "en" else "zh"
        evidence_bundle = self._build_evidence_bundle(
            project=project,
            papers=papers,
            extractions=latest_extractions,
            sources=sources,
            payload=payload,
            language=language,
        )
        llm_result = self._generate_llm_sections(
            report_type=payload.report_type,
            language=language,
            topic=payload.topic or project.name,
            evidence_bundle=evidence_bundle,
        )

        sections = [
            schemas.ReportSection(**section)
            for section in llm_result.get("sections", [])
            if isinstance(section, dict) and section.get("title") and section.get("content")
        ]
        if not sections:
            sections = self._fallback_narrative_sections(project, papers, latest_extractions, payload, source_by_id, language)
        else:
            sections = self._ensure_section_citations(sections, sources, language)

        sections.append(self._matrix_section(papers, latest_extractions, source_by_id, language))
        if payload.include_kg:
            sections.append(self._kg_section(project_id, set(source_by_id), language))
        if payload.include_gap and not any(section.id in {"gaps", "gap-analysis"} for section in sections):
            sections.append(self._gap_section(papers, latest_extractions, source_by_id, language))
        if not any(section.id == "limitations" for section in sections):
            sections.append(self._limitations_section(papers, latest_extractions, language))
        if payload.include_references:
            sections.append(self._references_section(sources, language))

        title = self._report_title(project, payload, language)
        markdown = self._render_markdown(title, sections, language)
        stats = {
            "paper_count": len(papers),
            "extracted_paper_count": len(latest_extractions),
            "report_type": payload.report_type,
            "include_gap": payload.include_gap,
            "include_kg": payload.include_kg,
            "include_references": payload.include_references,
            "topic": payload.topic,
            "sections": len(sections),
            "generation_mode": llm_result.get("mode", "fallback"),
            "generation_model": llm_result.get("model"),
            "evidence_items": len(evidence_bundle.get("papers", [])) + len(evidence_bundle.get("kg_facts", [])),
        }

        return schemas.ReportGenerateResponse(
            project_id=project_id,
            title=title,
            report_type=payload.report_type,
            language=language,
            markdown=markdown,
            outline=sections,
            sources=sources,
            stats=stats,
            generated_at=datetime.utcnow(),
        )

    def _generate_llm_sections(
        self,
        report_type: str,
        language: str,
        topic: str,
        evidence_bundle: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            result = LLMClient().generate_report_sections(
                report_type=report_type,
                language=language,
                topic=topic,
                evidence_bundle=evidence_bundle,
            )
            return result if isinstance(result, dict) else {"sections": [], "mode": "fallback"}
        except Exception as exc:
            return {"sections": [], "mode": "fallback", "error": str(exc)}

    def _fallback_narrative_sections(
        self,
        project: models.Project,
        papers: list[models.Paper],
        extractions: dict[int, models.PaperExtraction],
        payload: schemas.ReportGenerateRequest,
        source_by_id: dict[int, schemas.ReportSourceRef],
        language: str,
    ) -> list[schemas.ReportSection]:
        sections = [self._summary_section(project, papers, extractions, payload, source_by_id, language)]
        if payload.include_gap:
            sections.append(self._gap_section(papers, extractions, source_by_id, language))
        return sections

    def _ensure_section_citations(
        self,
        sections: list[schemas.ReportSection],
        sources: list[schemas.ReportSourceRef],
        language: str,
    ) -> list[schemas.ReportSection]:
        """确保 LLM 生成的叙述章节至少保留可追溯引用。"""
        citations = [self._cite(source) for source in sources]
        if not citations:
            return sections
        default_refs = "、".join(citations[:5]) if language == "zh" else ", ".join(citations[:5])
        suffix = f"\n\n证据来源：{default_refs}。" if language == "zh" else f"\n\nEvidence sources: {default_refs}."

        fixed = []
        for section in sections:
            if section.id in {"generation-note", "limitations"}:
                fixed.append(section)
                continue
            if any(cite in section.content for cite in citations):
                fixed.append(section)
                continue
            fixed.append(schemas.ReportSection(
                id=section.id,
                title=section.title,
                content=(section.content.rstrip() + suffix),
            ))
        return fixed

    def _build_evidence_bundle(
        self,
        project: models.Project,
        papers: list[models.Paper],
        extractions: dict[int, models.PaperExtraction],
        sources: list[schemas.ReportSourceRef],
        payload: schemas.ReportGenerateRequest,
        language: str,
    ) -> dict[str, Any]:
        source_by_id = {s.paper_id: s for s in sources}
        kg_facts = self._kg_fact_rows(project.id, {p.id for p in papers})
        coverage = {
            dim: sum(1 for paper in papers if getattr(extractions.get(paper.id), f"{dim}_text", None))
            for dim in DIMENSION_LABELS_ZH
        }
        return {
            "project_id": project.id,
            "project_name": project.name,
            "scenario": getattr(project.scenario, "value", str(project.scenario)),
            "report_type": payload.report_type,
            "language": language,
            "topic": payload.topic or project.name,
            "include_gap": payload.include_gap,
            "include_kg": payload.include_kg,
            "paper_count": len(papers),
            "extracted_paper_count": len(extractions),
            "coverage": coverage,
            "papers": [
                self._paper_evidence_row(paper, extractions.get(paper.id), source_by_id[paper.id])
                for paper in papers
            ],
            "kg_facts": kg_facts[:30],
            "citation_policy": (
                "Use the citation field exactly, e.g. [P1]."
                if language == "en"
                else "关键判断必须使用 citation 字段原样标注来源，例如 [P1]。"
            ),
        }

    def _paper_evidence_row(
        self,
        paper: models.Paper,
        extraction: models.PaperExtraction | None,
        source: schemas.ReportSourceRef,
    ) -> dict[str, Any]:
        evidence = self._extraction_evidence(extraction.id) if extraction else []
        return {
            "paper_id": paper.id,
            "citation": self._cite(source),
            "title": paper.title,
            "authors": paper.authors,
            "year": paper.publish_year,
            "abstract": _clip(paper.abstract, 520),
            "status": paper.status,
            "problem": _clip(getattr(extraction, "problem_text", ""), 520) if extraction else "",
            "method": _clip(getattr(extraction, "method_text", ""), 520) if extraction else "",
            "datasets": _clip(getattr(extraction, "datasets_text", ""), 420) if extraction else "",
            "metrics": _clip(getattr(extraction, "metrics_text", ""), 420) if extraction else "",
            "confidence": getattr(extraction, "confidence", None) if extraction else None,
            "evidence": evidence[:8],
        }

    def _extraction_evidence(self, extraction_id: int) -> list[dict[str, Any]]:
        rows = (
            self.db.query(models.ExtractionEvidence)
            .filter(models.ExtractionEvidence.paper_extraction_id == extraction_id)
            .order_by(models.ExtractionEvidence.id)
            .all()
        )
        out = []
        for row in rows:
            out.append({
                "dimension": row.dimension,
                "type": row.evidence_type,
                "page": row.page,
                "node_id": row.node_id,
                "asset_id": row.asset_id,
                "quote": _clip(row.quote or row.caption, 260),
            })
        return out

    def _kg_fact_rows(self, project_id: int, paper_ids: set[int]) -> list[dict[str, Any]]:
        try:
            graph = KGService(self.db).get_project_graph(project_id=project_id, status="trusted", limit=400)
        except Exception:
            return []
        rows = []
        for item in graph.get("results", []):
            if item.get("paper_id") not in paper_ids:
                continue
            rows.append({
                "paper_id": item.get("paper_id"),
                "paper_title": item.get("paper_title"),
                "method": item.get("method"),
                "dataset": item.get("dataset"),
                "metric": item.get("metric"),
                "value": item.get("value_num") or item.get("value_text"),
                "confidence": item.get("confidence"),
                "status": item.get("status"),
            })
        return rows

    def _select_papers(self, project_id: int, paper_ids: list[int] | None) -> list[models.Paper]:
        query = self.db.query(models.Paper).filter(models.Paper.project_id == project_id)
        if paper_ids:
            unique_ids = list(dict.fromkeys(paper_ids))
            papers = query.filter(models.Paper.id.in_(unique_ids)).order_by(models.Paper.publish_year, models.Paper.id).all()
            found = {p.id for p in papers}
            missing = [pid for pid in unique_ids if pid not in found]
            if missing:
                raise ValueError(f"Paper not found in project: {missing}")
            return papers
        return query.order_by(models.Paper.publish_year, models.Paper.id).all()

    def _source_refs(self, papers: list[models.Paper], citation_style: str) -> list[schemas.ReportSourceRef]:
        refs = []
        for index, paper in enumerate(papers, start=1):
            if citation_style == "author_year":
                first_author = (paper.authors or "Unknown").split(",")[0].strip() or "Unknown"
                key = f"{first_author} {paper.publish_year or 'n.d.'}"
            else:
                key = f"P{index}"
            refs.append(schemas.ReportSourceRef(
                paper_id=paper.id,
                citation_key=key,
                title=paper.title,
                authors=paper.authors,
                year=paper.publish_year,
                doi=paper.doi,
                source_type=paper.source_type,
            ))
        return refs

    def _latest_extractions(self, paper_ids: list[int]) -> dict[int, models.PaperExtraction]:
        latest = {}
        for paper_id in paper_ids:
            row = (
                self.db.query(models.PaperExtraction)
                .filter(models.PaperExtraction.paper_id == paper_id)
                .order_by(models.PaperExtraction.created_at.desc())
                .first()
            )
            if row:
                latest[paper_id] = row
        return latest

    def _report_title(self, project: models.Project, payload: schemas.ReportGenerateRequest, language: str) -> str:
        topic = (payload.topic or project.name).strip()
        if payload.report_type == "gap_report":
            return f"{topic}：研究空白分析报告" if language == "zh" else f"{topic}: Research Gap Report"
        if payload.report_type == "technical_report":
            return f"{topic}：技术分析报告" if language == "zh" else f"{topic}: Technical Report"
        return f"{topic}：文献综述草稿" if language == "zh" else f"{topic}: Literature Review Draft"

    def _summary_section(
        self,
        project: models.Project,
        papers: list[models.Paper],
        extractions: dict[int, models.PaperExtraction],
        payload: schemas.ReportGenerateRequest,
        source_by_id: dict[int, schemas.ReportSourceRef],
        language: str,
    ) -> schemas.ReportSection:
        if language == "en":
            lines = [
                f"This draft summarizes {len(papers)} papers in project `{project.name}`.",
                f"{len(extractions)} papers currently have structured extractions.",
            ]
            if payload.topic:
                lines.append(f"Focus: {payload.topic}.")
            ready = [p for p in papers if p.id in extractions][:5]
            if ready:
                cited = ", ".join(self._cite(source_by_id[p.id]) for p in ready)
                lines.append(f"The synthesis is primarily grounded in {cited}.")
            return schemas.ReportSection(id="overview", title="Overview", content="\n".join(lines))

        lines = [
            f"本报告基于项目“{project.name}”中的 {len(papers)} 篇论文生成，其中 {len(extractions)} 篇已有结构化抽取结果。",
        ]
        if payload.topic:
            lines.append(f"当前聚焦主题为：{payload.topic}。")
        ready = [p for p in papers if p.id in extractions][:5]
        if ready:
            cited = "、".join(self._cite(source_by_id[p.id]) for p in ready)
            lines.append(f"下文综合主要依据 {cited} 等文献的研究问题、方法、数据集和指标抽取结果。")
        return schemas.ReportSection(id="overview", title="总体概览", content="\n".join(lines))

    def _matrix_section(
        self,
        papers: list[models.Paper],
        extractions: dict[int, models.PaperExtraction],
        source_by_id: dict[int, schemas.ReportSourceRef],
        language: str,
    ) -> schemas.ReportSection:
        labels = DIMENSION_LABELS_EN if language == "en" else DIMENSION_LABELS_ZH
        header = "| Paper | " + " | ".join(labels.values()) + " |"
        separator = "|---|" + "|".join("---" for _ in labels) + "|"
        rows = [header, separator]
        for paper in papers:
            ext = extractions.get(paper.id)
            cells = []
            for dim in labels:
                value = getattr(ext, f"{dim}_text", "") if ext else ""
                cells.append(_clip(value, 180).replace("|", "\\|") or "-")
            rows.append(f"| {self._cite(source_by_id[paper.id])} {paper.title.replace('|', ' ')} | " + " | ".join(cells) + " |")
        title = "Structured Comparison" if language == "en" else "结构化对比"
        intro = "The table below turns extracted dimensions into a review-ready comparison matrix." if language == "en" else "下表把四维抽取结果整理为可直接进入综述写作的对比矩阵。"
        return schemas.ReportSection(id="comparison", title=title, content=f"{intro}\n\n" + "\n".join(rows))

    def _kg_section(self, project_id: int, paper_ids: set[int], language: str) -> schemas.ReportSection:
        graph = KGService(self.db).get_project_graph(project_id=project_id, status="trusted", limit=400)
        results = [item for item in graph.get("results", []) if item["paper_id"] in paper_ids]
        by_type = graph.get("stats", {}).get("by_entity_type", {})
        lines = []
        if language == "en":
            lines.append(f"The project graph contains {len(graph.get('nodes', []))} entities and {len(graph.get('edges', []))} trusted relations.")
            if by_type:
                lines.append("Entity distribution: " + ", ".join(f"{k}: {v}" for k, v in by_type.items()) + ".")
            if results:
                lines.extend(["", "| Method | Dataset | Metric | Result | Paper |", "|---|---|---|---|---|"])
            title = "Knowledge Graph Facts"
        else:
            lines.append(f"项目级知识图谱当前包含 {len(graph.get('nodes', []))} 个实体和 {len(graph.get('edges', []))} 条可信关系。")
            if by_type:
                lines.append("实体分布：" + "，".join(f"{k}: {v}" for k, v in by_type.items()) + "。")
            if results:
                lines.extend(["", "| 方法 | 数据集 | 指标 | 结果 | 论文 |", "|---|---|---|---|---|"])
            title = "知识图谱事实"

        for item in results[:20]:
            value = item.get("value_num") or item.get("value_text") or "-"
            lines.append(
                f"| {item.get('method') or '-'} | {item.get('dataset') or '-'} | "
                f"{item.get('metric') or '-'} | {value} | {item.get('paper_title') or '-'} |"
            )
        if not results:
            lines.append("No benchmark result facts are available yet." if language == "en" else "目前尚未形成可用的 Benchmark 结果事实。")
        return schemas.ReportSection(id="kg-facts", title=title, content="\n".join(lines))

    def _gap_section(
        self,
        papers: list[models.Paper],
        extractions: dict[int, models.PaperExtraction],
        source_by_id: dict[int, schemas.ReportSourceRef],
        language: str,
    ) -> schemas.ReportSection:
        present = {dim: 0 for dim in DIMENSION_LABELS_ZH}
        examples = {dim: [] for dim in DIMENSION_LABELS_ZH}
        for paper in papers:
            ext = extractions.get(paper.id)
            if not ext:
                continue
            for dim in present:
                value = getattr(ext, f"{dim}_text", "") or ""
                if value.strip():
                    present[dim] += 1
                    if len(examples[dim]) < 2:
                        examples[dim].append(f"{self._cite(source_by_id[paper.id])} {_clip(value, 140)}")

        labels = DIMENSION_LABELS_EN if language == "en" else DIMENSION_LABELS_ZH
        lines = []
        for dim, label in labels.items():
            missing = len(papers) - present[dim]
            if language == "en":
                lines.append(f"- **{label}**: covered by {present[dim]}/{len(papers)} papers; missing or weak in {missing}.")
            else:
                lines.append(f"- **{label}**：{present[dim]}/{len(papers)} 篇论文已有覆盖，{missing} 篇缺失或较弱。")
            for ex in examples[dim]:
                lines.append(f"  - {ex}")
        title = "Gap-Oriented Observations" if language == "en" else "面向 Gap 的观察"
        return schemas.ReportSection(id="gaps", title=title, content="\n".join(lines))

    def _limitations_section(
        self,
        papers: list[models.Paper],
        extractions: dict[int, models.PaperExtraction],
        language: str,
    ) -> schemas.ReportSection:
        statuses = Counter(p.status for p in papers)
        not_extracted = len(papers) - len(extractions)
        if language == "en":
            content = (
                f"{not_extracted} papers do not yet have structured extractions. "
                f"Paper status distribution: {dict(statuses)}. "
                "This draft should be treated as an evidence-backed starting point and reviewed before submission."
            )
            return schemas.ReportSection(id="limitations", title="Limitations", content=content)
        content = (
            f"仍有 {not_extracted} 篇论文尚无结构化抽取结果。"
            f"当前论文状态分布为：{dict(statuses)}。"
            "因此，本报告应作为带证据支撑的初稿，在正式交付前继续人工审阅、补充引用和润色论证。"
        )
        return schemas.ReportSection(id="limitations", title="局限与后续工作", content=content)

    def _references_section(self, sources: list[schemas.ReportSourceRef], language: str) -> schemas.ReportSection:
        lines = []
        for source in sources:
            authors = source.authors or "Unknown Authors"
            year = source.year or "n.d."
            doi = f" DOI: {source.doi}." if source.doi else ""
            lines.append(f"- [{source.citation_key}] {authors}. ({year}). *{source.title}*.{doi}")
        title = "References" if language == "en" else "参考文献"
        return schemas.ReportSection(id="references", title=title, content="\n".join(lines) or "-")

    def _cite(self, source: schemas.ReportSourceRef) -> str:
        if source.citation_key.startswith("P"):
            return f"[{source.citation_key}]"
        return f"({source.citation_key})"

    def _render_markdown(self, title: str, sections: list[schemas.ReportSection], language: str) -> str:
        parts = [f"# {title}", ""]
        toc_title = "目录" if language == "zh" else "Table of Contents"
        parts.extend([f"## {toc_title}"])
        parts.extend(f"- {section.title}" for section in sections)
        parts.append("")
        for section in sections:
            parts.extend([f"## {section.title}", "", section.content.strip() or "-", ""])
        return "\n".join(parts).strip() + "\n"
