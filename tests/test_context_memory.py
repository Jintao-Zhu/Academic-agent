"""分层上下文与记忆管理测试。"""
from contextlib import contextmanager

from backend import models
from backend.main import app
from backend.database import get_db
from backend.services.conversation_memory_service import ConversationMemoryService
from backend.services.conversation_summarizer import ConversationSummarizer
from backend.services.context_manager import ContextManager
from backend.services.memory_store import MemoryStore
from backend.services.session_state_service import SessionStateService


@contextmanager
def _test_db_session():
    override = app.dependency_overrides.get(get_db)
    assert override is not None, "DB override not found"
    gen = override()
    db = next(gen)
    try:
        yield db
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


def test_recent_turns_kept_raw(project_id):
    with _test_db_session() as db:
        svc = ConversationMemoryService(db)
        session_id = "sess-recent-1"

        for i in range(7):
            svc.append_turn(session_id=session_id, role="user" if i % 2 == 0 else "assistant", content=f"msg-{i}")

        recent = svc.get_recent_turns(session_id=session_id, limit=5)
        assert len(recent) == 5
        assert recent[-1].content == "msg-6"
        assert recent[0].content == "msg-2"



def test_turns_summarized_and_archived(project_id):
    with _test_db_session() as db:
        session_id = "sess-summary-1"
        mem = ConversationMemoryService(db)
        summ = ConversationSummarizer(db)

        for i in range(10):
            role = "user" if i % 2 == 0 else "assistant"
            mem.append_turn(session_id=session_id, role=role, content=f"第{i}轮 内容：需要做对比分析")

        assert summ.should_summarize(session_id=session_id)
        summary = summ.summarize_turn_window(session_id=session_id, project_id=project_id)
        assert summary is not None
        assert summary.summary_type == models.SummaryType.window_summary

        archived_count = (
            db.query(models.ConversationTurn)
            .filter(
                models.ConversationTurn.session_id == session_id,
                models.ConversationTurn.is_archived == 1,
            )
            .count()
        )
        assert archived_count >= 2



def test_memory_written_after_comparison_query(client, paper_with_nodes, project_id):
    paper_id = paper_with_nodes["id"]
    client.post(f"/api/papers/{paper_id}/index")

    r = client.post(
        f"/api/projects/{project_id}/rag/query",
        json={
            "session_id": "sess-mem-write-1",
            "question": "请对比这篇论文和已有方法的差异",
            "current_task_type": "compare",
            "top_k": 3,
        },
    )
    assert r.status_code == 200

    with _test_db_session() as db:
        count = (
            db.query(models.MemoryItem)
            .filter(
                models.MemoryItem.project_id == project_id,
                models.MemoryItem.session_id == "sess-mem-write-1",
                models.MemoryItem.memory_type == models.MemoryType.conclusion,
                models.MemoryItem.is_deleted == 0,
            )
            .count()
        )
        assert count >= 1



def test_build_context_pack_contains_key_sections(client, project_id):
    session_id = "sess-context-build-1"
    with _test_db_session() as db:
        state_svc = SessionStateService(db)
        state_svc.update_session_state(
            session_id=session_id,
            project_id=project_id,
            current_task_type="qa",
            output_mode="table",
            language="zh",
            constraints={"need_evidence": True},
            latest_user_goal="比较方法差异",
        )
        ConversationMemoryService(db).append_turn(session_id=session_id, role="user", content="先看方法")

    r = client.post(
        "/api/context/build",
        json={
            "session_id": session_id,
            "project_id": project_id,
            "query": "方法对比",
            "top_k_memories": 3,
            "top_k_evidence": 3,
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert "task_state" in data
    assert "recent_turns" in data
    assert "history_summary" in data
    assert "retrieved_memories" in data
    assert "evidence_pack" in data



def test_context_length_trim_prefers_old_raw(client, project_id):
    with _test_db_session() as db:
        session_id = "sess-trim-1"
        mem = ConversationMemoryService(db)

        long_text = "这是非常长的原始消息。" * 200
        for _ in range(6):
            mem.append_turn(session_id=session_id, role="user", content=long_text)

        manager = ContextManager(db)
        pack = manager.build_llm_context(
            session_id=session_id,
            project_id=project_id,
            user_query="给出总结",
            max_chars=1200,
        )
        final_ctx = pack["final_prompt_context"]
        assert len(final_ctx) <= 1200
        assert "当前任务状态" in final_ctx
        assert "结构化证据包" in final_ctx



def test_retrieve_relevant_memories_priority(project_id):
    with _test_db_session() as db:
        store = MemoryStore(db)

        store.write_memory_item(
            project_id=project_id,
            session_id="sess-rank-1",
            memory_type="task_checkpoint",
            title="checkpoint_method_compare",
            summary_text="已完成 method 对比并确认评估指标",
            importance_score=0.9,
            confidence=0.9,
        )
        store.write_memory_item(
            project_id=project_id,
            session_id="sess-rank-1",
            memory_type="note",
            title="small_note",
            summary_text="今天的临时改写",
            importance_score=0.2,
            confidence=0.2,
        )

        rows = store.retrieve_relevant_memories(project_id=project_id, query="method 对比 checkpoint", top_k=2)
        assert len(rows) >= 1
        assert rows[0]["title"] == "checkpoint_method_compare"



def test_rag_query_regression_after_context_integration(client, paper_with_nodes, project_id):
    paper_id = paper_with_nodes["id"]
    client.post(f"/api/papers/{paper_id}/index")

    r = client.post(
        f"/api/projects/{project_id}/rag/query",
        json={"question": "论文讲了什么", "top_k": 2},
    )
    assert r.status_code == 200
    data = r.json()
    assert "answer" in data
    assert "sources" in data
    assert isinstance(data["sources"], list)
