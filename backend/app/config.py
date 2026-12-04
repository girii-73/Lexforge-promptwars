"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_ROOT / "data"


class Settings(BaseSettings):
    """Runtime configuration for the LexForge backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LexForge API"
    app_version: str = "0.1.0"

    # Server-side only; never serialized in responses or logs.
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-2.5-flash"

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    rate_limit_rpm: int = Field(default=30, ge=1, le=600)
    max_feature_chars: int = Field(default=4000, ge=100, le=20000)
    agent_timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    llm_token_budget: int = Field(default=16000, ge=500, le=200000)
    cache_max_size: int = Field(default=128, ge=1, le=2048)
    log_user_input: bool = False

    jurisdictions_config_path: Path = DATA_DIR / "jurisdictions.json"
    regulations_dir: Path = DATA_DIR / "regulations"
    presets_path: Path = DATA_DIR / "presets.json"

    @property
    def provider_mode(self) -> Literal["mock", "gemini"]:
        """Return active LLM provider mode without revealing credentials."""
        return "gemini" if self.gemini_api_key.strip() else "mock"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
