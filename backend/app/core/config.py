"""Application configuration with environment variable support."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    app_name: str = "ChatForge"
    app_version: str = "1.0.0"
    debug: bool = False

    # Database
    database_url: str = "sqlite+aiosqlite:///./chatforge.db"

    # JWT Auth
    jwt_secret: str = "chatforge-dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 72

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl: int = 3600

    # Rate Limiting
    rate_limit: str = "60/minute"

    # LLM Provider API Keys
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    mistral_api_key: Optional[str] = None
    ollama_base_url: str = "http://localhost:11434"

    # Default Models
    default_openai_model: str = "gpt-4o"
    default_anthropic_model: str = "claude-sonnet-4-20250514"
    default_google_model: str = "gemini-1.5-pro"
    default_mistral_model: str = "mistral-large-latest"
    default_ollama_model: str = "llama3"

    # Limits
    max_tokens_default: int = 4096
    max_conversation_messages: int = 200
    max_concurrent_comparisons: int = 5

    # Streaming
    stream_chunk_size: int = 50

    model_config = {"env_prefix": "CHATFORGE_", "env_file": ".env"}


settings = Settings()
