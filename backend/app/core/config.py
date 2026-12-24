from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Environment-based application settings."""

    app_name: str = "ResumeForge AI"
    app_version: str = "1.1.0"
    environment: str = "development"
    debug: bool = False
    database_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'resumeforge.db'}"
    jwt_secret: str = "development-only-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_request_body_bytes: int = 1_048_576
    max_resume_upload_bytes: int = 5_242_880
    rate_limit_per_minute: int = 5
    llm_provider: str = "groq"
    llm_model: str = "openai/gpt-oss-20b"
    ollama_base_url: str = "http://localhost:11434"
    llm_temperature: float = 0.2
    llm_context_window: int = 4096
    llm_timeout: float = 180.0
    llm_connect_timeout: float = 10.0
    llm_max_output_tokens: int = 2048
    llm_max_retries: int = 2
    llm_max_concurrent_requests: int = 1
    llm_keep_alive: str = "10m"
    groq_api_key: SecretStr | None = None
    groq_base_url: str | None = None
    groq_requests_per_minute: int = 100
    groq_tokens_per_minute: int = 8000
    groq_requests_per_day: int = 100
    groq_tokens_per_day: int = 200000
    generation_max_revisions: int = 2
    generation_llm_call_budget: int = 12
    generation_deadline_seconds: float = 900
    generation_max_outstanding_jobs: int = 3
    mcp_enabled: bool = True
    mcp_timeout_seconds: float = 30.0
    mcp_max_output_bytes: int = 10 * 1024 * 1024
    rag_enabled: bool = False
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
    chroma_persist_directory: str = "data/chroma"
    chroma_collection_name: str = "resume_knowledge"
    rag_top_k: int = 3
    rag_relevance_threshold: float = 0.0
    rag_context_budget: int = 500
    rag_chunk_size: int = 220
    rag_chunk_overlap: int = 30
    prometheus_url: str = "http://127.0.0.1:9090"

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.llm_provider not in {"ollama", "groq", "mock"}:
            raise ValueError("LLM_PROVIDER must be 'ollama', 'groq', or 'mock'")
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
        if not 0 <= self.generation_max_revisions <= 2:
            raise ValueError("GENERATION_MAX_REVISIONS must be between 0 and 2")
        if not 4 <= self.generation_llm_call_budget <= 30:
            raise ValueError("GENERATION_LLM_CALL_BUDGET must be between 4 and 30")
        if not 30 <= self.generation_deadline_seconds <= 3600:
            raise ValueError("GENERATION_DEADLINE_SECONDS must be between 30 and 3600")
        if not 1 <= self.generation_max_outstanding_jobs <= 20:
            raise ValueError("GENERATION_MAX_OUTSTANDING_JOBS must be between 1 and 20")
        if not 1 <= self.rag_top_k <= 20:
            raise ValueError("RAG_TOP_K must be between 1 and 20")
        if not 0 <= self.rag_relevance_threshold <= 1:
            raise ValueError("RAG_RELEVANCE_THRESHOLD must be between 0 and 1")
        if not 100 <= self.rag_context_budget <= 2000:
            raise ValueError("RAG_CONTEXT_BUDGET must be between 100 and 2000")
        if not 100 <= self.rag_chunk_size <= 500:
            raise ValueError("RAG_CHUNK_SIZE must be between 100 and 500")
        if not 0 <= self.rag_chunk_overlap < self.rag_chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be valid")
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
