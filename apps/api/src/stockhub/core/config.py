from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STOCKHUB_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "StockHub AI API"
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://stockhub:stockhub_dev@localhost:5432/stockhub"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: SecretStr = Field(
        default=SecretStr("development-only-secret-change-me-now"),
        min_length=32,
    )
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_minutes: int = Field(default=10, ge=2, le=30)
    refresh_token_days: int = Field(default=14, ge=1, le=90)
    cookie_secure: bool = False
    cookie_domain: str | None = None
    allowed_origins: list[str] = ["http://localhost:3000"]
    log_level: str = "INFO"
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-5.6-terra"
    openai_transcription_model: str = "gpt-4o-transcribe"
    openai_timeout_seconds: int = Field(default=30, ge=5, le=120)
    ai_agent_timeout_seconds: float = Field(default=5.0, ge=0.5, le=30)
    ai_provider: Literal["auto", "openai", "ollama", "verified"] = "auto"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:0.6b"
    ollama_timeout_seconds: int = Field(default=45, ge=10, le=300)
    notification_email_enabled: bool = False
    notification_approval_email: str | None = None
    public_web_url: str = "http://localhost:3000"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: str = "no-reply@stockhub.example.com"
    smtp_use_tls: bool = True
    smtp_timeout_seconds: int = Field(default=20, ge=5, le=120)
    approval_token_minutes: int = Field(default=60, ge=5, le=1440)
    notification_max_attempts: int = Field(default=5, ge=1, le=20)
    low_stock_threshold: Decimal = Field(default=Decimal("10"), ge=0)

    @field_validator("allowed_origins")
    @classmethod
    def reject_wildcard_origins(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("credentialed CORS cannot use a wildcard origin")
        return value

    def validate_production(self) -> None:
        if self.environment == "production":
            if not self.cookie_secure:
                raise ValueError("production cookies must be secure")
            if "development-only" in self.jwt_secret.get_secret_value():
                raise ValueError("production JWT secret must be replaced")
            if self.notification_email_enabled:
                if not self.public_web_url.startswith("https://"):
                    raise ValueError("production notification links must use HTTPS")
                if not self.smtp_host or not self.notification_approval_email:
                    raise ValueError("production email notifications require SMTP and a recipient")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_production()
    return settings
