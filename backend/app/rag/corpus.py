"""预切分校规语料及检索结果。"""

from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, ValidationError


class SearchHit(NamedTuple):
    chunk_id: str
    text: str
    metadata: dict
    score: float


class CorpusChunk(BaseModel):
    model_config = ConfigDict(strict=True)

    chunk_id: str
    text: str
    doc_id: str
    title: str
    source_file: str
    section: str
    scope: str
    source_type: str
    page_start: int | None = None
    page_end: int | None = None

    @property
    def metadata(self) -> dict:
        return self.model_dump(exclude={"chunk_id", "text"}, exclude_none=True)

    def as_bm25_record(self) -> dict:
        return {"chunk_id": self.chunk_id, "content": self.text, "metadata": self.metadata}


def retrieval_text(text: str, metadata: dict) -> str:
    """为两路检索补充标题、条款和范围，保留引用使用的正文。"""
    context = [str(metadata[key]) for key in ("title", "section", "scope") if metadata.get(key)]
    return "\n".join([*context, text])


def result_metadata(metadata: dict) -> dict:
    """保留原始出处字段，并补充既有调用方使用的 source 和 page。"""
    result = metadata.copy()
    source = metadata.get("source_file")
    if source:
        start = metadata.get("page_start")
        section = metadata.get("section")
        if start is None and section:
            source = f"{source}，{section}"
        result.setdefault("source", source)
        if start is not None:
            end = metadata.get("page_end") or start
            result.setdefault("page", start if start == end else f"{start}至{end}")
    return result


def load_corpus(path: Path) -> list[CorpusChunk]:
    chunks = []
    seen_ids = set()
    with path.open(encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                chunk = CorpusChunk.model_validate_json(line)
            except ValidationError as exc:
                raise ValueError(f"{path}:{line_number} 语料记录格式错误") from exc
            if not chunk.chunk_id.strip() or not chunk.text.strip():
                raise ValueError(f"{path}:{line_number} chunk_id 和 text 不能为空")
            if chunk.chunk_id in seen_ids:
                raise ValueError(f"{path}:{line_number} chunk_id 重复：{chunk.chunk_id}")
            seen_ids.add(chunk.chunk_id)
            chunks.append(chunk)

    if not chunks:
        raise ValueError(f"{path} 没有可导入的片段")
    return chunks
