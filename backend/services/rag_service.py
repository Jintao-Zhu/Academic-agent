"""RAG 服务：图谱优先 + 向量补充 + 受约束生成。"""
import logging
import os
import re
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from backend import models
from backend.services.embedding_service import (
    embed_texts, embed_single, cosine_similarity,
    serialize_vector, deserialize_vector, EMBEDDING_MODEL, EMBEDDING_PROVIDER,
)
from backend.services.llm_client import LLMClient
from backend.services.kg_service import KGService
from backend.services.evidence_packer import EvidencePacker
from backend.services.session_state_service import SessionStateService
from backend.services.conversation_memory_service import ConversationMemoryService
from backend.services.conversation_summarizer import ConversationSummarizer
from backend.services.memory_store import MemoryStore
from backend.services.context_manager import ContextManager

logger = logging.getLogger("structura.rag")

# 切 chunk 的最大字符数
CHUNK_MAX_CHARS = 512
# 检索时返回的最大数量
TOP_K = 5
# 最低相似度阈值（避免低质量命中导致幻觉）
_default_min_score = "-1.0" if EMBEDDING_PROVIDER == "hash" else "0.2"
MIN_RETRIEVAL_SCORE = float(os.getenv("RAG_MIN_RETRIEVAL_SCORE", _default_min_score))


def _chunk_text(text: str, max_chars: int = CHUNK_MAX_CHARS) -> List[str]:
    """将文本按字符数切分为 chunk"""
    if not text or not text.strip():
        return []
    text = text.strip()
    if len(text) <= max_chars:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        # 优先在换行符或句号处断开
        if end < len(text):
            for sep in ["\n", "。", ".", "；", ";", "，", ","]:
                last = text.rfind(sep, start, end)
                if last > start:
                    end = last + 1
                    break
        chunks.append(text[start:end].strip())
        start = end
    return [c for c in chunks if c]


def index_paper(db: Session, paper_id: int) -> int:
    """为论文构建向量索引，返回生成的 chunk 数量"""
    nodes = (
        db.query(models.DocumentNode)
        .filter(models.DocumentNode.paper_id == paper_id)
        .order_by(models.DocumentNode.order_index)
        .all()
    )
    if not nodes:
        return 0

    # 清除旧索引
    db.query(models.VectorDocument).filter(
        models.VectorDocument.paper_id == paper_id
    ).delete()
    db.flush()

    all_chunks = []  # (node, page, chunk_index, content, source_type, asset_id, caption)
    for node in nodes:
        if not node.content or not node.content.strip():
            continue
        chunks = _chunk_text(node.content)
        page = node.order_index + 1
        for ci, chunk in enumerate(chunks):
            all_chunks.append((node, page, ci, chunk, "text", None, None))

    # 索引 Asset（图表）
    assets = (
        db.query(models.Asset)
        .filter(models.Asset.paper_id == paper_id)
        .order_by(models.Asset.id)
        .all()
    )
    for asset in assets:
        parts = []
        if asset.caption:
            parts.append(asset.caption)
        if asset.asset_type == "table":
            if asset.structured_content_json:
                parts.append(asset.structured_content_json[:CHUNK_MAX_CHARS])
            elif asset.raw_text:
                parts.append(asset.raw_text[:CHUNK_MAX_CHARS])
            if asset.ocr_text:
                parts.append(f"OCR: {asset.ocr_text[:CHUNK_MAX_CHARS]}")
        else:
            if asset.visual_summary:
                parts.append(f"Vision summary: {asset.visual_summary}")
            if asset.ocr_text:
                parts.append(f"OCR: {asset.ocr_text[:CHUNK_MAX_CHARS]}")
            if asset.raw_text:
                parts.append(asset.raw_text[:CHUNK_MAX_CHARS])
        if not parts:
            continue
        content = "\n".join(parts)
        chunks = _chunk_text(content)
        for ci, chunk in enumerate(chunks):
            all_chunks.append((
                None, asset.page, ci, chunk,
                asset.asset_type, asset.id, asset.caption,
            ))

    if not all_chunks:
        return 0

    # 批量嵌入
    texts = [c[3] for c in all_chunks]
    vectors = embed_texts(texts)

    for (node, page, ci, content, src_type, asset_id, caption), vec in zip(all_chunks, vectors):
        vd = models.VectorDocument(
            paper_id=paper_id,
            node_id=node.id if node else None,
            asset_id=asset_id,
            source_type=src_type,
            page=page,
            chunk_index=ci,
            content=content,
            caption=caption,
            embedding_model=EMBEDDING_MODEL,
            embedding_vector=serialize_vector(vec),
        )
        db.add(vd)

    db.commit()
    logger.info(f"Indexed paper {paper_id}: {len(all_chunks)} chunks (incl. {len(assets)} assets)")
    return len(all_chunks)


