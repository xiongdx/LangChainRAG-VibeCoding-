"""后端依赖就绪检查，不修改远端服务状态。"""

from __future__ import annotations

import asyncio

from app.config import get_settings
from app.rag.bm25_index import get_bm25_index
from app.rag.embedding_service import embed_query
from app.rag.settings import get_rag_settings
from app.rag.vector_store import get_vector_store


def _result(ok: bool, message: str, **details) -> dict:
    return {"ok": ok, "message": message, **details}


async def _check_sparse() -> dict:
    try:
        index = await asyncio.to_thread(get_bm25_index)
        return _result(index.is_ready, "本地 BM25 已就绪" if index.is_ready else "本地 BM25 为空")
    except Exception as exc:
        return _result(False, f"本地 BM25 初始化失败: {type(exc).__name__}: {exc}")


async def _check_chroma() -> dict:
    settings = get_rag_settings()
    if not settings.chroma_url:
        return _result(False, "未配置 CHROMA_URL")
    try:
        store = await asyncio.wait_for(asyncio.to_thread(get_vector_store), timeout=6)
        count = await asyncio.wait_for(asyncio.to_thread(store.count), timeout=6)
        return _result(
            True,
            "Chroma 集合可访问",
            url=settings.chroma_url,
            collection=settings.chroma_collection,
            count=count,
        )
    except Exception as exc:
        return _result(
            False,
            f"Chroma 不可用: {type(exc).__name__}: {exc}",
            url=settings.chroma_url,
            collection=settings.chroma_collection,
        )


async def _check_embedding() -> dict:
    settings = get_rag_settings()
    if not settings.embedding_base_url:
        return _result(False, "未配置 EMBEDDING_BASE_URL")
    try:
        vector = await asyncio.wait_for(embed_query("后端健康检查"), timeout=12)
        return _result(
            True,
            "Ollama 嵌入模型可用",
            url=settings.embedding_base_url,
            model=settings.embedding_model,
            dimension=len(vector),
        )
    except Exception as exc:
        return _result(
            False,
            f"Ollama 不可用: {type(exc).__name__}: {exc}",
            url=settings.embedding_base_url,
            model=settings.embedding_model,
        )


async def check_readiness() -> dict:
    """同时检查本地检索、远程检索和 LLM 配置。"""
    sparse, chroma, embedding = await asyncio.gather(
        _check_sparse(),
        _check_chroma(),
        _check_embedding(),
    )
    app_settings = get_settings()
    llm = _result(
        app_settings.llm_configured,
        "LLM 配置完整" if app_settings.llm_configured else "LLM 配置为空或仍为示例占位符",
        base_url=app_settings.llm_base_url if app_settings.llm_configured else None,
        model=app_settings.llm_model if app_settings.llm_configured else None,
    )
    components = {"sparse": sparse, "chroma": chroma, "embedding": embedding, "llm": llm}
    ready = all(component["ok"] for component in components.values())
    return {"status": "ready" if ready else "degraded", "components": components}
