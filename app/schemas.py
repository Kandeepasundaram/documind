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


class DocumentIn(BaseModel):
    id: str
    text: str
    metadata: dict | None = None


class DocumentResponse(BaseModel):
    id: str
    status: str = "stored"


class QueryRequest(BaseModel):
    question: str
    top_k: int = Field(default=3, ge=1, le=20)


class SourceDocument(BaseModel):
    id: str
    text: str
    metadata: dict | None = None
    distance: float | None = None


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceDocument]
