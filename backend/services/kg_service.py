import json
import re
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend import models
from backend.services.entity_normalizer import EntityNormalizer


class KGService:
    """知识图谱查询服务。"""

    def __init__(self, db: Session):
        self.db = db
        self.normalizer = EntityNormalizer(db)

    def find_paper_facts(self, paper_id: int) -> Dict:
        subject_entities = (
            self.db.query(models.KGEntity)
            .join(models.KGStatement, models.KGStatement.subject_entity_id == models.KGEntity.id)
            .filter(models.KGStatement.paper_id == paper_id)
            .all()
        )
        object_entities = (
            self.db.query(models.KGEntity)
            .join(models.KGStatement, models.KGStatement.object_entity_id == models.KGEntity.id)
            .filter(models.KGStatement.paper_id == paper_id)
            .all()
        )
        entity_map = {ent.id: ent for ent in subject_entities + object_entities}
        entities = list(entity_map.values())
        statements = (
            self.db.query(models.KGStatement)
            .filter(models.KGStatement.paper_id == paper_id)
            .order_by(models.KGStatement.id.desc())
            .all()
        )
        st_ids = [s.id for s in statements]
        evidences = []
        if st_ids:
            evidences = (
                self.db.query(models.KGEvidenceLink)
                .filter(models.KGEvidenceLink.statement_id.in_(st_ids))
                .order_by(models.KGEvidenceLink.id)
                .all()
            )
        return {"paper_id": paper_id, "entities": entities, "statements": statements, "evidences": evidences}

    def get_project_graph(
        self,
        project_id: int,
        status: Optional[str] = "trusted",
        entity_types: Optional[List[str]] = None,
        limit: int = 250,
    ) -> Dict:
        """Return an entity-relation graph across all papers in a project."""
        paper_rows = (
            self.db.query(models.Paper)
            .filter(models.Paper.project_id == project_id)
            .all()
        )
        paper_map = {p.id: p for p in paper_rows}
        paper_ids = list(paper_map.keys())
        if not paper_ids:
            return {
                "project_id": project_id,
                "nodes": [],
                "edges": [],
                "results": [],
                "stats": {
                    "papers": 0,
                    "nodes": 0,
                    "edges": 0,
                    "results": 0,
                    "by_entity_type": {},
                    "by_status": {},
                    "by_statement_type": {},
                },
            }

        q = self.db.query(models.KGStatement).filter(models.KGStatement.paper_id.in_(paper_ids))
        if status and status != "all":
            q = q.filter(models.KGStatement.status == status)
        statements = q.order_by(models.KGStatement.id.desc()).limit(limit).all()

        entity_ids = set()
        for st in statements:
            if st.subject_entity_id:
                entity_ids.add(st.subject_entity_id)
            if st.object_entity_id:
                entity_ids.add(st.object_entity_id)
            if st.qualifiers_json:
                try:
                    qualifiers = json.loads(st.qualifiers_json or "{}")
                except Exception:
                    qualifiers = {}
                for key in ("method_entity_id", "dataset_entity_id", "metric_entity_id"):
                    if qualifiers.get(key):
                        entity_ids.add(qualifiers[key])

        entities = []
        if entity_ids:
            entities = self.db.query(models.KGEntity).filter(models.KGEntity.id.in_(entity_ids)).all()
        entity_map = {ent.id: ent for ent in entities}

        allowed_types = set(entity_types or [])
        if allowed_types:
            visible_entity_ids = {
                ent.id for ent in entities
                if ent.entity_type in allowed_types or ent.entity_type in {"Paper", "Evaluation"}
            }
        else:
            visible_entity_ids = set(entity_map.keys())

        evidence_counts = {}
        if statements:
            st_ids = [st.id for st in statements]
            evidence_rows = (
                self.db.query(models.KGEvidenceLink.statement_id)
                .filter(models.KGEvidenceLink.statement_id.in_(st_ids))
                .all()
            )
            for (statement_id,) in evidence_rows:
                evidence_counts[statement_id] = evidence_counts.get(statement_id, 0) + 1

        edges = []
        status_counts: Dict[str, int] = {}
        statement_type_counts: Dict[str, int] = {}
        node_statement_counts: Dict[int, int] = {}
        node_papers: Dict[int, set] = {}
        results = []

        for st in statements:
            status_counts[st.status] = status_counts.get(st.status, 0) + 1
            statement_type_counts[st.statement_type] = statement_type_counts.get(st.statement_type, 0) + 1

            src_id = st.subject_entity_id
            dst_id = st.object_entity_id
            if src_id:
                node_statement_counts[src_id] = node_statement_counts.get(src_id, 0) + 1
                node_papers.setdefault(src_id, set()).add(st.paper_id)
            if dst_id:
                node_statement_counts[dst_id] = node_statement_counts.get(dst_id, 0) + 1
                node_papers.setdefault(dst_id, set()).add(st.paper_id)

            if st.statement_type == "result":
                try:
                    qualifiers = json.loads(st.qualifiers_json or "{}")
                except Exception:
                    qualifiers = {}
                method_ent = entity_map.get(qualifiers.get("method_entity_id"))
                dataset_ent = entity_map.get(qualifiers.get("dataset_entity_id"))
                metric_ent = entity_map.get(qualifiers.get("metric_entity_id")) or entity_map.get(st.object_entity_id)
                paper = paper_map.get(st.paper_id)
                results.append({
                    "statement_id": st.id,
                    "paper_id": st.paper_id,
                    "paper_title": paper.title if paper else "",
                    "method": method_ent.canonical_name if method_ent else "",
                    "dataset": dataset_ent.canonical_name if dataset_ent else "",
                    "metric": metric_ent.canonical_name if metric_ent else "",
                    "value_num": st.value_num,
                    "value_text": st.value_text,
                    "unit": st.unit,
                    "confidence": st.confidence,
                    "status": st.status,
                })

            if not src_id or not dst_id:
                continue
            if src_id not in visible_entity_ids or dst_id not in visible_entity_ids:
                continue
            edges.append({
                "id": st.id,
                "source_id": src_id,
                "target_id": dst_id,
                "predicate": st.predicate,
                "statement_type": st.statement_type,
                "status": st.status,
                "paper_id": st.paper_id,
                "value_text": st.value_text,
                "value_num": st.value_num,
                "confidence": st.confidence,
                "evidence_count": evidence_counts.get(st.id, 0),
            })

        used_entity_ids = set()
        for edge in edges:
            used_entity_ids.add(edge["source_id"])
            used_entity_ids.add(edge["target_id"])
        # Include entities referenced by result rows even when the result statement itself has no object edge.
        for st in statements:
            if st.statement_type != "result" or not st.qualifiers_json:
                continue
            try:
                qualifiers = json.loads(st.qualifiers_json or "{}")
            except Exception:
                qualifiers = {}
            for key in ("method_entity_id", "dataset_entity_id", "metric_entity_id"):
                ent_id = qualifiers.get(key)
                if ent_id in visible_entity_ids:
                    used_entity_ids.add(ent_id)

        nodes = []
        type_counts: Dict[str, int] = {}
        for ent_id in used_entity_ids:
            ent = entity_map.get(ent_id)
            if not ent:
                continue
            type_counts[ent.entity_type] = type_counts.get(ent.entity_type, 0) + 1
            nodes.append({
                "id": ent.id,
                "entity_type": ent.entity_type,
                "label": ent.display_name or ent.canonical_name,
                "canonical_name": ent.canonical_name,
                "paper_count": len(node_papers.get(ent.id, set())),
                "statement_count": node_statement_counts.get(ent.id, 0),
            })

        nodes.sort(key=lambda n: (n["entity_type"], n["label"].lower()))
        results.sort(key=lambda r: (r["paper_title"], r["method"], r["dataset"], r["metric"]))
        return {
            "project_id": project_id,
            "nodes": nodes,
            "edges": edges,
            "results": results[:80],
            "stats": {
                "papers": len(paper_ids),
                "statements_considered": len(statements),
                "nodes": len(nodes),
                "edges": len(edges),
                "results": len(results),
                "by_entity_type": type_counts,
                "by_status": status_counts,
                "by_statement_type": statement_type_counts,
                "status_filter": status or "all",
                "limit": limit,
            },
        }

    def find_method_results(self, method_name: str, dataset_name: Optional[str] = None, metric_name: Optional[str] = None) -> List[Dict]:
        method = self.normalizer.normalize_entity("Method", method_name)
        dataset = self.normalizer.normalize_entity("Dataset", dataset_name) if dataset_name else None
        metric = self.normalizer.normalize_entity("Metric", metric_name) if metric_name else None

        method_entity = (
            self.db.query(models.KGEntity)
            .filter(
                models.KGEntity.entity_type == "Method",
                models.KGEntity.canonical_name == method["canonical_name"],
            )
            .first()
        )
        if not method_entity:
            return []

        q = (
            self.db.query(models.KGStatement)
            .filter(
                models.KGStatement.statement_type == "result",
            )
            .order_by(models.KGStatement.id.desc())
        )
        rows = q.all()

        output = []
        for st in rows:
            try:
                qualifiers = json.loads(st.qualifiers_json or "{}")
            except Exception:
                qualifiers = {}

            method_id = qualifiers.get("method_entity_id") or st.subject_entity_id
            ds_id = qualifiers.get("dataset_entity_id")
            mt_id = qualifiers.get("metric_entity_id")
            eval_entity = self.db.get(models.KGEntity, st.subject_entity_id) if st.subject_entity_id else None
            ds = self.db.get(models.KGEntity, ds_id) if ds_id else None
            mt = self.db.get(models.KGEntity, mt_id) if mt_id else None

            if method_id and method_id != method_entity.id:
                continue

            if dataset and ds and ds.canonical_name != dataset["canonical_name"]:
                continue
            if metric and mt and mt.canonical_name != metric["canonical_name"]:
                continue

            output.append({
                "paper_id": st.paper_id,
                "method": method_entity.canonical_name,
                "dataset": ds.canonical_name if ds else "",
                "metric": mt.canonical_name if mt else "",
                "value_num": st.value_num,
                "value_text": st.value_text,
                "unit": st.unit,
                "status": st.status,
                "confidence": st.confidence,
                "statement_id": st.id,
                "evaluation_entity_id": eval_entity.id if eval_entity else None,
            })
        return output

    def find_conflicts(
        self,
        project_id: Optional[int] = None,
        paper_id: Optional[int] = None,
        limit: int = 50,
    ) -> List[Dict]:
        q = self.db.query(models.KGStatement).filter(
            models.KGStatement.conflict_note.isnot(None),
        )
        if project_id is not None:
            paper_ids = [
                pid for (pid,) in self.db.query(models.Paper.id).filter(models.Paper.project_id == project_id).all()
            ]
            q = q.filter(models.KGStatement.paper_id.in_(paper_ids))
        if paper_id is not None:
            q = q.filter(models.KGStatement.paper_id == paper_id)

        rows = q.order_by(models.KGStatement.updated_at.desc(), models.KGStatement.id.desc()).limit(limit).all()
        output = []
        for st in rows:
            subject = self.db.get(models.KGEntity, st.subject_entity_id) if st.subject_entity_id else None
            obj = self.db.get(models.KGEntity, st.object_entity_id) if st.object_entity_id else None
            ev_count = self.db.query(models.KGEvidenceLink).filter(models.KGEvidenceLink.statement_id == st.id).count()
            output.append({
                "statement_id": st.id,
                "paper_id": st.paper_id,
                "statement_type": st.statement_type,
                "status": st.status,
                "conflict_key": st.conflict_key,
                "conflict_note": st.conflict_note,
                "subject": subject.canonical_name if subject else "",
                "predicate": st.predicate,
                "object": obj.canonical_name if obj else "",
                "value_num": st.value_num,
                "value_text": st.value_text,
                "confidence": st.confidence,
                "evidence_count": ev_count,
            })
        return output

    def query_trusted_statements(self, project_id: int, question: str, top_k: int = 12) -> List[Dict]:
        """基于关键词与实体匹配做轻量图谱召回。"""
        paper_ids = [
            pid for (pid,) in self.db.query(models.Paper.id).filter(models.Paper.project_id == project_id).all()
        ]
        if not paper_ids:
            return []

        tokens = [t for t in re.split(r"[^a-zA-Z0-9\-\u4e00-\u9fff]+", (question or "").lower()) if len(t) >= 2]
        statements = (
            self.db.query(models.KGStatement)
            .filter(
                models.KGStatement.paper_id.in_(paper_ids),
                models.KGStatement.status == "trusted",
            )
            .order_by(models.KGStatement.id.desc())
            .all()
        )

        scored = []
        for st in statements:
            subj = self.db.get(models.KGEntity, st.subject_entity_id) if st.subject_entity_id else None
            obj = self.db.get(models.KGEntity, st.object_entity_id) if st.object_entity_id else None
            haystack = " ".join([
                (subj.canonical_name if subj else "").lower(),
                st.predicate.lower() if st.predicate else "",
                (obj.canonical_name if obj else "").lower(),
                (st.value_text or "").lower(),
            ])
            score = 0
            for t in tokens:
                if t in haystack:
                    score += 1
            if score == 0 and st.statement_type == "result":
                score = 0.2
            if score <= 0:
                continue

            evidences = (
                self.db.query(models.KGEvidenceLink)
                .filter(models.KGEvidenceLink.statement_id == st.id)
                .all()
            )
            scored.append((score, st, subj, obj, evidences))

        scored.sort(key=lambda x: x[0], reverse=True)
        output = []
        for score, st, subj, obj, evidences in scored[:top_k]:
            output.append({
                "statement_id": st.id,
                "statement_type": st.statement_type,
                "status": st.status,
                "paper_id": st.paper_id,
                "subject": subj.canonical_name if subj else "",
                "predicate": st.predicate,
                "object": obj.canonical_name if obj else "",
                "value_num": st.value_num,
                "value_text": st.value_text,
                "unit": st.unit,
                "confidence": st.confidence,
                "qualifiers_json": st.qualifiers_json,
                "graph_score": score,
                "evidences": [
                    {
                        "id": ev.id,
                        "paper_id": ev.paper_id,
                        "node_id": ev.node_id,
                        "asset_id": ev.asset_id,
                        "page": ev.page,
                        "snippet": ev.snippet,
                        "support_type": ev.support_type,
                    }
                    for ev in evidences
                ],
            })
        return output
