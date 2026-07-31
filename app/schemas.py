from typing import Any

from pydantic import BaseModel, Field


class ApiResponse(BaseModel):
    """Standard API response wrapper."""

    success: bool
    data: Any | None = None
    error: str | None = None
    metadata: dict | None = None


class HealthResponse(BaseModel):
    status: str
    version: str = "0.1.0"
    environment: str


class UploadResponse(BaseModel):
    collection: str
    chunks: int
    documents: list[str]
    total_tokens: int


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    collection_name: str = Field(..., min_length=1, max_length=100)
    top_k: int = Field(default=3, ge=1, le=10)
    temperature: float = Field(default=0.7, ge=0.0, le=1.0)


class CitedChunk(BaseModel):
    text: str
    source: str
    page: int
    chunk_id: str


class AskResponse(BaseModel):
    answer: str
    cited_chunks: list[CitedChunk]
    retrieval_time_ms: float
    generation_time_ms: float


class CollectionsResponse(BaseModel):
    collections: list[str]
