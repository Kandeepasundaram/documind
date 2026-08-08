import logging
import os
import tempfile

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.chromadb import chroma_db
from app.config import settings
from app.document_loader import PDFLoader
from app.errors import APIException, ChromaError, NotFoundError, ValidationError
from app.mindcastle import MindCastleService, migrate_legacy_mindcastle_palace, review_flashcard
from app.mindmap import MindmapService
from app.rag import RAGPipeline
from app.schemas import (
    ApiResponse,
    AskRequest,
    AskResponse,
    CitedChunk,
    CollectionsResponse,
    DueFlashcardsResponse,
    Flashcard,
    HealthResponse,
    MindCastleResolveResponse,
    MindCastleResponse,
    MindCastleScanRequest,
    MindCastleScanResponse,
    MindmapEdge,
    MindmapGrowRequest,
    MindmapGrowResponse,
    MindmapNode,
    MindmapResponse,
    ResolveExistingRoomRequest,
    ResolveNewRoomRequest,
    ReviewFlashcardRequest,
    ReviewFlashcardResponse,
    UploadResponse,
)

logger = logging.getLogger(__name__)

app = FastAPI(title="DocuMind — RAG Document Q&A", version="0.1.0", docs_url="/docs", openapi_url="/openapi.json")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[f"http://localhost:{settings.FRONTEND_PORT}"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    migrate_legacy_mindcastle_palace()


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(status="healthy", environment=settings.ENVIRONMENT)


@app.post("/upload", response_model=UploadResponse)
async def upload(
    file: UploadFile = File(...),
    collection_name: str = Form(default="documents"),
    chunking_strategy: str = Form(default=settings.CHUNKING_STRATEGY),
    chunk_size: int = Form(default=settings.CHUNK_SIZE),
    chunk_overlap: int = Form(default=settings.CHUNK_OVERLAP),
):
    """Upload a PDF and ingest it into ChromaDB."""
    if not file.filename or not file.filename.endswith(".pdf"):
        raise ValidationError("Only PDF files are supported.")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(await file.read())
            tmp_path = tmp.name

        loader = PDFLoader(chunk_size=chunk_size, chunk_overlap=chunk_overlap, strategy=chunking_strategy)
        chunks = loader.load_pdf(tmp_path)

        if not chunks:
            raise ValidationError("No text could be extracted from the PDF.")

        for chunk in chunks:
            chunk.source = file.filename

        result = RAGPipeline(collection_name).ingest_chunks(chunks)
        total_tokens = sum(len(c.text.split()) for c in chunks)

        return UploadResponse(
            collection=collection_name,
            chunks=result["chunks"],
            documents=result["documents"],
            total_tokens=total_tokens,
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    """Ask a question over uploaded documents."""
    result = RAGPipeline(req.collection_name).ask(query=req.query, top_k=req.top_k, temperature=req.temperature)

    return AskResponse(
        answer=result["answer"],
        cited_chunks=[CitedChunk(**c) for c in result["cited_chunks"]],
        retrieval_time_ms=result["retrieval_time_ms"],
        generation_time_ms=result["generation_time_ms"],
    )


@app.get("/collections", response_model=CollectionsResponse)
async def list_collections():
    """List all available document collections."""
    try:
        names = [c.name for c in chroma_db.get_client().list_collections()]
    except Exception as e:
        logger.error(f"Collections error: {e}")
        raise ChromaError(f"Failed to list collections: {e}") from e

    return CollectionsResponse(collections=names)


@app.get("/mindmap/{collection_name}", response_model=MindmapResponse)
async def get_mindmap(collection_name: str):
    """Get the concept mindmap for a collection, generating it from the document on first access."""
    service = MindmapService(collection_name)
    graph = service.get_graph() if service.has_graph() else service.generate_from_document()

    return MindmapResponse(
        collection=collection_name,
        nodes=[MindmapNode(**n) for n in graph["nodes"]],
        edges=[MindmapEdge(**e) for e in graph["edges"]],
        node_count=len(graph["nodes"]),
        edge_count=len(graph["edges"]),
    )


@app.post("/mindmap/grow", response_model=MindmapGrowResponse)
async def grow_mindmap(req: MindmapGrowRequest):
    """Merge concepts from a question/answer pair into the collection's mindmap."""
    service = MindmapService(req.collection_name)
    delta = service.merge_from_qa(req.query, req.answer)
    graph = service.get_graph()

    return MindmapGrowResponse(
        collection=req.collection_name,
        new_nodes=[MindmapNode(**n) for n in delta["new_nodes"]],
        new_edges=[MindmapEdge(**e) for e in delta["new_edges"]],
        node_count=len(graph["nodes"]),
        edge_count=len(graph["edges"]),
    )


@app.post("/mindcastle/{collection_name}/generate", response_model=MindCastleResponse)
async def generate_mindcastle(collection_name: str):
    """Generate (or regenerate) the memory-palace narrative and its flashcards for a collection."""
    service = MindCastleService(collection_name)
    palace = service.generate_palace()
    return MindCastleResponse(**palace)


@app.post("/mindcastle/{collection_name}/scan", response_model=MindCastleScanResponse)
async def scan_mindcastle(collection_name: str, req: MindCastleScanRequest):
    """Scan a newly-uploaded document's chunks and place facts into the collection's existing mind-castle
    rooms; facts that don't fit any existing room are returned unplaced for the user to resolve."""
    service = MindCastleService(collection_name)
    result = service.scan_and_place(req.source_documents)
    return MindCastleScanResponse(**result)


@app.post("/mindcastle/{collection_name}/resolve/existing-room", response_model=MindCastleResolveResponse)
async def resolve_to_existing_room(collection_name: str, req: ResolveExistingRoomRequest):
    """Add a user-confirmed unplaced item into an existing room."""
    service = MindCastleService(collection_name)
    result = service.add_to_existing_room(req.room_id, req.label, req.fact, req.image_association)
    return MindCastleResolveResponse(**result)


@app.post("/mindcastle/{collection_name}/resolve/new-room", response_model=MindCastleResolveResponse)
async def resolve_to_new_room(collection_name: str, req: ResolveNewRoomRequest):
    """Add a user-confirmed unplaced item into a brand-new room created on the spot."""
    service = MindCastleService(collection_name)
    result = service.add_to_new_room(req.name, req.description, req.label, req.fact, req.image_association)
    return MindCastleResolveResponse(**result)


@app.get("/mindcastle/{collection_name}", response_model=MindCastleResponse)
async def get_mindcastle(collection_name: str):
    """Get the previously generated memory palace for a collection."""
    service = MindCastleService(collection_name)
    palace = service.get_palace()
    if not palace:
        raise NotFoundError(f"No mind castle generated yet for collection '{collection_name}'")
    return MindCastleResponse(**palace)


@app.get("/mindcastle/{collection_name}/due", response_model=DueFlashcardsResponse)
async def get_due_flashcards(collection_name: str, limit: int = 20):
    """Get flashcards due for review in a collection."""
    service = MindCastleService(collection_name)
    due = service.get_due_flashcards(limit=limit)
    return DueFlashcardsResponse(collection=collection_name, due=[Flashcard(**c) for c in due], count=len(due))


@app.post("/mindcastle/flashcards/{flashcard_id}/review", response_model=ReviewFlashcardResponse)
async def review_flashcard_route(flashcard_id: int, req: ReviewFlashcardRequest):
    """Record a spaced-repetition review for a flashcard and get its next due date."""
    card = review_flashcard(flashcard_id, req.quality)
    return ReviewFlashcardResponse(flashcard=Flashcard(**card), next_due_date=card["due_date"])


@app.exception_handler(APIException)
async def api_exception_handler(request: Request, exc: APIException):
    logger.error(f"API error [{exc.code}]: {exc.message}")
    return JSONResponse(
        status_code=400,
        content=ApiResponse(
            success=False, error=exc.message, metadata={"environment": settings.ENVIRONMENT, "code": exc.code}
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content=ApiResponse(
            success=False, error="Internal server error", metadata={"environment": settings.ENVIRONMENT}
        ).model_dump(),
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