class RAGSource:
    """检索到的单条溯源信息"""
    def __init__(self, paper_id: int, node_id: Optional[int], page: Optional[int],
                 content: str, score: float, paper_title: str = ""):
        self.paper_id = paper_id
        self.node_id = node_id
        self.page = page
        self.content = content
        self.score = score
        self.paper_title = paper_title


def _classify_question(question: str) -> str:
    q = (question or "").lower()
    if any(k in q for k in ["compare", "对比", "差异", "better", "vs"]):
        return "comparison"
    if any(k in q for k in ["limit", "局限", "缺点", "gap", "不足"]):
        return "limitation_gap"
    if any(k in q for k in ["why", "原因", "解释", "原理"]):
        return "explanation"
    return "factual_lookup"


def _link_entities_from_question(db: Session, question: str) -> List[Dict]:
    q = (question or "").lower()
    tokens = [t for t in re.split(r"[^a-zA-Z0-9\-\u4e00-\u9fff]+", q) if len(t) >= 2]
    entities = db.query(models.KGEntity).all()
    linked = []
    for ent in entities:
        hit = 0
        name = (ent.canonical_name or "").lower()
        display = (ent.display_name or "").lower()
        for t in tokens:
            if t in name or t in display:
                hit += 1
        if hit > 0:
            linked.append({
                "id": ent.id,
                "entity_type": ent.entity_type,
                "canonical_name": ent.canonical_name,
                "display_name": ent.display_name,
                "score": hit,
            })
    linked.sort(key=lambda x: x["score"], reverse=True)
    return linked[:10]


def _query_terms(text: str) -> List[str]:
    raw_terms = re.split(r"[^a-zA-Z0-9\-\u4e00-\u9fff]+", (text or "").lower())
    terms = []
    seen = set()
    for term in raw_terms:
        if len(term) < 2 or term in seen:
            continue
        terms.append(term)
        seen.add(term)
    return terms


def _lexical_score(question_terms: List[str], content: str) -> float:
    if not question_terms:
        return 0.0
    text = (content or "").lower()
    hits = 0
    weighted_hits = 0.0
    for term in question_terms:
        if term in text:
            hits += 1
            weighted_hits += 1.0
            # Give repeated exact mentions a small boost without letting long chunks dominate.
            weighted_hits += min(text.count(term) - 1, 3) * 0.08
    coverage = hits / len(question_terms)
    weighted = weighted_hits / len(question_terms)
    return round(min((coverage * 0.75) + (weighted * 0.25), 1.0), 4)


