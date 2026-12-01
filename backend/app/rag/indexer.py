"""将已有 JSONL 语料导入 Chroma。"""

import asyncio
from pathlib import Path

from .bm25_index import get_bm25_index
from .corpus import CorpusChunk, load_corpus, retrieval_text
from .embedding_service import embed_texts
from .settings import get_rag_settings
from .vector_store import get_vector_store


def _write_index(chunks: list[CorpusChunk], embeddings: list[list[float]]) -> None:
    bm25 = get_bm25_index()
    get_vector_store().add_chunks(
        chunk_ids=[chunk.chunk_id for chunk in chunks],
        embeddings=embeddings,
        documents=[chunk.text for chunk in chunks],
        metadatas=[chunk.metadata for chunk in chunks],
    )
    bm25.rebuild(chunk.as_bm25_record() for chunk in chunks)


async def index_corpus(path: str | Path | None = None) -> int:
    """用原片段 ID 写入语料。同一 ID 重复导入时更新原记录。

    默认读取项目语料，RAG_CORPUS_PATH 可用于让各进程使用同一份自定义语料。
    """
    corpus_path = Path(path) if path is not None else get_rag_settings().corpus_path
    chunks = await asyncio.to_thread(load_corpus, corpus_path)
    texts = [retrieval_text(chunk.text, chunk.metadata) for chunk in chunks]
    embeddings = await embed_texts(texts)
    await asyncio.to_thread(_write_index, chunks, embeddings)
    return len(chunks)
