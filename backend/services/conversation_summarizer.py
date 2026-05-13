"""对话摘要与压缩：实现原始消息 -> 局部摘要 -> 阶段总结。"""
import json
import re
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend import models
from backend.services.conversation_memory_service import ConversationMemoryService
from backend.services.memory_store import MemoryStore


NOISE_PATTERNS = [
    r"^hi$", r"^hello$", r"^thanks$", r"^谢谢$", r"^好的$", r"^收到$",
]


class ConversationSummarizer:
    def __init__(self, db: Session):
        self.db = db
        self.turn_service = ConversationMemoryService(db)
        self.memory_store = MemoryStore(db)

    def should_summarize(self, session_id: str, max_raw_turns: int = 8) -> bool:
        active_count = (
            self.db.query(models.ConversationTurn)
            .filter(
                models.ConversationTurn.session_id == session_id,
                models.ConversationTurn.is_archived == 0,
            )
            .count()
        )
        return active_count > max_raw_turns

    def summarize_turn_window(
        self,
        session_id: str,
        project_id: int,
        turn_start: Optional[int] = None,
        turn_end: Optional[int] = None,
    ) -> Optional[models.ConversationSummary]:
        q = (
            self.db.query(models.ConversationTurn)
            .filter(
                models.ConversationTurn.session_id == session_id,
                models.ConversationTurn.is_archived == 0,
            )
            .order_by(models.ConversationTurn.turn_index.asc())
        )
        if turn_start is not None:
            q = q.filter(models.ConversationTurn.turn_index >= turn_start)
        if turn_end is not None:
            q = q.filter(models.ConversationTurn.turn_index <= turn_end)

        turns = q.all()
        if len(turns) < 3:
            return None

        # 仅压缩旧窗口，保留最近 4 轮原文
        compress_turns = turns[:-4]
        if len(compress_turns) < 2:
            return None

        summary_text, delta = _build_summary(compress_turns)
        if not summary_text.strip():
            return None

        row = models.ConversationSummary(
            session_id=session_id,
            project_id=project_id,
            summary_type=models.SummaryType.window_summary,
            source_turn_start=compress_turns[0].turn_index,
            source_turn_end=compress_turns[-1].turn_index,
            summary_text=summary_text,
            structured_delta_json=json.dumps(delta, ensure_ascii=False),
            importance_score=f"{_calc_importance(delta):.2f}",
            is_archived=0,
        )
        self.db.add(row)

        for turn in compress_turns:
            turn.is_archived = 1
            self.db.add(turn)

        self.db.commit()
        self.db.refresh(row)

        self._promote_summary_to_memory(project_id=project_id, session_id=session_id, summary=row, delta=delta)
        return row

    def merge_summaries_into_checkpoint(self, project_id: int, session_id: Optional[str] = None) -> Optional[models.ConversationSummary]:
        q = (
            self.db.query(models.ConversationSummary)
            .filter(
                models.ConversationSummary.project_id == project_id,
                models.ConversationSummary.is_archived == 0,
                models.ConversationSummary.summary_type == models.SummaryType.window_summary,
            )
            .order_by(models.ConversationSummary.id.asc())
        )
        if session_id:
            q = q.filter(models.ConversationSummary.session_id == session_id)
        rows = q.all()
        if len(rows) < 4:
            return None

        selected = rows[:4]
        merged_text = "\n".join([f"- {r.summary_text}" for r in selected])

        row = models.ConversationSummary(
            session_id=session_id or selected[-1].session_id,
            project_id=project_id,
            summary_type=models.SummaryType.checkpoint,
            source_turn_start=selected[0].source_turn_start,
            source_turn_end=selected[-1].source_turn_end,
            summary_text=f"阶段检查点：\n{merged_text[:2400]}",
            structured_delta_json=json.dumps({"merged_summary_ids": [r.id for r in selected]}, ensure_ascii=False),
            importance_score="0.80",
            is_archived=0,
        )
        self.db.add(row)
        for old in selected:
            old.is_archived = 1
            self.db.add(old)

        self.db.commit()
        self.db.refresh(row)

        self.memory_store.write_memory_item(
            project_id=project_id,
            session_id=session_id,
            memory_type=models.MemoryType.task_checkpoint.value,
            title="conversation_checkpoint",
            summary_text=row.summary_text,
            structured_data={"summary_id": row.id},
            source_summary_id=row.id,
            importance_score=0.85,
            confidence=0.75,
            is_pinned=False,
        )
        return row

    def _promote_summary_to_memory(
        self,
        project_id: int,
        session_id: str,
        summary: models.ConversationSummary,
        delta: Dict,
    ):
        user_constraints = delta.get("confirmed_constraints", [])
        preferences = delta.get("stable_preferences", [])
        key_conclusions = delta.get("key_conclusions", [])

        for text in user_constraints:
            self.memory_store.write_memory_item(
                project_id=project_id,
                session_id=session_id,
                memory_type=models.MemoryType.filter_constraint.value,
                title="confirmed_constraint",
                summary_text=text,
                structured_data={"source": "summary", "summary_id": summary.id},
                source_summary_id=summary.id,
                importance_score=0.85,
                confidence=0.9,
                is_pinned=False,
            )

        for text in preferences:
            self.memory_store.write_memory_item(
                project_id=project_id,
                session_id=session_id,
                memory_type=models.MemoryType.preference.value,
                title="user_preference",
                summary_text=text,
                structured_data={"source": "summary", "summary_id": summary.id},
                source_summary_id=summary.id,
                importance_score=0.9,
                confidence=0.95,
                is_pinned=True,
            )

        for text in key_conclusions:
            self.memory_store.write_memory_item(
                project_id=project_id,
                session_id=session_id,
                memory_type=models.MemoryType.conclusion.value,
                title="phase_conclusion",
                summary_text=text,
                structured_data={"source": "summary", "summary_id": summary.id},
                source_summary_id=summary.id,
                importance_score=0.75,
                confidence=0.7,
                is_pinned=False,
            )



