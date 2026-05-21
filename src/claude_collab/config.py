"""Runtime configuration, loaded from environment variables (prefix ``CLAUDE_COLLAB_``)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CLAUDE_COLLAB_",
        env_file=".env",
        extra="ignore",
    )

    # SQLAlchemy URL. SQLite by default so the tool runs with zero setup.
    database_url: str = "sqlite:///./claude_collab.db"

    # `claude-collab serve` binding.
    host: str = "0.0.0.0"
    port: int = 8000

    # A member counts as "active" if seen within this window (minutes).
    presence_ttl_min: int = 15

    # Default claim lifetime (minutes) when a caller omits ttl_minutes.
    default_claim_ttl_min: int = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()
