"""上下文管理器：动态拼装 LLM 输入上下文。"""
import json
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend import models
from backend.services.conversation_memory_service import ConversationMemoryService
from backend.services.memory_store import MemoryStore
from backend.services.session_state_service import SessionStateService
from backend.services.kg_service import KGService
from backend.services.evidence_packer import EvidencePacker
from backend.services import rag_service


SYSTEM_CONTEXT = (
    "你是学术论文分析助手。请严格使用结构化证据回答，优先复用图谱与抽取结果，"
    "避免重复历史对话中的事实叙述。若证据不足请明确说明。"
)


class ContextManager:
    def __init__(self, db: Session):
        self.db = db
        self.state_service = SessionStateService(db)
        self.turn_service = ConversationMemoryService(db)
        self.memory_store = MemoryStore(db)
        self.kg_service = KGService(db)

    def build_llm_context(
        self,
        session_id: str,
        project_id: int,
        user_query: str,
        top_k_memories: int = 5,
        top_k_evidence: int = 5,
        max_chars: int = 6000,
    ) -> Dict:
        state = self.state_service.get_or_create_session_state(session_id=session_id, project_id=project_id)
        recent_turns = self.turn_service.get_recent_turns(session_id=session_id, limit=5)

        summaries = (
            self.db.query(models.ConversationSummary)
            .filter(
                models.ConversationSummary.session_id == session_id,
                models.ConversationSummary.project_id == project_id,
                models.ConversationSummary.is_archived == 0,
            )
            .order_by(models.ConversationSummary.id.desc())
            .limit(3)
            .all()
        )

        retrieved_memories = self.memory_store.retrieve_relevant_memories(
            project_id=project_id,
            query=user_query,
            top_k=top_k_memories,
        )

        evidence_pack = self._build_evidence_pack(project_id=project_id, query=user_query, top_k=top_k_evidence)
        dedup_memories = self._dedupe_memories_with_evidence(retrieved_memories, evidence_pack)

        history_summary = "\n".join([s.summary_text for s in reversed(summaries)])
        task_state = self._state_to_dict(state)

        final_prompt_context = self._assemble_final_context(
            user_query=user_query,
            task_state=task_state,
            recent_turns=recent_turns,
            history_summary=history_summary,
            memories=dedup_memories,
            evidence_pack=evidence_pack,
            max_chars=max_chars,
        )

        return {
            "system_context": SYSTEM_CONTEXT,
            "task_state": task_state,
            "recent_turns": [
                {
                    "role": t.role,
                    "content": t.content,
                    "turn_index": t.turn_index,
                }
                for t in recent_turns
            ],
            "history_summary": history_summary,
            "retrieved_memories": dedup_memories,
            "evidence_pack": evidence_pack,
            "final_prompt_context": final_prompt_context,
        }

    def _build_evidence_pack(self, project_id: int, query: str, top_k: int) -> Dict:
        linked_entities = rag_service._link_entities_from_question(self.db, query)
        statements = self.kg_service.query_trusted_statements(
            project_id=project_id,
            question=query,
            top_k=max(8, top_k * 2),
        )
        paper_ids = [
            pid for (pid,) in
            self.db.query(models.Paper.id).filter(models.Paper.project_id == project_id).all()
        ]
        if paper_ids:
            passages, _stats = rag_service._vector_retrieve(self.db, paper_ids, query, top_k=top_k)
        else:
            passages = []

        return EvidencePacker.build_evidence_pack(
            query=query,
            linked_entities=linked_entities,
            statements=statements,
            passages=passages,
        )

    def _dedupe_memories_with_evidence(self, memories: List[Dict], evidence_pack: Dict) -> List[Dict]:
        statement_text = " ".join([
            f"{s.get('subject', '')} {s.get('predicate', '')} {s.get('object', '')} {s.get('value_text', '')}"
            for s in (evidence_pack or {}).get("statements", [])
        ]).lower()

        deduped = []
        for m in memories:
            text = f"{m.get('title', '')} {m.get('summary_text', '')}".lower()
            if text and statement_text and _contains_overlap(text, statement_text):
                # 已由结构化证据覆盖，仅保留非事实类关键记忆
                if m.get("memory_type") in ("preference", "filter_constraint", "task_checkpoint"):
                    deduped.append(m)
                continue
            deduped.append(m)
        return deduped

    def _assemble_final_context(
        self,
        user_query: str,
        task_state: Dict,
        recent_turns: List[models.ConversationTurn],
        history_summary: str,
        memories: List[Dict],
        evidence_pack: Dict,
        max_chars: int,
    ) -> str:
        recent_text = "\n".join([f"[{t.role}] {t.content}" for t in recent_turns])
        memory_text = "\n".join([
            f"- ({m.get('memory_type')}) {m.get('title')}: {m.get('summary_text')}"
            for m in memories
        ])

        blocks = {
            "query": f"用户当前问题:\n{user_query}",
            "state": f"当前任务状态:\n{json.dumps(task_state, ensure_ascii=False)}",
            "recent": f"近期对话(原文):\n{recent_text}",
            "summary": f"中期历史摘要:\n{history_summary}",
            "memories": f"长期记忆召回:\n{memory_text}",
            "evidence": f"结构化证据包:\n{(evidence_pack or {}).get('prompt_context', '')}",
            "system": f"系统指令:\n{SYSTEM_CONTEXT}",
        }

        order = ["query", "state", "recent", "summary", "memories", "evidence", "system"]
        context = "\n\n".join([blocks[k] for k in order if blocks[k].strip()])

        # 超预算时优先裁剪旧原文，再裁剪摘要，最后裁剪记忆；状态与证据尽量保留
        if len(context) > max_chars:
            blocks["recent"] = _truncate_block(blocks["recent"], max(300, int(len(blocks["recent"]) * 0.4)))
            context = "\n\n".join([blocks[k] for k in order if blocks[k].strip()])
        if len(context) > max_chars:
            blocks["summary"] = _truncate_block(blocks["summary"], max(300, int(len(blocks["summary"]) * 0.5)))
            context = "\n\n".join([blocks[k] for k in order if blocks[k].strip()])
        if len(context) > max_chars:
            blocks["memories"] = _truncate_block(blocks["memories"], max(260, int(len(blocks["memories"]) * 0.6)))
            context = "\n\n".join([blocks[k] for k in order if blocks[k].strip()])
        if len(context) > max_chars:
            # 最后兜底：保留 query/state/evidence/system，再尽量拼接可选块
            essential_order = ["query", "state", "evidence", "system"]
            optional_order = ["summary", "memories", "recent"]
            essential = "\n\n".join([blocks[k] for k in essential_order if blocks[k].strip()])
            if len(essential) >= max_chars:
                context = essential[:max_chars]
            else:
                parts = [essential]
                used = len(essential)
                for k in optional_order:
                    blk = blocks[k]
                    if not blk.strip():
                        continue
                    room = max_chars - used - 2
                    if room <= 0:
                        break
                    if len(blk) > room:
                        blk = _truncate_block(blk, room)
                    parts.append(blk)
                    used += len(blk) + 2
                context = "\n\n".join(parts)[:max_chars]

        return context

    def _state_to_dict(self, state: models.SessionState) -> Dict:
        return {
            "session_id": state.session_id,
            "project_id": state.project_id,
            "current_task_type": state.current_task_type.value if state.current_task_type else None,
            "active_paper_ids": _safe_load_json(state.active_paper_ids, []),
            "active_entities": _safe_load_json(state.active_entities, {}),
            "output_mode": state.output_mode,
            "language": state.language,
            "constraints": _safe_load_json(state.constraints_json, {}),
            "latest_user_goal": state.latest_user_goal,
            "updated_at": state.updated_at.isoformat() if state.updated_at else None,
        }



def _safe_load_json(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default



def _contains_overlap(text_a: str, text_b: str) -> bool:
    tokens_a = {t for t in text_a.split() if len(t) > 2}
    if not tokens_a:
        return False
    hit = 0
    for t in tokens_a:
        if t in text_b:
            hit += 1
    return hit >= max(2, int(len(tokens_a) * 0.2))



def _truncate_block(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len] + "\n...(trimmed)"
