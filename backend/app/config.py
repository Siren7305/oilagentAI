from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OIL_", env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///./oil_agent.db"
    log_level: str = "INFO"
    eia_api_key: str | None = None
    eia_start_date: str = "2010-01-01"
    http_timeout_seconds: float = 30.0
    internal_api_token: str = "development-only-token"
    n8n_replay_webhook_url: str | None = None
    # ``n8n_chat_webhook_url`` remains the backward-compatible Gemini route.
    # New installs use one explicit webhook per AI provider so the selected
    # model can be proven from the n8n execution that produced the answer.
    n8n_chat_webhook_url: str | None = None
    n8n_gemini_chat_webhook_url: str | None = None
    n8n_openai_chat_webhook_url: str | None = None
    n8n_groq_chat_webhook_url: str | None = None
    n8n_webhook_token: str | None = None
    # The n8n Public API is used only for rotating/testing AI credentials from
    # the application UI. SecretStr keeps the API key masked in Settings
    # repr/debug output.
    n8n_api_url: str | None = None
    n8n_api_key: SecretStr | None = None
    gemini_credential_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    gemini_model_name: str = Field(
        default="models/gemini-3.6-flash",
        pattern=r"^models/[A-Za-z0-9._-]+$",
    )
    openai_credential_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    openai_model_name: str = Field(
        default="gpt-4.1-mini",
        pattern=r"^[A-Za-z0-9._-]+$",
    )
    groq_credential_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    groq_model_name: str = Field(
        default="openai/gpt-oss-120b",
        pattern=r"^[A-Za-z0-9._/-]+$",
    )
    basic_auth_user: str | None = None
    basic_auth_password: str | None = None
    chat_rate_limit_per_minute: int = Field(default=10, ge=1, le=120)
    chat_timeout_seconds: float = Field(default=25.0, ge=1, le=60)
    static_dir: str | None = None
    workbench_max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    workbench_max_rows: int = Field(default=50_000, ge=100, le=250_000)

    @model_validator(mode="after")
    def reject_insecure_production_defaults(self) -> "Settings":
        if self.environment.lower() == "production":
            if self.internal_api_token == "development-only-token" or len(self.internal_api_token) < 24:
                raise ValueError("OIL_INTERNAL_API_TOKEN must be a random value of at least 24 characters")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production requires a dedicated PostgreSQL OIL_DATABASE_URL")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
