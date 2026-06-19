from pydantic import BaseModel, Field
from typing import Optional, List, Any


class ApiResponse(BaseModel):
    """Standard API response wrapper."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    metadata: Optional[dict] = None


class HealthResponse(BaseModel):
    status: str
    version: str = "0.1.0"
    environment: str


class ChunkMetadata(BaseModel):
    """Metadata for a chunk."""
    text: str
    source: str
    page: int
    chunk_id: str
    start_idx: int = 0
    end_idx: int = 0


class DocumentChunk(BaseModel):
    """A single chunk from a document."""
    id: str
    text: str
    source: str
    page: int
    metadata: Optional[dict] = None


class UploadRequest(BaseModel):
    """PDF upload request."""
    collection_name: str = Field(..., min_length=1, max_length=100)
    chunking_strategy: Optional[str] = "recursive"
    chunk_size: Optional[int] = 512
    chunk_overlap: Optional[int] = 50


class UploadResponse(BaseModel):
    """Upload response."""
    collection: str
    chunks: int
    documents: List[str]
    total_tokens: int


class AskRequest(BaseModel):
    """Ask endpoint request."""
    query: str = Field(..., min_length=1, max_length=1000)
    collection_name: str = Field(..., min_length=1, max_length=100)
    top_k: int = Field(default=3, ge=1, le=10)
    temperature: float = Field(default=0.7, ge=0.0, le=1.0)


class CitedChunk(BaseModel):
    """A chunk cited in the answer."""
    text: str
    source: str
    page: int
    chunk_id: str


class AskResponse(BaseModel):
    """Ask endpoint response."""
    answer: str
    cited_chunks: List[CitedChunk]
    retrieval_time_ms: float
    generation_time_ms: float


class CollectionsResponse(BaseModel):
    """List collections response."""
    collections: List[str]