def _build_summary(turns: List[models.ConversationTurn]):
    lines = []
    user_goals = []
    constraints = []
    preferences = []
    conclusions = []

    for turn in turns:
        text = (turn.content or "").strip()
        if not text:
            continue
        if _is_noise(text):
            continue

        if turn.role == "user":
            lines.append(f"用户: {text[:180]}")
            if any(k in text.lower() for k in ["目标", "goal", "要做", "需要", "focus", "分析"]):
                user_goals.append(text[:200])
            if any(k in text.lower() for k in ["只要", "必须", "约束", "限制", "constraint", "format", "输出"]):
                constraints.append(text[:200])
            if any(k in text.lower() for k in ["中文", "表格", "简洁", "简要", "按", "组织"]):
                preferences.append(text[:200])
        else:
            lines.append(f"助手: {text[:180]}")
            if any(k in text.lower() for k in ["结论", "因此", "gap", "对比", "总结", "checkpoint"]):
                conclusions.append(text[:200])

    summary_text = "\n".join(lines[:12])
    delta = {
        "user_goals": _uniq(user_goals)[:5],
        "confirmed_constraints": _uniq(constraints)[:5],
        "stable_preferences": _uniq(preferences)[:5],
        "key_conclusions": _uniq(conclusions)[:5],
    }
    return summary_text, delta



def _calc_importance(delta: Dict) -> float:
    score = 0.3
    score += 0.2 if delta.get("confirmed_constraints") else 0.0
    score += 0.2 if delta.get("stable_preferences") else 0.0
    score += 0.2 if delta.get("key_conclusions") else 0.0
    score += 0.1 if delta.get("user_goals") else 0.0
    return min(score, 1.0)



def _is_noise(text: str) -> bool:
    t = text.strip().lower()
    if len(t) <= 2:
        return True
    for p in NOISE_PATTERNS:
        if re.match(p, t):
            return True
    return False



def _uniq(items: List[str]) -> List[str]:
    out = []
    seen = set()
    for x in items:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out
