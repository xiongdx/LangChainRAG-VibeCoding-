"""通过 Chroma HTTP 客户端存取向量。"""

from functools import lru_cache

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings as ChromaSettings
from chromadb.errors import NotFoundError
from chromadb.utils.batch_utils import create_batches

from .corpus import SearchHit, result_metadata
from .settings import get_rag_settings


class VectorStoreManager:
    def __init__(self) -> None:
        settings = get_rag_settings()
        if not settings.chroma_url:
            raise ValueError("请在 .env 中设置 CHROMA_URL")

        self._client = chromadb.HttpClient(
            host=settings.chroma_url,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._name = settings.chroma_collection
        self._model = settings.embedding_model
        self._collection: Collection | None = None

    def _use_collection(self, collection: Collection) -> Collection:
        indexed_model = (collection.metadata or {}).get("embedding_model")
        if indexed_model and indexed_model != self._model:
            raise ValueError(f"Chroma 集合 {self._name} 的嵌入模型为 {indexed_model}，请为新模型使用新集合")
        self._collection = collection
        return collection

    @property
    def collection(self) -> Collection:
        if self._collection is None:
            try:
                collection = self._client.get_collection(self._name, embedding_function=None)
            except NotFoundError as exc:
                raise ValueError(f"Chroma 集合 {self._name} 不存在，请先用 index_corpus 建库") from exc
            return self._use_collection(collection)
        return self._collection

    def add_chunks(
        self,
        chunk_ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict],
    ) -> None:
        if not len(chunk_ids) == len(embeddings) == len(documents) == len(metadatas):
            raise ValueError("ID、向量、正文和元数据的数量必须一致")
        if not chunk_ids:
            return

        collection = self._collection
        if collection is None:
            collection = self._client.get_or_create_collection(
                name=self._name,
                configuration={"hnsw": {"space": "cosine"}},
                metadata={"embedding_model": self._model},
                embedding_function=None,
            )
            self._use_collection(collection)

        for ids, vectors, metadata, texts in create_batches(
            self._client,
            ids=chunk_ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=documents,
        ):
            collection.upsert(ids=ids, embeddings=vectors, metadatas=metadata, documents=texts)

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        where_filter: dict | None = None,
    ) -> list[SearchHit]:
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
        if not results["ids"] or not results["ids"][0]:
            return []

        documents = results["documents"]
        metadatas = results["metadatas"]
        distances = results["distances"]
        if documents is None or metadatas is None or distances is None:
            raise ValueError("Chroma 查询结果缺少正文、元数据或距离")

        return [
            SearchHit(chunk_id, text or "", result_metadata(metadata or {}), 1.0 - distance)
            for chunk_id, text, metadata, distance in zip(
                results["ids"][0], documents[0], metadatas[0], distances[0], strict=True,
            )
        ]

    def delete_by_doc_id(self, doc_id: str) -> None:
        self.collection.delete(where={"doc_id": doc_id})

    def count(self) -> int:
        return self.collection.count()


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStoreManager:
    return VectorStoreManager()
