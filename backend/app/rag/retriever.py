"""稠密、稀疏及 RRF 混合检索。"""

import asyncio
from collections.abc import Iterable
from operator import attrgetter

from .bm25_index import get_bm25_index
from .corpus import SearchHit
from .embedding_service import embed_query
from .vector_store import get_vector_store


def _rrf_fusion(
    vector_results: Iterable[tuple[str, str, dict, float]],
    bm25_results: Iterable[tuple[str, str, dict, float]],
    k: int = 60,
) -> list[SearchHit]:
    merged: dict[str, SearchHit] = {}
    for results in (vector_results, bm25_results):
        for rank, (chunk_id, text, metadata, _) in enumerate(results, start=1):
            score = 1.0 / (k + rank)
            current = merged.get(chunk_id)
            if current is None:
                merged[chunk_id] = SearchHit(chunk_id, text, metadata, score)
            else:
                merged[chunk_id] = current._replace(score=current.score + score)
    return sorted(merged.values(), key=attrgetter("score"), reverse=True)


async def dense_search(query: str, top_k: int = 10, category_filter: str | None = None) -> list[SearchHit]:
    """对问题向量执行远端 Chroma 检索。"""
    query = query.strip()
    if not query or top_k < 1:
        return []

    vector = await embed_query(query)
    store = await asyncio.to_thread(get_vector_store)
    where = {"category": category_filter} if category_filter else None
    return await asyncio.to_thread(store.search, vector, top_k, where)


async def sparse_search(query: str, top_k: int = 10, category_filter: str | None = None) -> list[SearchHit]:
    """从本地语料检索 BM25 命中。"""
    if not query.strip() or top_k < 1:
        return []

    index = await asyncio.to_thread(get_bm25_index)
    return await asyncio.to_thread(index.search, query, top_k, category_filter)


async def hybrid_search(query: str, top_k: int = 10, category_filter: str | None = None) -> list[SearchHit]:
    """并行检索两路证据，单路故障时降级，双路故障时明确报错。"""
    dense, sparse = await asyncio.gather(
        dense_search(query, top_k, category_filter),
        sparse_search(query, top_k, category_filter),
        return_exceptions=True,
    )

    failures = []
    if isinstance(dense, Exception):
        failures.append(f"dense={type(dense).__name__}: {dense}")
        dense = []
    if isinstance(sparse, Exception):
        failures.append(f"sparse={type(sparse).__name__}: {sparse}")
        sparse = []
    if len(failures) == 2:
        raise RuntimeError("稠密和稀疏检索均不可用；" + "；".join(failures))

    return _rrf_fusion(dense, sparse)[:top_k]
