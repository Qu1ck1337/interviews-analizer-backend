from __future__ import annotations

from functools import lru_cache
from typing import Literal, Optional

from pydantic import AnyHttpUrl, Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="allow")

    # Application
    app_name: str = "Tech Interview Analyzer API"
    api_version: str = "1.0.0"
    api_prefix: str = "/v1"
    docs_url: str | None = "/docs"
    redoc_url: str | None = "/redoc"
    openapi_url: str = "/openapi.json"
    site_base_url: AnyHttpUrl = "http://localhost:5173"

    # Security / auth
    jwt_secret_key: str = Field(default="change-me-now-please", min_length=16)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7
    cookie_domain: str | None = None
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    use_cookie_auth: bool = True

    # Database / cache
    database_url: PostgresDsn = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/interview_analyzer"
    )
    database_schema: str | None = None
    redis_url: str = "redis://localhost:6379/0"

    # Message broker (Celery)
    broker_url: str = "amqp://guest:guest@localhost:5672/"  # RabbitMQ default
    result_backend: str = "redis://localhost:6379/1"

    # Storage (S3-compatible)
    storage_bucket: str = "interviews"
    storage_region: str | None = None
    storage_endpoint_url: Optional[AnyHttpUrl] = None
    storage_access_key: str | None = None
    storage_secret_key: str | None = None
    storage_use_path_style: bool = False
    presign_ttl_seconds: int = 15 * 60
    uploads_max_size_mb: int = 4096
    multipart_min_part_size_mb: int = 5

    # Feature toggles / providers
    llm_provider: str = "stub"
    llm_model_default: str = "gemini-1.5-pro"
    enable_local_llm: bool = False

    # External API integration (Stack Exchange)
    external_api_timeout_sec: float = 5.0
    external_api_retry_attempts: int = 3
    external_api_rate_limit_per_min: int = 30
    stackexchange_api_base_url: AnyHttpUrl = "https://api.stackexchange.com/2.3"
    stackexchange_site: str = "stackoverflow"
    stackexchange_api_key: str | None = None

    # SSE / progress settings
    sse_keepalive_interval_sec: int = 15

    # CORS
    cors_allow_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: list[str] = Field(default_factory=lambda: ["*"])

    # Misc
    log_level: str = "INFO"
    environment: Literal["development", "staging", "production", "test"] = "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
