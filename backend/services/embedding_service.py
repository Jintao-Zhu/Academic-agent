"""嵌入服务：将文本转换为向量表示。

默认使用哈希向量（便于本地快速启动）。当安装了 sentence-transformers 并设置
EMBEDDING_PROVIDER=sentence-transformers 时，自动切换到真实语义向量。
"""
import hashlib
import json
import logging
import os
from typing import List


logger = logging.getLogger("structura.embedding")


EMBEDDING_DIM = 128
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "hash").strip().lower()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

_st_model = None


def _get_st_model():
    """惰性加载 sentence-transformers 模型，失败时返回 None。"""
    global _st_model
    if _st_model is not None:
        return _st_model
    try:
        from sentence_transformers import SentenceTransformer

        _st_model = SentenceTransformer(EMBEDDING_MODEL)
        logger.info("Loaded sentence-transformers model: %s", EMBEDDING_MODEL)
        return _st_model
    except Exception as exc:
        logger.warning(
            "Failed to load sentence-transformers model (%s), fallback to hash embedding: %s",
            EMBEDDING_MODEL,
            exc,
        )
        return None


def _hash_embed(text: str) -> List[float]:
    """用 SHA-256 生成伪向量（确定性，仅用于骨架开发）"""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    # 将十六进制字符映射到 [-1, 1] 区间
    vec = []
    for i in range(0, min(len(digest), EMBEDDING_DIM * 2), 2):
        byte_val = int(digest[i:i + 2], 16)
        vec.append(round((byte_val / 255.0) * 2 - 1, 6))
    # 补齐到 EMBEDDING_DIM
    while len(vec) < EMBEDDING_DIM:
        vec.append(0.0)
    return vec[:EMBEDDING_DIM]


def embed_texts(texts: List[str]) -> List[List[float]]:
    """批量嵌入文本，返回向量列表"""
    if EMBEDDING_PROVIDER in {"sentence-transformers", "st", "sbert"}:
        model = _get_st_model()
        if model is not None:
            vectors = model.encode(texts, normalize_embeddings=True).tolist()
            return [[float(x) for x in vec] for vec in vectors]
    return [_hash_embed(t) for t in texts]


def embed_single(text: str) -> List[float]:
    """嵌入单条文本"""
    if EMBEDDING_PROVIDER in {"sentence-transformers", "st", "sbert"}:
        model = _get_st_model()
        if model is not None:
            vec = model.encode([text], normalize_embeddings=True)[0].tolist()
            return [float(x) for x in vec]
    return _hash_embed(text)


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """余弦相似度"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def serialize_vector(vec: List[float]) -> str:
    """序列化向量为 JSON 字符串（存入数据库）"""
    return json.dumps(vec)


def deserialize_vector(s: str) -> List[float]:
    """从 JSON 字符串反序列化向量"""
    return json.loads(s)
