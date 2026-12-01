"""用 jieba 和 rank-bm25 检索预切分语料。"""

import json
import warnings
from collections.abc import Iterable
from hashlib import sha256
from operator import itemgetter
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from rank_bm25 import BM25Okapi

from .corpus import SearchHit, load_corpus, result_metadata, retrieval_text
from .settings import REPOSITORY_ROOT, get_rag_settings


# 编译源码时，警告的模块名可能是文件路径。
with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message=r"invalid escape sequence",
        category=SyntaxWarning,
        module=r"(?:jieba(?:\.|$)|.*[/\\]jieba[/\\])",
    )
    import jieba


class BM25IndexManager:
    def __init__(self, chunks: Iterable[dict] = (), upload_file: Path | None = None) -> None:
        self._lock = Lock()
        self._upload_file = upload_file
        self._base = tuple(chunks)
        self._uploads: dict[str, dict] = {}
        if upload_file is not None and upload_file.is_file():
            records = json.loads(upload_file.read_text(encoding="utf-8"))
            self._uploads = {record["chunk_id"]: record for record in records}
        self._snapshot = self._build(self._base, self._uploads)

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return [word for word in jieba.cut(text.casefold()) if any(char.isalnum() for char in word)]

    def _build(self, base: tuple[dict, ...], uploads: dict[str, dict]) -> tuple[list[dict], BM25Okapi | None]:
        by_id = {record["chunk_id"]: record for record in base}
        by_id.update(uploads)
        records = list(by_id.values())
        tokenized = [
            self._tokenize(retrieval_text(record["content"], record.get("metadata", {})))
            for record in records
        ]
        return records, BM25Okapi(tokenized) if any(tokenized) else None

    def rebuild(self, chunks: Iterable[dict]) -> None:
        """替换校规语料，保留通过既有上传接口写入的片段。"""
        with self._lock:
            base = tuple(chunks)
            self._snapshot = self._build(base, self._uploads)
            self._base = base

    def add_chunks(self, chunks: list[dict]) -> None:
        """供既有上传服务按片段 ID 更新稀疏索引。"""
        if not chunks:
            return
        with self._lock:
            uploads = self._uploads | {record["chunk_id"]: record for record in chunks}
            snapshot = self._build(self._base, uploads)
            self._save_uploads(uploads)
            self._uploads = uploads
            self._snapshot = snapshot

    def _save_uploads(self, uploads: dict[str, dict]) -> None:
        if self._upload_file is None:
            return
        folder = self._upload_file.parent
        folder.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as output:
                temporary = Path(output.name)
                json.dump(list(uploads.values()), output, ensure_ascii=False)
            temporary.replace(self._upload_file)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def search(self, query: str, top_k: int = 10, category_filter: str | None = None) -> list[SearchHit]:
        records, bm25 = self._snapshot
        if bm25 is None or top_k < 1:
            return []

        tokens = self._tokenize(query)
        # BM25 的匹配分数在很小的语料上也可能为零或负数，按词项重合判断是否命中。
        matches = [
            index
            for index, record in enumerate(records)
            if (not category_filter or record.get("metadata", {}).get("category") == category_filter)
            and any(token in bm25.doc_freqs[index] for token in tokens)
        ]
        scores = bm25.get_batch_scores(tokens, matches)
        ranked = sorted(zip(matches, scores, strict=True), key=itemgetter(1), reverse=True)[:top_k]
        return [
            SearchHit(
                records[index]["chunk_id"],
                records[index]["content"],
                result_metadata(records[index].get("metadata", {})),
                float(score),
            )
            for index, score in ranked
        ]

    @property
    def is_ready(self) -> bool:
        return self._snapshot[1] is not None


_bm25_index: BM25IndexManager | None = None
_initialization_lock = Lock()


def get_bm25_index() -> BM25IndexManager:
    global _bm25_index
    with _initialization_lock:
        if _bm25_index is None:
            settings = get_rag_settings()
            collection = f"{settings.chroma_url}\0{settings.chroma_collection}"
            namespace = sha256(collection.encode()).hexdigest()[:16]
            upload_file = REPOSITORY_ROOT / "data" / f"bm25_uploads_{namespace}.json"
            chunks = load_corpus(settings.corpus_path)
            _bm25_index = BM25IndexManager((chunk.as_bm25_record() for chunk in chunks), upload_file=upload_file)
        return _bm25_index
