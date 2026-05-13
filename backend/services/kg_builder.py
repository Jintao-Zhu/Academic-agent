import json
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend import models
from backend.services.entity_normalizer import EntityNormalizer
from backend.services.statement_validator import StatementValidator


@dataclass
class BuildResult:
    paper_id: int
    extraction_id: Optional[int]
    candidates: int
    trusted: int
    rejected: int
    conflicts: int


class KGBuildService:
    """从抽取结果构建 statement-based KG。"""

    def __init__(self, db: Session):
        self.db = db
        self.normalizer = EntityNormalizer(db)
        self.validator = StatementValidator(db)

    @staticmethod
    def _split_items(text: str) -> List[str]:
        if not text:
            return []
        raw = re.split(r"[;,，；\n]| and |、", text)
        items = []
        for x in raw:
            x = (x or "").strip(" .:：")
            if len(x) < 2:
                continue
            items.append(x)
        # 去重并保序
        out = []
        seen = set()
        for it in items:
            key = it.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(it)
        return out[:12]

    @staticmethod
    def _extract_numeric_fragments(text: str) -> List[str]:
        if not text:
            return []
        return re.findall(r"-?\d+(?:\.\d+)?\s*%?", text)

    @staticmethod
    def _compact_name(text: str, limit: int = 120) -> str:
        compact = re.sub(r"\s+", " ", (text or "")).strip()
        return compact[:limit]

    def _evaluation_entity(
        self,
        paper_id: int,
        method_ent: Optional[models.KGEntity],
        dataset_ent: Optional[models.KGEntity],
        metric_ent: Optional[models.KGEntity],
        qualifiers: Optional[Dict] = None,
    ) -> Optional[models.KGEntity]:
        if not method_ent:
            return None

        dataset_key = dataset_ent.canonical_name if dataset_ent else "unknown-dataset"
        metric_key = metric_ent.canonical_name if metric_ent else "unknown-metric"
        canonical_name = f"eval:{paper_id}:{method_ent.canonical_name}:{dataset_key}:{metric_key}"
        row = (
            self.db.query(models.KGEntity)
            .filter(
                models.KGEntity.entity_type == "Evaluation",
                models.KGEntity.canonical_name == canonical_name,
            )
            .first()
        )
        if row:
            if qualifiers:
                row.meta_json = json.dumps(qualifiers, ensure_ascii=False)
                self.db.add(row)
                self.db.flush()
            return row

        display_name = self._compact_name(
            f"{method_ent.display_name} on {dataset_ent.display_name if dataset_ent else 'unknown dataset'}"
        )
        row = models.KGEntity(
            entity_type="Evaluation",
            display_name=display_name,
            canonical_name=canonical_name,
            aliases=json.dumps([display_name], ensure_ascii=False),
            meta_json=json.dumps(qualifiers or {}, ensure_ascii=False),
            version="v1",
        )
        self.db.add(row)
        self.db.flush()
        return row

    @staticmethod
    def _unique_nonempty(*values: Optional[str]) -> List[str]:
        out = []
        seen = set()
        for value in values:
            if not value:
                continue
            cleaned = str(value).strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(cleaned)
        return out

    def _parse_result_rows(
        self,
        extraction: models.PaperExtraction,
        grouped_ev: Dict[str, List[models.ExtractionEvidence]],
        method_entities: List[models.KGEntity],
        dataset_entities: List[models.KGEntity],
        metric_entities: List[models.KGEntity],
    ) -> List[Dict]:
        candidates = []
        method_ent = method_entities[0] if method_entities else None

        metric_quotes = grouped_ev.get("metrics", []) or []
        dataset_quotes = grouped_ev.get("datasets", []) or []

        metric_summary = extraction.metrics_text or ""
        dataset_summary = extraction.datasets_text or ""

        # 优先从证据中抽取数值，其次回退 summary
        seed_texts = self._unique_nonempty(
            *(ev.quote for ev in metric_quotes if getattr(ev, "quote", None)),
            *(ev.caption for ev in metric_quotes if getattr(ev, "caption", None)),
            metric_summary,
        )

        seen_values = set()
        for text in seed_texts:
            for raw_val in self._extract_numeric_fragments(text):
                key = raw_val.strip()
                if not key or key in seen_values:
                    continue
                seen_values.add(key)
                candidates.append({
                    "raw_value": raw_val,
                    "value_text": self._compact_name(text, 300),
                    "method_ent": method_ent,
                    "dataset_ent": dataset_entities[0] if dataset_entities else None,
                    "metric_ent": metric_entities[0] if metric_entities else None,
                    "qualifiers": {
                        "method_entity_id": method_ent.id if method_ent else None,
                        "dataset_entity_id": dataset_entities[0].id if dataset_entities else None,
                        "metric_entity_id": metric_entities[0].id if metric_entities else None,
                        "setting": self._compact_name(dataset_summary or metric_summary, 200),
                        "higher_is_better": True,
                    },
                    "metric_evidences": metric_quotes,
                    "dataset_evidences": dataset_quotes,
                    "confidence": extraction.confidence or "0.6",
                })

        return candidates

    def _create_statement(
        self,
        paper_id: int,
        extraction_id: Optional[int],
        statement_type: str,
        subject_entity_id: Optional[int],
        predicate: str,
        object_entity_id: Optional[int] = None,
        value_text: Optional[str] = None,
        qualifiers: Optional[Dict] = None,
        confidence: str = "0.6",
    ) -> models.KGStatement:
        st = models.KGStatement(
            statement_type=statement_type,
            subject_entity_id=subject_entity_id,
            predicate=predicate,
            object_entity_id=object_entity_id,
            value_text=value_text,
            qualifiers_json=json.dumps(qualifiers or {}, ensure_ascii=False),
            paper_id=paper_id,
            confidence=confidence,
            status="candidate",
            source_extraction_id=extraction_id,
        )
        self.db.add(st)
        self.db.flush()
        return st

    def _attach_evidences(self, statement_id: int, paper_id: int, ev_rows: List[models.ExtractionEvidence], fallback_text: str = "") -> int:
        count = 0
        for ev in ev_rows:
            snippet = (ev.quote or ev.caption or fallback_text or "").strip()
            if not snippet:
                continue
            link = models.KGEvidenceLink(
                statement_id=statement_id,
                paper_id=paper_id,
                node_id=ev.node_id,
                asset_id=ev.asset_id,
                page=ev.page,
                snippet=snippet[:1000],
                support_type=ev.evidence_type if ev.evidence_type else "text",
            )
            self.db.add(link)
            count += 1
        self.db.flush()
        return count

    def _latest_extraction(self, paper_id: int) -> Optional[models.PaperExtraction]:
        return (
            self.db.query(models.PaperExtraction)
            .filter(models.PaperExtraction.paper_id == paper_id)
            .order_by(models.PaperExtraction.created_at.desc())
            .first()
        )

    def _paper_entity(self, paper: models.Paper) -> models.KGEntity:
        row = (
            self.db.query(models.KGEntity)
            .filter(models.KGEntity.entity_type == "Paper", models.KGEntity.canonical_name == f"paper:{paper.id}")
            .first()
        )
        if row:
            return row
        row = models.KGEntity(
            entity_type="Paper",
            display_name=paper.title or f"Paper {paper.id}",
            canonical_name=f"paper:{paper.id}",
            aliases=json.dumps([paper.title or ""], ensure_ascii=False),
            meta_json=json.dumps({"paper_id": paper.id}, ensure_ascii=False),
            version="v1",
        )
        self.db.add(row)
        self.db.flush()
        return row

    def _collect_extraction_evidences(self, extraction_id: int) -> Dict[str, List[models.ExtractionEvidence]]:
        rows = (
            self.db.query(models.ExtractionEvidence)
            .filter(models.ExtractionEvidence.paper_extraction_id == extraction_id)
            .order_by(models.ExtractionEvidence.id)
            .all()
        )
        grouped = {"problem": [], "method": [], "datasets": [], "metrics": []}
        for r in rows:
            if r.dimension in grouped:
                grouped[r.dimension].append(r)
        return grouped

    def _clear_paper_graph(self, paper_id: int) -> None:
        statement_ids = [
            sid for (sid,) in self.db.query(models.KGStatement.id).filter(models.KGStatement.paper_id == paper_id).all()
        ]
        if statement_ids:
            self.db.query(models.KGEvidenceLink).filter(models.KGEvidenceLink.statement_id.in_(statement_ids)).delete(synchronize_session=False)
        self.db.query(models.KGStatement).filter(models.KGStatement.paper_id == paper_id).delete(synchronize_session=False)
        self.db.flush()

    def build_graph_for_paper(self, paper_id: int) -> BuildResult:
        self.normalizer.ensure_builtin_dictionary()

        paper = self.db.query(models.Paper).filter(models.Paper.id == paper_id).first()
        if not paper:
            return BuildResult(paper_id=paper_id, extraction_id=None, candidates=0, trusted=0, rejected=0, conflicts=0)

        extraction = self._latest_extraction(paper_id)
        self._clear_paper_graph(paper_id)

        if not extraction:
            self.db.commit()
            return BuildResult(paper_id=paper_id, extraction_id=None, candidates=0, trusted=0, rejected=0, conflicts=0)

        grouped_ev = self._collect_extraction_evidences(extraction.id)
        paper_entity = self._paper_entity(paper)

        created_statements: List[models.KGStatement] = []

        # 方法候选
        method_names = self._split_items(extraction.method_text or "")
        method_entities = []
        for m in method_names:
            method_ent = self.normalizer.get_or_create_entity("Method", m)
            if not method_ent:
                continue
            method_entities.append(method_ent)
            st = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="relation",
                subject_entity_id=paper_entity.id,
                predicate="proposes",
                object_entity_id=method_ent.id,
                value_text=m,
                confidence=extraction.confidence or "0.6",
            )
            self._attach_evidences(st.id, paper_id, grouped_ev.get("method", []), fallback_text=extraction.method_text or "")
            created_statements.append(st)

        # 任务候选（来自 problem）
        task_names = self._split_items(extraction.problem_text or "")
        for t in task_names[:4]:
            task_ent = self.normalizer.get_or_create_entity("Task", t)
            if not task_ent:
                continue
            st = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="relation",
                subject_entity_id=paper_entity.id,
                predicate="targets_task",
                object_entity_id=task_ent.id,
                value_text=t,
                confidence=extraction.confidence or "0.6",
            )
            self._attach_evidences(st.id, paper_id, grouped_ev.get("problem", []), fallback_text=extraction.problem_text or "")
            created_statements.append(st)

        # 数据集候选
        dataset_names = self._split_items(extraction.datasets_text or "")
        dataset_entities = []
        for d in dataset_names:
            ds_ent = self.normalizer.get_or_create_entity("Dataset", d)
            if not ds_ent:
                continue
            dataset_entities.append(ds_ent)
            # 以第一个方法为主体；没有方法则用论文实体
            subject_id = method_entities[0].id if method_entities else paper_entity.id
            st = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="relation",
                subject_entity_id=subject_id,
                predicate="evaluated_on",
                object_entity_id=ds_ent.id,
                value_text=d,
                confidence=extraction.confidence or "0.6",
            )
            self._attach_evidences(st.id, paper_id, grouped_ev.get("datasets", []), fallback_text=extraction.datasets_text or "")
            created_statements.append(st)

        # 指标候选
        metric_names = self._split_items(extraction.metrics_text or "")
        metric_entities = []
        for m in metric_names:
            mt_ent = self.normalizer.get_or_create_entity("Metric", m)
            if not mt_ent:
                continue
            metric_entities.append(mt_ent)
            subject_id = method_entities[0].id if method_entities else paper_entity.id
            st = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="relation",
                subject_entity_id=subject_id,
                predicate="measured_by",
                object_entity_id=mt_ent.id,
                value_text=m,
                confidence=extraction.confidence or "0.6",
            )
            self._attach_evidences(st.id, paper_id, grouped_ev.get("metrics", []), fallback_text=extraction.metrics_text or "")
            created_statements.append(st)

        # Evaluation + result：优先把“方法-数据集-指标-数值”落到可查询结构
        structured_results = self._parse_result_rows(
            extraction=extraction,
            grouped_ev=grouped_ev,
            method_entities=method_entities,
            dataset_entities=dataset_entities,
            metric_entities=metric_entities,
        )
        for result_item in structured_results:
            method_ent = result_item.get("method_ent")
            dataset_ent = result_item.get("dataset_ent")
            metric_ent = result_item.get("metric_ent")
            qualifiers = result_item.get("qualifiers") or {}

            evaluation_ent = self._evaluation_entity(
                paper_id=paper_id,
                method_ent=method_ent,
                dataset_ent=dataset_ent,
                metric_ent=metric_ent,
                qualifiers=qualifiers,
            )
            if evaluation_ent and method_ent:
                rel = self._create_statement(
                    paper_id=paper_id,
                    extraction_id=extraction.id,
                    statement_type="relation",
                    subject_entity_id=evaluation_ent.id,
                    predicate="evaluates_method",
                    object_entity_id=method_ent.id,
                    value_text=method_ent.display_name,
                    confidence=result_item.get("confidence", extraction.confidence or "0.6"),
                )
                self._attach_evidences(rel.id, paper_id, grouped_ev.get("metrics", []) + grouped_ev.get("datasets", []), fallback_text=result_item.get("value_text", ""))
                created_statements.append(rel)

            if evaluation_ent and dataset_ent:
                rel = self._create_statement(
                    paper_id=paper_id,
                    extraction_id=extraction.id,
                    statement_type="relation",
                    subject_entity_id=evaluation_ent.id,
                    predicate="evaluated_on",
                    object_entity_id=dataset_ent.id,
                    value_text=dataset_ent.display_name,
                    confidence=result_item.get("confidence", extraction.confidence or "0.6"),
                )
                self._attach_evidences(rel.id, paper_id, grouped_ev.get("datasets", []), fallback_text=result_item.get("value_text", ""))
                created_statements.append(rel)

            if evaluation_ent and metric_ent:
                rel = self._create_statement(
                    paper_id=paper_id,
                    extraction_id=extraction.id,
                    statement_type="relation",
                    subject_entity_id=evaluation_ent.id,
                    predicate="measured_by",
                    object_entity_id=metric_ent.id,
                    value_text=metric_ent.display_name,
                    confidence=result_item.get("confidence", extraction.confidence or "0.6"),
                )
                self._attach_evidences(rel.id, paper_id, grouped_ev.get("metrics", []), fallback_text=result_item.get("value_text", ""))
                created_statements.append(rel)

            result_st = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="result",
                subject_entity_id=evaluation_ent.id if evaluation_ent else (method_ent.id if method_ent else paper_entity.id),
                predicate="reports_result",
                object_entity_id=metric_ent.id if metric_ent else None,
                value_text=result_item.get("raw_value"),
                qualifiers=qualifiers,
                confidence=result_item.get("confidence", extraction.confidence or "0.6"),
            )
            self._attach_evidences(
                result_st.id,
                paper_id,
                result_item.get("metric_evidences", []) + result_item.get("dataset_evidences", []),
                fallback_text=result_item.get("value_text", ""),
            )
            created_statements.append(result_st)

        # claim/limitation
        if extraction.problem_text:
            claim = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="claim",
                subject_entity_id=paper_entity.id,
                predicate="claims",
                object_entity_id=None,
                value_text=extraction.problem_text[:800],
                confidence=extraction.confidence or "0.6",
            )
            self._attach_evidences(claim.id, paper_id, grouped_ev.get("problem", []), fallback_text=extraction.problem_text)
            created_statements.append(claim)

        limitation_text = ""
        raw_llm = (extraction.raw_llm_output or "").lower()
        if "limitation" in raw_llm or "future work" in raw_llm or "局限" in raw_llm:
            limitation_text = extraction.raw_llm_output[:800]
        if limitation_text:
            lim = self._create_statement(
                paper_id=paper_id,
                extraction_id=extraction.id,
                statement_type="limitation",
                subject_entity_id=paper_entity.id,
                predicate="has_limitation",
                object_entity_id=None,
                value_text=limitation_text,
                confidence=extraction.confidence or "0.5",
            )
            self._attach_evidences(lim.id, paper_id, grouped_ev.get("problem", []) + grouped_ev.get("metrics", []), fallback_text=limitation_text)
            created_statements.append(lim)

        # 校验与状态分层
        trusted = 0
        rejected = 0
        conflicts = 0
        for st in created_statements:
            result = self.validator.validate_statement(st)
            if result.get("status") == "trusted":
                trusted += 1
            elif result.get("status") == "rejected":
                rejected += 1
            if result.get("conflict"):
                conflicts += 1

        self.db.commit()
        return BuildResult(
            paper_id=paper_id,
            extraction_id=extraction.id,
            candidates=len(created_statements),
            trusted=trusted,
            rejected=rejected,
            conflicts=conflicts,
        )

    def rebuild_graph_for_all_papers(self, project_id: Optional[int] = None) -> Dict:
        q = self.db.query(models.Paper)
        if project_id is not None:
            q = q.filter(models.Paper.project_id == project_id)

        papers = q.all()
        total = {
            "papers_processed": 0,
            "total_candidates": 0,
            "total_trusted": 0,
            "total_rejected": 0,
            "total_conflicts": 0,
        }
        for p in papers:
            res = self.build_graph_for_paper(p.id)
            total["papers_processed"] += 1
            total["total_candidates"] += res.candidates
            total["total_trusted"] += res.trusted
            total["total_rejected"] += res.rejected
            total["total_conflicts"] += res.conflicts
        return total
