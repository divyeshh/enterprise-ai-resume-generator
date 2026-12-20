from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Environment-based application settings."""

    app_name: str = "ResumeForge AI"
    app_version: str = "0.4.0"
    environment: str = "development"
    debug: bool = False
    database_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'resumeforge.db'}"
    jwt_secret: str = "development-only-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    max_request_body_bytes: int = 1_048_576
    rate_limit_per_minute: int = 5
    llm_provider: str = "ollama"
    llm_model: str = "qwen2.5:7b"
    ollama_base_url: str = "http://localhost:11434"
    llm_temperature: float = 0.2
    llm_context_window: int = 4096
    llm_timeout: float = 180.0
    llm_connect_timeout: float = 10.0
    llm_max_output_tokens: int = 1024
    llm_max_retries: int = 2
    llm_max_concurrent_requests: int = 1
    llm_keep_alive: str = "10m"

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.llm_provider not in {"ollama", "mock"}:
            raise ValueError("LLM_PROVIDER must be 'ollama' or 'mock'")
        if self.llm_temperature < 0 or self.llm_temperature > 2:
            raise ValueError("LLM_TEMPERATURE must be between 0 and 2")
        if self.llm_context_window < 512:
            raise ValueError("LLM_CONTEXT_WINDOW must be at least 512")
        if self.llm_timeout <= 0 or self.llm_connect_timeout <= 0:
            raise ValueError("LLM timeout values must be positive")
        if not 1 <= self.llm_max_retries <= 5:
            raise ValueError("LLM_MAX_RETRIES must be between 1 and 5")
        if self.llm_max_concurrent_requests < 1:
            raise ValueError("LLM_MAX_CONCURRENT_REQUESTS must be at least 1")
        if not 128 <= self.llm_max_output_tokens <= 8192:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be between 128 and 8192")
        if self.environment.lower() in {"production", "prod"}:
            if self.jwt_secret == "development-only-change-before-production":
                raise ValueError("JWT_SECRET must be changed in production")
            if len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must contain at least 32 characters")
        return self

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance."""

    return Settings()
