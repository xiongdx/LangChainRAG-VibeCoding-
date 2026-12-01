"""建库与校规片段检索的公开入口。"""

from .corpus import SearchHit
from .retriever import dense_search, hybrid_search, sparse_search
from .indexer import index_corpus

__all__ = ["SearchHit", "dense_search", "sparse_search", "hybrid_search", "index_corpus"]