def _vector_retrieve(
    db: Session,
    paper_ids: List[int],
    question: str,
    top_k: int,
    source_types: Optional[List[str]] = None,
    min_score: Optional[float] = None,
    retrieval_mode: str = "hybrid",
) -> tuple[List[Dict], Dict]:
    query = db.query(models.VectorDocument).filter(models.VectorDocument.paper_id.in_(paper_ids))
    allowed_source_types = [s for s in (source_types or []) if s in {"text", "figure", "table"}]
    if allowed_source_types:
        query = query.filter(models.VectorDocument.source_type.in_(allowed_source_types))

    vdocs = query.all()
    if not vdocs:
        return [], {
            "candidate_chunks": 0,
            "filtered_chunks": 0,
            "retrieval_mode": retrieval_mode,
            "source_types": allowed_source_types or ["text", "figure", "table"],
        }

    q_vec = embed_single(question)
    q_terms = _query_terms(question)
    threshold = MIN_RETRIEVAL_SCORE if min_score is None else float(min_score)
    use_hybrid = retrieval_mode != "vector"
    scored = []
    for vd in vdocs:
        if not vd.embedding_vector:
            continue
        doc_vec = deserialize_vector(vd.embedding_vector)
        vector_score = cosine_similarity(q_vec, doc_vec)
        lexical = _lexical_score(q_terms, " ".join([vd.content or "", vd.caption or ""]))
        score = (vector_score * 0.68 + lexical * 0.32) if use_hybrid else vector_score
        scored.append((vd, score, vector_score, lexical))
    scored.sort(key=lambda x: x[1], reverse=True)
    filtered = [(vd, score, vector_score, lexical) for vd, score, vector_score, lexical in scored if score >= threshold]
    top = filtered[:top_k]

    paper_map = {}
    if top:
        pids = list({vd.paper_id for vd, _, _, _ in top})
        papers = db.query(models.Paper).filter(models.Paper.id.in_(pids)).all()
        paper_map = {p.id: p.title for p in papers}

    sources = []
    for vd, score, vector_score, lexical in top:
        sources.append({
            "paper_id": vd.paper_id,
            "paper_title": paper_map.get(vd.paper_id, ""),
            "node_id": vd.node_id,
            "page": vd.page,
            "content": vd.content,
            "score": round(score, 4),
            "vector_score": round(vector_score, 4),
            "lexical_score": lexical,
            "source_type": getattr(vd, 'source_type', 'text') or 'text',
            "asset_id": getattr(vd, 'asset_id', None),
            "caption": getattr(vd, 'caption', None),
        })
    stats = {
        "candidate_chunks": len(vdocs),
        "scored_chunks": len(scored),
        "filtered_chunks": len(filtered),
        "query_terms": q_terms,
        "retrieval_mode": "hybrid" if use_hybrid else "vector",
        "source_types": allowed_source_types or ["text", "figure", "table"],
        "min_retrieval_score": threshold,
    }
    return sources, stats


def _ensure_project_index(db: Session, paper_ids: List[int]) -> Dict[str, int]:
    """确保项目内可解析论文已建立向量索引。"""
    indexed_papers = 0
    indexed_chunks = 0
    for paper_id in paper_ids:
        has_index = (
            db.query(models.VectorDocument.id)
            .filter(models.VectorDocument.paper_id == paper_id)
            .first()
            is not None
        )
        if has_index:
            continue

        has_nodes = (
            db.query(models.DocumentNode.id)
            .filter(models.DocumentNode.paper_id == paper_id)
            .first()
            is not None
        )
        if not has_nodes:
            continue

        chunks = index_paper(db, paper_id)
        if chunks > 0:
            indexed_papers += 1
            indexed_chunks += chunks

    return {"indexed_papers": indexed_papers, "indexed_chunks": indexed_chunks}


