import logging
import os
import tempfile

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.chromadb import chroma_db
from app.config import settings
from app.document_loader import PDFLoader
from app.errors import APIException, ChromaError, ValidationError
from app.rag import RAGPipeline
from app.schemas import (
    ApiResponse,
    AskRequest,
    AskResponse,
    CitedChunk,
    CollectionsResponse,
    HealthResponse,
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
