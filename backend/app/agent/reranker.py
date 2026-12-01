"""重排序模块 — 使用 Cross-Encoder 对候选片段二次打分"""

from typing import List, Tuple
from sentence_transformers import CrossEncoder
from functools import lru_cache
from app.config import get_settings

settings = get_settings()

# Cross-Encoder 模型名 (中文优化)
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"

_reranker_model: CrossEncoder | None = None


def _get_reranker() -> CrossEncoder:
    """获取或初始化重排序模型"""
    global _reranker_model
    if _reranker_model is None:
        print(f"[Reranker] Loading model: {RERANKER_MODEL}")
        _reranker_model = CrossEncoder(RERANKER_MODEL)
        print(f"[Reranker] Model loaded")
    return _reranker_model


async def rerank(
    query: str,
    candidates: List[Tuple[str, str, dict, float]],
    top_k: int = 5,
    min_score: float = 0.3,
) -> List[Tuple[str, str, dict, float]]:
    """对候选片段重新排序

    Args:
        query: 用户查询
        candidates: [(chunk_id, content, metadata, score), ...]
        top_k: 返回数量
        min_score: 最低相关度阈值

    Returns:
        重新排序后的候选列表
    """
    if not candidates:
        return []

    model = _get_reranker()

    # 构建 (query, chunk) 对
    pairs = [(query, content) for _, content, _, _ in candidates]

    # 批量打分 (同步但快速)
    scores = model.predict(pairs)

    # 按分数降序排列
    ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)

    results = []
    for (chunk_id, content, metadata, old_score), new_score in ranked:
        if new_score >= min_score:
            results.append((chunk_id, content, metadata, float(new_score)))

    return results[:top_k]
