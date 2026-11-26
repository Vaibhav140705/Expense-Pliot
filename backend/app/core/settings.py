from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "ExpensePilot"
    app_version: str = "0.1.0"
    debug: bool = False
    environment: Literal["development", "test", "production"] = "development"

    api_v1_prefix: str = "/api/v1"

    database_url: str

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    @field_validator("debug", mode="before")
    @classmethod
    def validate_debug_value(cls, value: object) -> object:
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().casefold() in {
            "true", "false", "1", "0", "yes", "no", "on", "off"
        }:
            return value
        raise ValueError("DEBUG must be a boolean value: true/false, 1/0, yes/no, or on/off.")

    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int

    refresh_token_expire_days: int = 30
    refresh_cookie_name: str = "expensepilot_refresh"
    csrf_cookie_name: str = "expensepilot_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    auth_cookie_path: str = "/api/v1/auth"
    refresh_cookie_secure: bool | None = None
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    frontend_origins: list[str] = ["http://localhost:5173"]
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    web_concurrency: int = Field(default=1, ge=1, le=16)
    trusted_proxy_ips: str = "127.0.0.1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    docs_enabled: bool | None = None
    hsts_max_age_seconds: int = Field(default=31536000, ge=0)

    google_application_credentials: str | None = None
    max_receipt_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None
    redis_socket_timeout_seconds: float = Field(default=2.0, gt=0, le=10)
    rate_limit_enabled: bool | None = None
    auth_rate_limit: int = Field(default=10, ge=1, le=1000)
    upload_rate_limit: int = Field(default=10, ge=1, le=1000)
    ai_rate_limit: int = Field(default=30, ge=1, le=1000)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    receipt_storage_path: Path = BACKEND_DIR / "uploads" / "receipts"
    ocr_provider: Literal["tesseract", "google_vision"] = "tesseract"
    ocr_review_confidence_threshold: float = Field(default=0.70, ge=0, le=1)
    ai_provider: Literal["none", "openai", "groq"] = "none"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    ai_request_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    ai_review_confidence_threshold: int = Field(default=70, ge=0, le=100)
    recurrence_amount_tolerance_percent: float = Field(default=10.0, ge=0.1, le=50.0)

    @model_validator(mode="after")
    def validate_cookie_settings(self) -> "Settings":
        if self.docs_enabled is None:
            self.docs_enabled = self.environment != "production"
        if self.rate_limit_enabled is None:
            self.rate_limit_enabled = self.environment == "production"
        if self.refresh_cookie_secure is None:
            self.refresh_cookie_secure = self.environment == "production" or not self.debug
        if self.environment == "production":
            if self.debug:
                raise ValueError("DEBUG must be false in production.")
            if len(self.jwt_secret_key) < 32 or "replace-with" in self.jwt_secret_key.lower():
                raise ValueError("JWT_SECRET_KEY must be a unique secret of at least 32 characters in production.")
            if not self.database_url.startswith(("postgresql://", "postgresql+")):
                raise ValueError("Production DATABASE_URL must use PostgreSQL.")
            if not self.frontend_origins or any(origin == "*" or not origin.startswith("https://") for origin in self.frontend_origins):
                raise ValueError("Production FRONTEND_ORIGINS must contain explicit HTTPS origins.")
        if self.environment == "production" and not self.refresh_cookie_secure:
            raise ValueError("Refresh cookies must be Secure when DEBUG is false.")
        if self.cookie_samesite == "none" and not self.refresh_cookie_secure:
            raise ValueError("SameSite=None requires secure refresh cookies.")
        return self


settings = Settings()
