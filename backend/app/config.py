"""应用配置管理 — 基于 pydantic-settings 从 .env 加载"""

from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    """应用全局配置"""

    # ==================== LLM ====================
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = "your-dashscope-api-key"
    llm_model: str = "qwen-plus"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 2048

    # ==================== Embedding ====================
    embedding_model: str = "BAAI/bge-large-zh-v1.5"
    embedding_device: str = "cpu"

    # ==================== Database ====================
    database_url: str = "sqlite+aiosqlite:///./data/rag_system.db"

    # ==================== Redis ====================
    redis_url: str = "redis://localhost:6379/0"

    # ==================== JWT ====================
    jwt_secret_key: str = "change-me-to-a-random-secret-key-at-least-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # ==================== Server ====================
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # ==================== Upload ====================
    upload_dir: str = "./data/uploads"
    max_upload_size: int = 20971520  # 20MB

    # ==================== RAG ====================
    chunk_size: int = 800
    chunk_overlap: int = 150
    retrieval_top_k: int = 5
    rerank_top_k: int = 5
    rerank_min_score: float = 0.3

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
