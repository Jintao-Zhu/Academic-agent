import json
import re
from typing import Dict, List, Optional, Tuple

from backend import models


class StatementValidator:
    """statement 校验器：证据、结构、数值、冲突。"""

    def __init__(self, db):
        self.db = db

    @staticmethod
    def parse_numeric_value(value_text: Optional[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """返回 (value_num, unit, raw_text)。value_num 统一到字符串。"""
        if not value_text:
            return None, None, value_text

        text = value_text.strip()
        m_pct = re.search(r"(-?\d+(?:\.\d+)?)\s*%", text)
        if m_pct:
            num = float(m_pct.group(1))
            return f"{num/100:.6f}", "%", text

        m_num = re.search(r"(-?\d+(?:\.\d+)?)", text)
        if m_num:
            num = float(m_num.group(1))
            # 已是 [0,1] 的数值保留原值
            if 0.0 <= num <= 1.0:
                return f"{num:.6f}", None, text
            # >1 的常见 score 按百分制处理到 [0,1]
            if 1.0 < num <= 100.0:
                return f"{num/100:.6f}", "%" if "%" in text else None, text
            return f"{num:.6f}", None, text

        return None, None, text

    def _has_valid_evidence(self, statement: models.KGStatement) -> bool:
        links = (
            self.db.query(models.KGEvidenceLink)
            .filter(models.KGEvidenceLink.statement_id == statement.id)
            .all()
        )
        if not links:
            return False
        for link in links:
            if link.paper_id and (link.node_id or link.asset_id or link.page):
                return True
        return False

    @staticmethod
    def _extract_qualifiers(statement: models.KGStatement) -> Dict:
        if not statement.qualifiers_json:
            return {}
        try:
            return json.loads(statement.qualifiers_json)
        except Exception:
            return {}

    def _structural_check(self, statement: models.KGStatement) -> Tuple[bool, str]:
        if statement.statement_type == "relation":
            if not statement.subject_entity_id or not statement.predicate:
                return False, "relation 缺少 subject/predicate"
            return True, ""

        if statement.statement_type == "result":
            qualifiers = self._extract_qualifiers(statement)
            if not qualifiers.get("dataset_entity_id") or not qualifiers.get("metric_entity_id"):
                return False, "result 缺少 dataset 或 metric"
            if statement.value_num is None and not statement.value_text:
                return False, "result 缺少结果值"
            return True, ""

        if statement.statement_type in ("claim", "limitation"):
            if not (statement.value_text and statement.value_text.strip()):
                return False, f"{statement.statement_type} 缺少 value_text"
            return True, ""

        return False, "未知 statement_type"

    def _detect_conflict(self, statement: models.KGStatement) -> Tuple[bool, Optional[models.KGStatement], str]:
        if statement.statement_type != "result":
            return False, None, ""

        qualifiers = self._extract_qualifiers(statement)
        method_id = statement.subject_entity_id
        dataset_id = qualifiers.get("dataset_entity_id")
        metric_id = qualifiers.get("metric_entity_id")
        if not method_id or not dataset_id or not metric_id:
            return False, None, ""

        conflict_key = f"paper:{statement.paper_id}|method:{method_id}|dataset:{dataset_id}|metric:{metric_id}"
        statement.conflict_key = conflict_key
        self.db.add(statement)
        self.db.flush()

        siblings = (
            self.db.query(models.KGStatement)
            .filter(
                models.KGStatement.id != statement.id,
                models.KGStatement.paper_id == statement.paper_id,
                models.KGStatement.statement_type == "result",
                models.KGStatement.conflict_key == conflict_key,
            )
            .all()
        )
        if not siblings:
            return False, None, ""

        for sib in siblings:
            if sib.value_num and statement.value_num and sib.value_num != statement.value_num:
                return True, sib, f"结果冲突: {sib.value_num} vs {statement.value_num}"
            if sib.value_text and statement.value_text and sib.value_text != statement.value_text:
                return True, sib, f"结果冲突: {sib.value_text} vs {statement.value_text}"
        return False, None, ""

    @staticmethod
    def _confidence_to_float(conf: Optional[str]) -> float:
        try:
            return float(conf) if conf is not None else 0.0
        except Exception:
            return 0.0

    def _resolve_conflict(self, current: models.KGStatement, other: models.KGStatement, note: str) -> None:
        c1 = self._confidence_to_float(current.confidence)
        c2 = self._confidence_to_float(other.confidence)

        current_has_ev = bool(current.evidence_links)
        other_has_ev = bool(other.evidence_links)

        keep_current = (c1 > c2) or (c1 == c2 and current_has_ev and not other_has_ev)
        if keep_current:
            current.status = "trusted"
            current.conflict_note = note
            other.status = "candidate"
            other.conflict_note = note
        else:
            current.status = "candidate"
            current.conflict_note = note
            other.status = "trusted"
            other.conflict_note = note

    def validate_statement(self, statement: models.KGStatement) -> Dict:
        # 数值标准化
        if statement.statement_type == "result" and statement.value_text and not statement.value_num:
            value_num, unit, _ = self.parse_numeric_value(statement.value_text)
            statement.value_num = value_num
            if not statement.unit:
                statement.unit = unit
            self.db.add(statement)
            self.db.flush()

        ok_struct, reason = self._structural_check(statement)
        if not ok_struct:
            statement.status = "rejected"
            statement.conflict_note = reason
            self.db.add(statement)
            self.db.flush()
            return {"status": statement.status, "reason": reason, "conflict": False}

        if not self._has_valid_evidence(statement):
            statement.status = "rejected"
            statement.conflict_note = "缺少可追溯证据"
            self.db.add(statement)
            self.db.flush()
            return {"status": statement.status, "reason": "missing evidence", "conflict": False}

        has_conflict, sibling, note = self._detect_conflict(statement)
        if has_conflict and sibling is not None:
            self._resolve_conflict(statement, sibling, note)
            self.db.add(statement)
            self.db.add(sibling)
            self.db.flush()
            return {"status": statement.status, "reason": note, "conflict": True}

        statement.status = "trusted"
        statement.conflict_note = None
        self.db.add(statement)
        self.db.flush()
        return {"status": statement.status, "reason": "ok", "conflict": False}
