"""Load runtime settings from environment variables and the project .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repository root is three parents up.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Values that change between machines stay outside the source code."""

    app_name: str = "TrustDesk"
    app_env: str = "development"
    database_url: str = ""
    demo_api_token: str = ""
    llm_provider: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"
    embedding_dimensions: int = 768
    ollama_timeout_seconds: float = 30.0
    chroma_persist_dir: str = str(PROJECT_ROOT / "chroma_db")
    chroma_collection_name: str = "trustdesk_knowledge"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return one shared Settings object for the process."""
    return Settings()
