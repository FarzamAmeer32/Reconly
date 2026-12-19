"""Load application settings from environment variables."""

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings that can be changed without editing application code."""

    database_url: str = "postgresql+psycopg://reconly:reconly@localhost:5432/reconly"
    log_level: str = "INFO"
    jwt_secret_key: SecretStr = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-20b"
    groq_timeout_seconds: int = Field(default=60, ge=5, le=300)
    invoice_upload_dir: str = "uploads/invoices"

    model_config = SettingsConfigDict(
        env_prefix="RECONLY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
