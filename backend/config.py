"""
Vantage Configuration

Centralized settings management using Pydantic Settings.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment
    environment: Literal["development", "staging", "production"] = "development"

    # Anthropic
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"  # Claude Sonnet 4

    # OpenAI (for embeddings)
    openai_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"

    # API Server
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    # ChromaDB
    chroma_persist_dir: str = "./data/embeddings"
    chroma_collection_name: str = "case_studies"

    # Agent settings
    max_retries: int = 3
    agent_temperature: float = 0.7
    max_tokens: int = 4096

    # Human-in-the-loop thresholds
    confidence_threshold: float = 0.7  # Below this triggers human review
    high_impact_threshold: float = 1_000_000  # NPV above this triggers review

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
