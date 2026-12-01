"""RAG 服务地址和语料配置。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class RagSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    chroma_url: str | None = None
    chroma_collection: str = "school_rules"
    embedding_base_url: str | None = None
    embedding_model: str = "bge-m3"
    rag_corpus_path: Path = Path("corpus/chunks.jsonl")

    @property
    def corpus_path(self) -> Path:
        return REPOSITORY_ROOT / self.rag_corpus_path


@lru_cache(maxsize=1)
def get_rag_settings() -> RagSettings:
    return RagSettings()
