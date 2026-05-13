"""长期记忆存储：写入、召回、压缩与淘汰。"""
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend import models
from backend.services.memory_retriever import MemoryRetriever


class MemoryStore:
    def __init__(self, db: Session):
        self.db = db
        self.retriever = MemoryRetriever()

    def write_memory_item(
        self,
        project_id: int,
        memory_type: str,
        title: str,
        summary_text: str,
        session_id: Optional[str] = None,
        structured_data: Optional[Dict] = None,
        source_summary_id: Optional[int] = None,
        source_turn_ids: Optional[List[int]] = None,
        importance_score: float = 0.5,
        confidence: float = 0.6,
        is_pinned: bool = False,
    ) -> models.MemoryItem:
        cleaned_title = (title or "").strip()[:200]
        cleaned_summary = (summary_text or "").strip()
        if not cleaned_summary:
            raise ValueError("summary_text is required")

        # 基础去重：同项目、同类型、同标题的旧条目覆盖更新
        existing = (
            self.db.query(models.MemoryItem)
            .filter(
                models.MemoryItem.project_id == project_id,
                models.MemoryItem.memory_type == models.MemoryType(memory_type),
                models.MemoryItem.title == cleaned_title,
                models.MemoryItem.is_deleted == 0,
            )
            .order_by(models.MemoryItem.updated_at.desc())
            .first()
        )

        if existing:
            existing.summary_text = cleaned_summary
            existing.structured_data_json = json.dumps(structured_data or {}, ensure_ascii=False)
            existing.source_summary_id = source_summary_id
            existing.source_turn_ids = json.dumps(source_turn_ids or [], ensure_ascii=False)
            existing.importance_score = f"{importance_score:.2f}"
            existing.confidence = f"{confidence:.2f}"
            existing.is_pinned = 1 if is_pinned else existing.is_pinned
            existing.updated_at = datetime.utcnow()
            self.db.add(existing)
            self.db.commit()
            self.db.refresh(existing)
            return existing

        row = models.MemoryItem(
            project_id=project_id,
            session_id=session_id,
            memory_type=models.MemoryType(memory_type),
            title=cleaned_title or "memory",
            summary_text=cleaned_summary,
            structured_data_json=json.dumps(structured_data or {}, ensure_ascii=False),
            source_summary_id=source_summary_id,
            source_turn_ids=json.dumps(source_turn_ids or [], ensure_ascii=False),
            importance_score=f"{importance_score:.2f}",
            confidence=f"{confidence:.2f}",
            is_pinned=1 if is_pinned else 0,
            is_deleted=0,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def retrieve_relevant_memories(self, project_id: int, query: str, top_k: int = 5) -> List[Dict]:
        rows = (
            self.db.query(models.MemoryItem)
            .filter(
                models.MemoryItem.project_id == project_id,
                models.MemoryItem.is_deleted == 0,
            )
            .all()
        )
        ranked = self.retriever.rank(query=query, items=rows)
        return [
            {
                "id": item.id,
                "memory_type": item.memory_type.value,
                "title": item.title,
                "summary_text": item.summary_text,
                "structured_data": _safe_load_json(item.structured_data_json, {}),
                "importance_score": item.importance_score,
                "confidence": item.confidence,
                "is_pinned": item.is_pinned,
                "score": round(score, 4),
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
            for item, score in ranked[:top_k]
            if score > 0
        ]

    def compact_memories(self, project_id: int) -> Optional[models.MemoryItem]:
        rows = (
            self.db.query(models.MemoryItem)
            .filter(
                models.MemoryItem.project_id == project_id,
                models.MemoryItem.is_deleted == 0,
            )
            .order_by(models.MemoryItem.updated_at.desc())
            .all()
        )
        if len(rows) < 8:
            return None

        candidates = [r for r in rows if r.memory_type in (models.MemoryType.note, models.MemoryType.conclusion)]
        if len(candidates) < 4:
            return None

        merged = candidates[:6]
        merged_text = "\n".join([f"- {r.title}: {r.summary_text}" for r in merged])
        checkpoint = self.write_memory_item(
            project_id=project_id,
            memory_type=models.MemoryType.task_checkpoint.value,
            title="project_checkpoint",
            summary_text=f"阶段检查点（自动合并）:\n{merged_text[:2000]}",
            structured_data={"merged_memory_ids": [r.id for r in merged]},
            importance_score=0.8,
            confidence=0.7,
            is_pinned=False,
        )

        # 被合并条目降权，避免重复占用上下文
        for row in merged:
            row.importance_score = "0.20"
            self.db.add(row)
        self.db.commit()
        return checkpoint

    def prune_low_value_memories(self, project_id: int) -> int:
        rows = (
            self.db.query(models.MemoryItem)
            .filter(
                models.MemoryItem.project_id == project_id,
                models.MemoryItem.is_deleted == 0,
            )
            .all()
        )
        now = datetime.utcnow()
        removed = 0

        for row in rows:
            if int(row.is_pinned or 0) == 1:
                continue
            if row.memory_type in (models.MemoryType.preference, models.MemoryType.task_checkpoint):
                continue

            importance = _to_float(row.importance_score, 0.0)
            confidence = _to_float(row.confidence, 0.0)
            stale = (row.updated_at or row.created_at or now) < (now - timedelta(days=30))

            if importance < 0.25 and confidence < 0.35 and stale:
                row.is_deleted = 1
                self.db.add(row)
                removed += 1

        self.db.commit()
        return removed



def _safe_load_json(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default



def _to_float(value, default: float):
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default
