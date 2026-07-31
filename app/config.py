from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Env-driven config — override with .env file."""

    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-1.5-flash"
    EMBEDDING_MODEL: str = "text-embedding-004"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    CHROMA_PERSIST_DIR: str = "./chroma_data"
    FRONTEND_PORT: int = 5173

    CHUNKING_STRATEGY: str = "recursive"
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
