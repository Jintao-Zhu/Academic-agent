"""长期记忆召回：综合相关性、时效性、重要性和置信度打分。"""
from datetime import datetime, timezone
import re
from typing import List, Tuple

from backend import models


class MemoryRetriever:
    def score(self, query: str, item: models.MemoryItem) -> float:
        relevance = self._keyword_overlap(query, f"{item.title} {item.summary_text}")
        recency = self._recency_score(item.updated_at)
        importance = self._to_float(item.importance_score, 0.0)
        confidence = self._to_float(item.confidence, 0.0)
        pinned_bonus = 0.15 if int(item.is_pinned or 0) == 1 else 0.0

        # 评分规则：score = relevance + recency_decay + importance + confidence
        return relevance + recency + importance + confidence + pinned_bonus

    def rank(self, query: str, items: List[models.MemoryItem]) -> List[Tuple[models.MemoryItem, float]]:
        scored = [(item, self.score(query, item)) for item in items]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    def _keyword_overlap(self, q1: str, q2: str) -> float:
        t1 = self._tokens(q1)
        t2 = self._tokens(q2)
        if not t1 or not t2:
            return 0.0
        inter = len(t1.intersection(t2))
        denom = max(len(t1), 1)
        return inter / denom

    def _tokens(self, text: str):
        return {t for t in re.split(r"[^a-zA-Z0-9\-\u4e00-\u9fff]+", (text or "").lower()) if len(t) >= 2}

    def _to_float(self, value, default: float) -> float:
        try:
            if value is None:
                return default
            return float(value)
        except Exception:
            return default

    def _recency_score(self, ts) -> float:
        if not ts:
            return 0.0
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        delta_hours = max((now - ts).total_seconds() / 3600.0, 0.0)
        # 简化衰减：48 小时内高权重，随后平滑下降
        return 1.0 / (1.0 + delta_hours / 48.0)
