"""Typed application settings loaded from environment variables and .env files."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = PROJECT_ROOT / "backend"

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Application settings.

    Values are read from environment variables first, then from the root
    ``.env`` file, then from ``backend/.env`` if it exists.
    """

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "ApplyPilot AI"
    app_version: str = "0.1.0"
    environment: Environment = "development"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    log_level: LogLevel = "INFO"

    # CORS: comma-separated list of allowed origins
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database
    database_url: str = (
        "postgresql+psycopg://applypilot:applypilot@127.0.0.1:5432/applypilot"
    )

    # Redis
    redis_url: str = "redis://127.0.0.1:6379/0"

    # AI provider configuration (Phase 4 uses it for job matching)
    ai_provider: Literal["groq", "openai"] = "groq"
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    openai_model: str = "gpt-4o-mini"
    ai_request_timeout_seconds: int = Field(default=30, ge=1, le=120)
    ai_max_retries: int = Field(default=1, ge=0, le=3)

    # Private local resume storage (must be outside the frontend directory)
    resume_storage_dir: Path = PROJECT_ROOT / "storage" / "resumes"
    resume_max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=100 * 1024 * 1024)

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL connection URL.")
        return value

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must start with redis:// or rediss://.")
        return value

    @field_validator("resume_storage_dir")
    @classmethod
    def validate_resume_storage_dir(cls, value: Path) -> Path:
        resolved = value.expanduser().resolve()
        frontend_dir = (PROJECT_ROOT / "frontend").resolve()
        if resolved == frontend_dir or frontend_dir in resolved.parents:
            raise ValueError(
                "RESUME_STORAGE_DIR must be outside the frontend directory."
            )
        return resolved

    @property
    def cors_origin_list(self) -> list[str]:
        """Return configured CORS origins as a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def resume_max_upload_mb(self) -> float:
        return round(self.resume_max_upload_bytes / (1024 * 1024), 2)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()


def reset_settings_cache() -> None:
    """Clear the settings cache. Intended for tests."""
    get_settings.cache_clear()
