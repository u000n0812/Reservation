"""Application settings, loaded from the environment (never from committed secrets)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ESCAPEWATCH_", env_file=".env", extra="ignore"
    )

    host: str = "127.0.0.1"
    port: int = 8000
    database_url: str = "sqlite:///./escapewatch.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
