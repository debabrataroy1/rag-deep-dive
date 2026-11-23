from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    APP_NAME: str = "Medusa Agentic RAG"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    API_PREFIX: str = "/api/v1"

    MEDUSA_BASE_URL: str
    MEDUSA_PUBLISHABLE_KEY: str

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_CHAT_MODEL: str = "llama3.2:latest"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text:latest"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "medusa_products"
    EMBEDDING_DIMENSION: int = 768

    RAG_RETRIEVE_K: int = 10
    RAG_TOP_K: int = 5
    RAG_MIN_SCORE: float = 0.0

    AGENT_MAX_RETRIES: int = 1

    SQLITE_PATH: str = "./data/agentic_rag.db"
    CONVERSATION_HISTORY_LIMIT: int = 12

    SECURITY_ENABLED: bool = True
    API_KEYS: str = (
        "dev-anon:anonymous;"
        "dev-cust-a:customer:cust_A;"
        "dev-cust-b:customer:cust_B;"
        "dev-support:support;"
        "dev-admin:admin"
    )
    RATE_LIMIT_PER_MINUTE: int = 60
    MAX_QUERY_LENGTH: int = 2000

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