def query_project(
    db: Session,
    project_id: int,
    question: str,
    top_k: int = TOP_K,
    requested_paper_ids: Optional[List[int]] = None,
    source_types: Optional[List[str]] = None,
    min_score: Optional[float] = None,
    retrieval_mode: str = "hybrid",
    session_id: Optional[str] = None,
    current_task_type: Optional[str] = None,
    output_mode: Optional[str] = None,
    language: Optional[str] = None,
    constraints: Optional[Dict] = None,
) -> Dict:
    """在项目范围内检索并回答问题

    返回:
        {
            "answer": str,
            "sources": [{"paper_id", "paper_title", "node_id", "page", "content", "score"}]
        }
    """
    # 获取项目下所有论文 ID
    project_paper_ids = [
        pid for (pid,) in
        db.query(models.Paper.id).filter(models.Paper.project_id == project_id).all()
    ]
    if not project_paper_ids:
        return {
            "answer": "该项目下暂无论文。",
            "sources": [],
            "evidence_pack": None,
            "graph_statements": [],
            "retrieval_stats": {
                "auto_indexed_papers": 0,
                "auto_indexed_chunks": 0,
                "vector_sources": 0,
                "graph_statements": 0,
                "effective_papers": 0,
                "candidate_chunks": 0,
                "filtered_chunks": 0,
                "retrieval_mode": retrieval_mode,
            },
        }

    if requested_paper_ids:
        allowed = set(project_paper_ids)
        paper_ids = [pid for pid in requested_paper_ids if pid in allowed]
        if not paper_ids:
            return {
                "answer": "当前筛选条件下没有可检索的项目论文。",
                "sources": [],
                "evidence_pack": None,
                "graph_statements": [],
                "retrieval_stats": {
                    "requested_papers": len(requested_paper_ids),
                    "effective_papers": 0,
                    "vector_sources": 0,
                    "graph_statements": 0,
                    "retrieval_mode": retrieval_mode,
                },
            }
    else:
        paper_ids = project_paper_ids

    auto_index_stats = _ensure_project_index(db, paper_ids)

    context_pack = None
    turn_service = ConversationMemoryService(db)
    summary_service = ConversationSummarizer(db)
    state_service = SessionStateService(db)
    memory_store = MemoryStore(db)
    context_manager = ContextManager(db)

    if session_id:
        turn_service.append_turn(session_id=session_id, role="user", content=question)
        state_delta = {
            "latest_user_goal": question,
            "current_task_type": current_task_type or "qa",
        }
        if output_mode:
            state_delta["output_mode"] = output_mode
        if language:
            state_delta["language"] = language
        if constraints:
            state_delta["constraints"] = constraints
        state_service.apply_state_delta(session_id=session_id, project_id=project_id, delta=state_delta)

        if summary_service.should_summarize(session_id):
            summary_service.summarize_turn_window(session_id=session_id, project_id=project_id)
            summary_service.merge_summaries_into_checkpoint(project_id=project_id, session_id=session_id)

        context_pack = context_manager.build_llm_context(
            session_id=session_id,
            project_id=project_id,
            user_query=question,
            top_k_memories=5,
            top_k_evidence=top_k,
        )

    qtype = _classify_question(question)
    linked_entities = _link_entities_from_question(db, question)

    kg = KGService(db)
    graph_statements = kg.query_trusted_statements(project_id=project_id, question=question, top_k=max(8, top_k * 2))

    sources, vector_stats = _vector_retrieve(
        db,
        paper_ids,
        question,
        top_k,
        source_types=source_types,
        min_score=min_score,
        retrieval_mode=retrieval_mode,
    )

    if not graph_statements and not sources:
        return {
            "answer": "当前证据不足，无法确定。请先构建索引或知识图谱。",
            "sources": [],
            "evidence_pack": None,
            "graph_statements": [],
            "retrieval_stats": {
                "auto_indexed_papers": auto_index_stats["indexed_papers"],
                "auto_indexed_chunks": auto_index_stats["indexed_chunks"],
                "vector_sources": 0,
                "graph_statements": 0,
                "effective_papers": len(paper_ids),
                **vector_stats,
            },
        }

    evidence_pack = EvidencePacker.build_evidence_pack(
        query=question,
        linked_entities=linked_entities,
        statements=graph_statements,
        passages=sources,
    )

    llm = LLMClient()
    if context_pack:
        answer = llm.answer_with_context_pack(question, context_pack, evidence_pack, qtype)
    else:
        answer = llm.answer_with_evidence_pack(question, evidence_pack, qtype)

    if session_id:
        turn_service.append_turn(session_id=session_id, role="assistant", content=answer)

        # 对比/Gap/阶段总结类问答产出写入长期记忆
        if qtype in ("comparison", "limitation_gap", "explanation"):
            memory_store.write_memory_item(
                project_id=project_id,
                session_id=session_id,
                memory_type=models.MemoryType.conclusion.value,
                title=f"{qtype}_result",
                summary_text=answer[:800],
                structured_data={
                    "question": question,
                    "qtype": qtype,
                    "graph_statements": len(graph_statements),
                    "vector_sources": len(sources),
                    "retrieval_mode": vector_stats.get("retrieval_mode"),
                },
                importance_score=0.75,
                confidence=0.65,
                is_pinned=False,
            )

        # 用户明确传入的约束写入长期记忆
        if constraints:
            memory_store.write_memory_item(
                project_id=project_id,
                session_id=session_id,
                memory_type=models.MemoryType.filter_constraint.value,
                title="query_constraints",
                summary_text=str(constraints),
                structured_data=constraints,
                importance_score=0.85,
                confidence=0.9,
                is_pinned=False,
            )

        memory_store.compact_memories(project_id=project_id)
        memory_store.prune_low_value_memories(project_id=project_id)

    return {
        "answer": answer,
        "sources": sources,
        "evidence_pack": evidence_pack,
        "graph_statements": graph_statements,
        "context_pack": context_pack,
        "retrieval_stats": {
            "auto_indexed_papers": auto_index_stats["indexed_papers"],
            "auto_indexed_chunks": auto_index_stats["indexed_chunks"],
            "vector_sources": len(sources),
            "graph_statements": len(graph_statements),
            "effective_papers": len(paper_ids),
            "embedding_provider": EMBEDDING_PROVIDER,
            "embedding_model": EMBEDDING_MODEL,
            **vector_stats,
        },
    }
