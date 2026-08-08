from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Env-driven config — override with .env file."""

    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-flash-latest"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    CHROMA_PERSIST_DIR: str = "./chroma_data"
    FRONTEND_PORT: int = 5173

    CHUNKING_STRATEGY: str = "recursive"
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50

    SQLITE_DB_PATH: str = "./data/documind.db"

    SM2_INITIAL_EASE_FACTOR: float = 2.5
    SM2_MIN_EASE_FACTOR: float = 1.3

    MINDMAP_MAX_NODES_PER_MERGE: int = 8
    MINDMAP_GRAPH_TEMPERATURE: float = 0.3

    MINDCASTLE_ROOMS_COUNT: int = 5
    MINDCASTLE_SCAN_MAX_ITEMS: int = 12

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()
