"""RAG 服务：索引构建 + 检索问答

核心流程：
1. index_paper: DocumentNode.content → 切 chunk → 嵌入 → 写入 vector_documents
2. query: 问题嵌入 → 余弦相似度检索 → LLM 生成答案 + sources
"""
import logging
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from backend import models
from backend.services.embedding_service import (
    embed_texts, embed_single, cosine_similarity,
    serialize_vector, deserialize_vector, EMBEDDING_MODEL,
)
from backend.services.llm_client import LLMClient

logger = logging.getLogger("structura.rag")

# 切 chunk 的最大字符数
CHUNK_MAX_CHARS = 512
# 检索时返回的最大数量
TOP_K = 5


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
        elif asset.raw_text:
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


def query_project(db: Session, project_id: int, question: str,
                  top_k: int = TOP_K) -> Dict:
    """在项目范围内检索并回答问题

    返回:
        {
            "answer": str,
            "sources": [{"paper_id", "paper_title", "node_id", "page", "content", "score"}]
        }
    """
    # 获取项目下所有论文 ID
    paper_ids = [
        pid for (pid,) in
        db.query(models.Paper.id).filter(models.Paper.project_id == project_id).all()
    ]
    if not paper_ids:
        return {"answer": "该项目下暂无论文。", "sources": []}

    # 获取所有向量文档
    vdocs = (
        db.query(models.VectorDocument)
        .filter(models.VectorDocument.paper_id.in_(paper_ids))
        .all()
    )
    if not vdocs:
        return {"answer": "项目下的论文尚未建立索引，请先执行 index。", "sources": []}

    # 嵌入问题
    q_vec = embed_single(question)

    # 计算相似度
    scored = []
    for vd in vdocs:
        if not vd.embedding_vector:
            continue
        doc_vec = deserialize_vector(vd.embedding_vector)
        score = cosine_similarity(q_vec, doc_vec)
        scored.append((vd, score))

    # 按相似度降序排列
    scored.sort(key=lambda x: x[1], reverse=True)
    top = scored[:top_k]

    if not top:
        return {"answer": "未找到相关内容。", "sources": []}

    # 取 paper_title 映射
    paper_map = {}
    if top:
        pids = list({vd.paper_id for vd, _ in top})
        papers = db.query(models.Paper).filter(models.Paper.id.in_(pids)).all()
        paper_map = {p.id: p.title for p in papers}

    # 构建 sources
    sources = []
    for vd, score in top:
        sources.append({
            "paper_id": vd.paper_id,
            "paper_title": paper_map.get(vd.paper_id, ""),
            "node_id": vd.node_id,
            "page": vd.page,
            "content": vd.content,
            "score": round(score, 4),
            "source_type": getattr(vd, 'source_type', 'text') or 'text',
            "asset_id": getattr(vd, 'asset_id', None),
            "caption": getattr(vd, 'caption', None),
        })

    # 使用 LLM 生成回答
    llm = LLMClient()
    answer = llm.answer_with_sources(question, sources)

    return {"answer": answer, "sources": sources}
