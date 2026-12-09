"""应用配置管理 — 基于 pydantic-settings 从 .env 加载"""

from pydantic_settings import BaseSettings
from functools import lru_cache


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
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    # ==================== Upload ====================
    upload_dir: str = "./data/uploads"
    max_upload_size: int = 20971520  # 20MB

    # ==================== RAG ====================
    chunk_size: int = 800
    chunk_overlap: int = 150
    retrieval_top_k: int = 8
    rerank_top_k: int = 8
    rerank_min_score: float = 0.3

    # ==================== Refusal / Evidence Gate ====================
    refusal_enabled: bool = True
    refusal_fail_closed: bool = True
    refusal_judge_max_tokens: int = 512
    refusal_max_evidence_chars: int = 12000
    refusal_answer: str = (
        "抱歉，现有知识库资料中缺少足够证据，无法可靠回答这个问题。"
        "你可以补充适用对象、年份或具体制度名称后再试。"
    )

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def llm_configured(self) -> bool:
        """排除空值和仓库示例占位符，供就绪检查与错误提示使用。"""
        values = (self.llm_base_url.strip(), self.llm_api_key.strip(), self.llm_model.strip())
        if not all(values) or not values[0].startswith(("http://", "https://")):
            return False
        return not any(value.casefold().startswith("your-") for value in values)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
