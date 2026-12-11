"""Load application settings from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings that can be changed without editing application code."""

    database_url: str = "postgresql+psycopg://reconly:reconly@localhost:5432/reconly"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_prefix="RECONLY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
