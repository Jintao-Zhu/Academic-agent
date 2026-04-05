"""嵌入服务：将文本转换为向量表示

当前为占位实现（哈希向量），后续可替换为 OpenAI / sentence-transformers 等真实模型。
"""
import hashlib
import json
from typing import List


EMBEDDING_DIM = 128
EMBEDDING_MODEL = "placeholder-v1"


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
    return [_hash_embed(t) for t in texts]


def embed_single(text: str) -> List[float]:
    """嵌入单条文本"""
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
