"""ChromaDB 向量存储封装"""

import os
import uuid
import chromadb
from typing import List, Tuple
from chromadb.config import Settings as ChromaSettings


class VectorStoreManager:
    """ChromaDB 向量存储管理器"""

    COLLECTION_NAME = "kb_chunks"

    def __init__(self, persist_dir: str = "./data/chromadb"):
        self.persist_dir = os.path.abspath(persist_dir)
        os.makedirs(self.persist_dir, exist_ok=True)

        self._client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def collection(self):
        return self._collection

    def add_chunks(
        self,
        chunk_ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[dict],
    ) -> None:
        """批量添加向量"""
        if not chunk_ids:
            return
        self._collection.add(
            ids=chunk_ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        where_filter: dict = None,
    ) -> List[Tuple[str, str, dict, float]]:
        """向量相似度检索"""
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        output = []
        if results["ids"] and results["ids"][0]:
            for i in range(len(results["ids"][0])):
                chunk_id = results["ids"][0][i]
                document = results["documents"][0][i] if results["documents"] else ""
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results["distances"] else 0.0
                # 余弦距离转相似度: similarity = 1 - distance (对于归一化向量)
                score = 1.0 - distance
                output.append((chunk_id, document, metadata, score))

        return output

    def delete_by_doc_id(self, doc_id: str) -> None:
        """删除指定文档的所有向量"""
        try:
            self._collection.delete(where={"doc_id": doc_id})
        except Exception:
            pass

    def count(self) -> int:
        """返回向量总数"""
        return self._collection.count()

    def delete_collection(self) -> None:
        """删除整个集合 (危险操作)"""
        self._client.delete_collection(self.COLLECTION_NAME)
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )


# 全局单例
_vector_store: VectorStoreManager | None = None


def get_vector_store(persist_dir: str = "./data/chromadb") -> VectorStoreManager:
    """获取向量存储单例"""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreManager(persist_dir)
    return _vector_store
