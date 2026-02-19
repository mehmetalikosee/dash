from __future__ import annotations

import enum

from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, enum.Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Environment = Environment.DEVELOPMENT
    log_level: str = "INFO"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    # LangSmith
    langsmith_api_key: str = ""
    langsmith_project: str = "ecommerce-ai-agent"
    langsmith_tracing: bool = True

    # Database (SQLite for local dev, PostgreSQL for production)
    database_url: str = "sqlite+aiosqlite:///./data/orders.db"
    postgres_dsn: str = "postgresql+asyncpg://dash_user:dash_secret@localhost:5432/dash_db"
    postgres_dsn_sync: str = "postgresql+psycopg://dash_user:dash_secret@localhost:5432/dash_db"

    # ChromaDB (local persistent by default, HTTP client for production)
    chroma_mode: str = "local"  # "local" or "http"
    chroma_persist_dir: str = "./data/chromadb"
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    chroma_collection: str = "ecommerce_policies"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8080
    api_key: str = ""

    @property
    def is_production(self) -> bool:
        return self.app_env == Environment.PRODUCTION


settings = Settings()
