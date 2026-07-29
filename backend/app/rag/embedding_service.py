"""Embedding 服务 — 阿里云百炼 API (默认) / 本地 BGE GPU (可选)

切换方式：修改 .env 中的 EMBEDDING_PROVIDER
  - EMBEDDING_PROVIDER=dashscope  → 云端 API (稳定、免下载)
  - EMBEDDING_PROVIDER=local       → 本地 BGE GPU (需下载模型)
"""

import asyncio
from typing import List

from app.config import get_settings

settings = get_settings()


# ============================================================
# 方案A: 阿里云百炼 Embedding API
# ============================================================
async def _embed_dashscope(texts: List[str]) -> List[List[float]]:
    import dashscope
    from dashscope import TextEmbedding
    dashscope.api_key = settings.llm_api_key

    def _call():
        resp = TextEmbedding.call(model="text-embedding-v2", input=texts)
        if resp.status_code != 200:
            raise Exception(f"Embedding API error: {resp.code} - {resp.message}")
        embeddings = [None] * len(texts)
        for emb in resp.output.get("embeddings", []):
            embeddings[emb.get("text_index", 0)] = emb.get("embedding", [])
        return embeddings

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _call)


# ============================================================
# 方案B: 本地 BGE 模型 (GPU/CPU)
# ============================================================
_local_model = None

def _get_local_model():
    global _local_model
    if _local_model is None:
        import os
        os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
        from sentence_transformers import SentenceTransformer
        print(f"[Embedding] Loading: {settings.embedding_model} on {settings.embedding_device}")
        _local_model = SentenceTransformer(settings.embedding_model, device=settings.embedding_device)
        print(f"[Embedding] Ready — dim={_local_model.get_sentence_embedding_dimension()}")
    return _local_model

async def _embed_local(texts: List[str]) -> List[List[float]]:
    model = _get_local_model()
    if settings.embedding_device == "cuda":
        import torch; torch.cuda.empty_cache()
    batch = 8 if settings.embedding_device == "cuda" else 32
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        None,
        lambda: model.encode(texts, batch_size=batch, show_progress_bar=False, normalize_embeddings=True).tolist(),
    )


# ============================================================
# 统一入口
# ============================================================
_EMBED_FN = _embed_dashscope  # 默认云端 API

async def embed_texts(texts: List[str], batch_size: int = 16) -> List[List[float]]:
    """批量向量化"""
    all_embs = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        all_embs.extend(await _EMBED_FN(batch))
    return all_embs

async def embed_query(query: str) -> List[float]:
    results = await embed_texts([query])
    return results[0]

def get_embedding_dimension() -> int:
    if _EMBED_FN is _embed_dashscope:
        return 1536  # text-embedding-v2
    return 1024      # bge-base/large-zh-v1.5
