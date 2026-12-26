from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Enterprise Agentic Support"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database (either DATABASE_URL or POSTGRES_* fields; POSTGRES_HOST takes precedence in Docker)
    database_url: str = Field(
        default="",
        description="SQLAlchemy PostgreSQL connection string (psycopg v3).",
    )
    postgres_host: str = ""
    postgres_port: int = 5432
    postgres_db: str = "enterprise_support"
    postgres_user: str = "postgres"
    postgres_password: str = ""

    # LLM Provider (gemini or groq only — no OpenAI integration)
    llm_provider: Literal["gemini", "groq"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b"
    llm_timeout_seconds: float = 15.0

    # Embeddings (auto | gemini | local — no OpenAI integration)
    embedding_provider: Literal["auto", "gemini", "local"] = "auto"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 384

    # Security & JWT
    secret_key: str = "dev-only-change-me-secret-key"
    jwt_secret_key: str = "dev-only-change-me-jwt-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # CORS
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    )

    # Business Rules
    auto_refund_max_amount: float = 100.0
    refund_eligibility_days: int = 30
    duplicate_window_hours: int = 72
    simulated_execution_mode: bool = True

    # Payment Provider Integration Boundary (optional — leave empty if no live provider configured)
    payment_provider: str = ""
    payment_mode: Literal["none", "sandbox", "live"] = "none"
    payment_api_key: str = ""
    payment_webhook_secret: str = ""

    # Knowledge base upload directory & size limit
    upload_dir: str = str(PROJECT_ROOT / "backend" / "uploads")
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Seed defaults (never hardcode real secrets)
    demo_admin_email: str = "admin@supportmind.demo"
    demo_admin_password: str = ""
    demo_customer_email: str = "alice@example.com"
    demo_customer_password: str = ""

    @property
    def resolved_database_url(self) -> str:
        """Return a safe SQLAlchemy DSN, URL-encoding POSTGRES_PASSWORD when assembled."""
        if self.postgres_host.strip() and self.postgres_password:
            encoded_user = quote_plus(self.postgres_user.strip())
            encoded_password = quote_plus(self.postgres_password)
            db_name = quote_plus(self.postgres_db.strip())
            return (
                f"postgresql+psycopg://{encoded_user}:{encoded_password}"
                f"@{self.postgres_host.strip()}:{self.postgres_port}/{db_name}"
            )
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def active_llm_model(self) -> str:
        return self.gemini_model if self.llm_provider == "gemini" else self.groq_model

    @property
    def active_llm_configured(self) -> bool:
        if self.llm_provider == "gemini":
            return bool(self.gemini_api_key.strip())
        return bool(self.groq_api_key.strip())

    @property
    def resolved_embedding_provider(self) -> Literal["gemini", "local"]:
        if self.embedding_provider == "gemini":
            return "gemini"
        if self.embedding_provider == "local":
            return "local"
        return "gemini" if self.gemini_api_key.strip() else "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
