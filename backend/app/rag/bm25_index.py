"""BM25 关键词检索索引 — 基于 jieba 中文分词"""

import json
import os
import pickle
from typing import List, Tuple
from rank_bm25 import BM25Okapi
import jieba


class BM25IndexManager:
    """BM25 索引管理器 — 支持持久化"""

    INDEX_FILE = "./data/bm25_index.pkl"
    CORPUS_FILE = "./data/bm25_corpus.json"

    def __init__(self):
        self._bm25: BM25Okapi | None = None
        self._corpus: List[dict] = []  # [{chunk_id, content, metadata}, ...]
        self._tokenized_corpus: List[List[str]] = []

        self._load()

    def _tokenize(self, text: str) -> List[str]:
        """jieba 分词"""
        return [w for w in jieba.cut(text) if w.strip()]

    def rebuild(self, chunks: List[dict]) -> None:
        """重建 BM25 索引

        Args:
            chunks: [{"chunk_id": "...", "content": "...", "metadata": {...}}, ...]
        """
        self._corpus = chunks
        self._tokenized_corpus = [self._tokenize(c["content"]) for c in chunks]

        if self._tokenized_corpus:
            self._bm25 = BM25Okapi(self._tokenized_corpus)
        else:
            self._bm25 = None

        self._save()

    def add_chunks(self, chunks: List[dict]) -> None:
        """增量添加分块 (重建索引)"""
        self._corpus.extend(chunks)
        self.rebuild(self._corpus)

    def search(self, query: str, top_k: int = 10) -> List[Tuple[str, str, dict, float]]:
        """BM25 关键词检索

        Returns:
            [(chunk_id, content, metadata, score), ...]
        """
        if self._bm25 is None:
            return []

        tokenized_query = self._tokenize(query)
        scores = self._bm25.get_scores(tokenized_query)

        # 按分数排序
        ranked = sorted(
            enumerate(scores),
            key=lambda x: x[1],
            reverse=True,
        )[:top_k]

        results = []
        for idx, score in ranked:
            if score > 0:
                item = self._corpus[idx]
                results.append((
                    item["chunk_id"],
                    item["content"],
                    item.get("metadata", {}),
                    float(score),
                ))

        return results

    def _save(self) -> None:
        """持久化到磁盘"""
        os.makedirs(os.path.dirname(self.INDEX_FILE), exist_ok=True)
        try:
            # 保存 BM25 状态
            if self._bm25 is not None:
                with open(self.INDEX_FILE, "wb") as f:
                    pickle.dump({
                        "corpus": self._corpus,
                        "tokenized_corpus": self._tokenized_corpus,
                    }, f)
        except Exception as e:
            print(f"[BM25] Save failed: {e}")

    def _load(self) -> None:
        """从磁盘加载"""
        if not os.path.exists(self.INDEX_FILE):
            return
        try:
            with open(self.INDEX_FILE, "rb") as f:
                data = pickle.load(f)
                self._corpus = data["corpus"]
                self._tokenized_corpus = data["tokenized_corpus"]
                if self._tokenized_corpus:
                    self._bm25 = BM25Okapi(self._tokenized_corpus)
            print(f"[BM25] Loaded index with {len(self._corpus)} documents")
        except Exception as e:
            print(f"[BM25] Load failed: {e}")
            self._bm25 = None
            self._corpus = []

    @property
    def is_ready(self) -> bool:
        return self._bm25 is not None and len(self._corpus) > 0


# 全局单例
_bm25_index: BM25IndexManager | None = None


def get_bm25_index() -> BM25IndexManager:
    global _bm25_index
    if _bm25_index is None:
        _bm25_index = BM25IndexManager()
    return _bm25_index
