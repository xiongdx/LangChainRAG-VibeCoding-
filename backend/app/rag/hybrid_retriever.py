"""混合检索器 — 向量检索 + BM25 关键词检索 + RRF 融合"""

import asyncio
from typing import List, Tuple
from app.rag.vector_store import get_vector_store
from app.rag.bm25_index import get_bm25_index
from app.rag.embedding_service import embed_query
from app.config import get_settings

settings = get_settings()


def _rrf_fusion(
    vector_results: List[Tuple[str, str, dict, float]],
    bm25_results: List[Tuple[str, str, dict, float]],
    k: int = 60,
) -> List[Tuple[str, str, dict, float]]:
    """RRF (Reciprocal Rank Fusion) 融合两组检索结果"""
    scores = {}

    # 向量检索结果打分
    for rank, (chunk_id, content, metadata, score) in enumerate(vector_results, start=1):
        scores[chunk_id] = {
            "content": content,
            "metadata": metadata,
            "rrf_score": 1.0 / (k + rank),
            "vector_score": score,
            "bm25_score": 0.0,
        }

    # BM25 结果打分
    for rank, (chunk_id, content, metadata, score) in enumerate(bm25_results, start=1):
        if chunk_id in scores:
            scores[chunk_id]["rrf_score"] += 1.0 / (k + rank)
            scores[chunk_id]["bm25_score"] = score
        else:
            scores[chunk_id] = {
                "content": content,
                "metadata": metadata,
                "rrf_score": 1.0 / (k + rank),
                "vector_score": 0.0,
                "bm25_score": score,
            }

    # 按 RRF 分数降序排列
    merged = sorted(scores.items(), key=lambda x: x[1]["rrf_score"], reverse=True)

    return [
        (chunk_id, info["content"], info["metadata"], info["rrf_score"])
        for chunk_id, info in merged
    ]


async def hybrid_search(
    query: str,
    top_k: int = 10,
    category_filter: str = None,
) -> List[Tuple[str, str, dict, float]]:
    """混合检索: 向量 + BM25 → RRF 融合

    Returns:
        [(chunk_id, content, metadata, combined_score), ...]
    """
    vector_store = get_vector_store()
    bm25_index = get_bm25_index()

    # 1. 查询向量化
    query_embedding = await embed_query(query)

    # 2. 向量检索 (并行)
    where_filter = None
    if category_filter:
        where_filter = {"category": category_filter}

    vector_results = vector_store.search(query_embedding, top_k=top_k, where_filter=where_filter)

    # 3. BM25 检索
    bm25_results = bm25_index.search(query, top_k=top_k)

    # 4. RRF 融合
    merged = _rrf_fusion(vector_results, bm25_results)

    return merged[:top_k]
