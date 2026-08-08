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


class MindmapNode(BaseModel):
    id: str
    label: str
    type: str
    source: str


class MindmapEdge(BaseModel):
    source: str
    target: str
    relation: str


class MindmapResponse(BaseModel):
    collection: str
    nodes: list[MindmapNode]
    edges: list[MindmapEdge]
    node_count: int
    edge_count: int


class MindmapGrowRequest(BaseModel):
    collection_name: str = Field(..., min_length=1, max_length=100)
    query: str = Field(..., min_length=1, max_length=1000)
    answer: str = Field(..., min_length=1)


class MindmapGrowResponse(BaseModel):
    collection: str
    new_nodes: list[MindmapNode]
    new_edges: list[MindmapEdge]
    node_count: int
    edge_count: int


class Locus(BaseModel):
    locus_id: str
    label: str
    fact: str
    image_association: str


class Room(BaseModel):
    room_id: str
    name: str
    description: str
    loci: list[Locus]


class MindCastleResponse(BaseModel):
    collection: str
    rooms: list[Room]
    generated_at: str


class UnplacedItem(BaseModel):
    label: str
    fact: str
    image_association: str
    suggested_room_name: str
    suggested_room_description: str


class MindCastleScanRequest(BaseModel):
    source_documents: list[str] = Field(..., min_length=1)


class MindCastleScanResponse(BaseModel):
    collection: str
    rooms: list[Room]
    placed_count: int
    unplaced: list[UnplacedItem]
    generated_at: str


class ResolveExistingRoomRequest(BaseModel):
    room_id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=200)
    fact: str = Field(..., min_length=1)
    image_association: str = ""


class ResolveNewRoomRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    label: str = Field(..., min_length=1, max_length=200)
    fact: str = Field(..., min_length=1)
    image_association: str = ""


class MindCastleResolveResponse(BaseModel):
    collection: str
    room: Room
    locus: Locus


class Flashcard(BaseModel):
    id: int
    collection_name: str
    room_id: str
    locus_id: str
    question: str
    answer: str
    ease_factor: float
    interval_days: int
    repetitions: int
    due_date: str
    last_reviewed_at: str | None


class DueFlashcardsResponse(BaseModel):
    collection: str
    due: list[Flashcard]
    count: int


class ReviewFlashcardRequest(BaseModel):
    quality: int = Field(..., ge=0, le=5)


class ReviewFlashcardResponse(BaseModel):
    flashcard: Flashcard
    next_due_date: str
