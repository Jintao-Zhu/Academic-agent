"""对话记忆服务：管理原始轮次与短期工作记忆窗口。"""
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend import models


class ConversationMemoryService:
    def __init__(self, db: Session):
        self.db = db

    def append_turn(
        self,
        session_id: str,
        role: str,
        content: str,
        importance_score: Optional[float] = None,
    ) -> models.ConversationTurn:
        current_max_turn = (
            self.db.query(func.max(models.ConversationTurn.turn_index))
            .filter(models.ConversationTurn.session_id == session_id)
            .scalar()
        )
        next_turn = int(current_max_turn or 0) + 1

        row = models.ConversationTurn(
            session_id=session_id,
            role=role,
            content=(content or "").strip(),
            turn_index=next_turn,
            importance_score=(f"{importance_score:.2f}" if importance_score is not None else None),
            is_archived=0,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def get_recent_turns(self, session_id: str, limit: int = 5) -> List[models.ConversationTurn]:
        rows = (
            self.db.query(models.ConversationTurn)
            .filter(
                models.ConversationTurn.session_id == session_id,
                models.ConversationTurn.is_archived == 0,
            )
            .order_by(models.ConversationTurn.turn_index.desc())
            .limit(limit)
            .all()
        )
        return list(reversed(rows))

    def archive_old_turns(self, session_id: str, up_to_turn: Optional[int] = None) -> int:
        q = (
            self.db.query(models.ConversationTurn)
            .filter(
                models.ConversationTurn.session_id == session_id,
                models.ConversationTurn.is_archived == 0,
            )
        )
        if up_to_turn is not None:
            q = q.filter(models.ConversationTurn.turn_index <= up_to_turn)

        rows = q.all()
        for row in rows:
            row.is_archived = 1
            self.db.add(row)

        self.db.commit()
        return len(rows)
