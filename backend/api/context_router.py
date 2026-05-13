import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.database import get_db
from backend.services.context_manager import ContextManager
from backend.services.conversation_memory_service import ConversationMemoryService
from backend.services.conversation_summarizer import ConversationSummarizer
from backend.services.memory_store import MemoryStore
from backend.services.session_state_service import SessionStateService


router = APIRouter(
    prefix="/api/context",
    tags=["Context (上下文管理)"]
)


@router.get("/sessions/{session_id}/state", response_model=schemas.SessionStateResponse)
def get_session_state(
    session_id: str,
    project_id: int = Query(..., description="项目 ID"),
    db: Session = Depends(get_db),
):
    service = SessionStateService(db)
    state = service.get_or_create_session_state(session_id=session_id, project_id=project_id)
    return schemas.SessionStateResponse(
        id=state.id,
        session_id=state.session_id,
        project_id=state.project_id,
        current_task_type=state.current_task_type.value if state.current_task_type else "qa",
        active_paper_ids=json.loads(state.active_paper_ids or "[]"),
        active_entities=json.loads(state.active_entities or "{}"),
        output_mode=state.output_mode,
        language=state.language,
        constraints=json.loads(state.constraints_json or "{}"),
        latest_user_goal=state.latest_user_goal,
        updated_at=state.updated_at,
    )


@router.get("/sessions/{session_id}/recent", response_model=list[schemas.ConversationTurnResponse])
def get_recent_turns(
    session_id: str,
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    service = ConversationMemoryService(db)
    return service.get_recent_turns(session_id=session_id, limit=limit)


@router.get("/sessions/{session_id}/summaries", response_model=list[schemas.ConversationSummaryResponse])
def get_summaries(
    session_id: str,
    db: Session = Depends(get_db),
):
    rows = (
        db.query(models.ConversationSummary)
        .filter(models.ConversationSummary.session_id == session_id)
        .order_by(models.ConversationSummary.id.desc())
        .all()
    )
    return [
        schemas.ConversationSummaryResponse(
            id=r.id,
            session_id=r.session_id,
            project_id=r.project_id,
            summary_type=r.summary_type.value if r.summary_type else "window_summary",
            source_turn_start=r.source_turn_start,
            source_turn_end=r.source_turn_end,
            summary_text=r.summary_text,
            structured_delta_json=r.structured_delta_json,
            importance_score=r.importance_score,
            is_archived=r.is_archived,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/projects/{project_id}/memories", response_model=list[schemas.MemoryItemResponse])
def get_project_memories(
    project_id: int,
    session_id: str | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(models.MemoryItem).filter(models.MemoryItem.project_id == project_id)
    if session_id:
        q = q.filter(models.MemoryItem.session_id == session_id)
    rows = q.order_by(models.MemoryItem.updated_at.desc()).all()

    return [
        schemas.MemoryItemResponse(
            id=r.id,
            project_id=r.project_id,
            session_id=r.session_id,
            memory_type=r.memory_type.value if r.memory_type else "note",
            title=r.title,
            summary_text=r.summary_text,
            structured_data_json=r.structured_data_json,
            source_summary_id=r.source_summary_id,
            source_turn_ids=r.source_turn_ids,
            importance_score=r.importance_score,
            confidence=r.confidence,
            is_pinned=r.is_pinned,
            is_deleted=r.is_deleted,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.post("/sessions/{session_id}/compact")
def compact_session_memory(
    session_id: str,
    payload: schemas.CompactRequest,
    db: Session = Depends(get_db),
):
    state = (
        db.query(models.SessionState)
        .filter(
            models.SessionState.session_id == session_id,
            models.SessionState.project_id == payload.project_id,
        )
        .first()
    )
    if not state:
        raise HTTPException(status_code=404, detail="Session state not found")

    summarizer = ConversationSummarizer(db)
    memory_store = MemoryStore(db)

    summary = summarizer.summarize_turn_window(session_id=session_id, project_id=payload.project_id)
    checkpoint = summarizer.merge_summaries_into_checkpoint(project_id=payload.project_id, session_id=session_id)
    memory_ckpt = memory_store.compact_memories(project_id=payload.project_id)
    pruned = memory_store.prune_low_value_memories(project_id=payload.project_id)

    return {
        "summary_created": summary.id if summary else None,
        "checkpoint_created": checkpoint.id if checkpoint else None,
        "memory_checkpoint_created": memory_ckpt.id if memory_ckpt else None,
        "pruned_count": pruned,
    }


@router.post("/build")
def build_context(payload: schemas.ContextBuildRequest, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    manager = ContextManager(db)
    pack = manager.build_llm_context(
        session_id=payload.session_id,
        project_id=payload.project_id,
        user_query=payload.query,
        top_k_memories=payload.top_k_memories,
        top_k_evidence=payload.top_k_evidence,
    )
    return pack
