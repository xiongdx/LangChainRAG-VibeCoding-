"""用远端 Ollama 为文档和问题生成向量。"""

import httpx
from pydantic import FiniteFloat, TypeAdapter

from .settings import get_rag_settings


_embedding_batch = TypeAdapter(list[list[FiniteFloat]])


async def embed_texts(texts: list[str], batch_size: int = 16) -> list[list[float]]:
    if batch_size < 1:
        raise ValueError("batch_size 必须大于 0")
    if not texts:
        return []

    settings = get_rag_settings()
    if not settings.embedding_base_url:
        raise ValueError("请在 .env 中设置 EMBEDDING_BASE_URL")

    endpoint = settings.embedding_base_url.rstrip("/")
    if not endpoint.endswith("/api/embed"):
        endpoint = f"{endpoint}/api/embed"

    embeddings = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=5.0)) as client:
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = await client.post(
                endpoint,
                json={"model": settings.embedding_model, "input": batch, "truncate": False},
            )
            response.raise_for_status()
            try:
                vectors = _embedding_batch.validate_python(response.json()["embeddings"], strict=True)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("Ollama 返回的 embeddings 格式无效") from exc
            if len(vectors) != len(batch):
                raise ValueError("Ollama 返回的向量数与输入文本数不一致")
            dimension = len(embeddings[0]) if embeddings else len(vectors[0])
            if not dimension or any(len(vector) != dimension for vector in vectors):
                raise ValueError("Ollama 返回的向量维度不一致或为空")
            embeddings.extend(vectors)

    return embeddings


async def embed_query(query: str) -> list[float]:
    vector, = await embed_texts([query])
    return vector
