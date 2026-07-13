import os
import tempfile
import logging
from fastapi import FastAPI, Request, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.schemas import (
    ApiResponse, HealthResponse,
    AskRequest, AskResponse,
    UploadResponse, CollectionsResponse,
    CitedChunk,
)
from app.document_loader import PDFLoader
from app.rag import RAGPipeline
from app.chromadb import chroma_db
from app.errors import APIException, ValidationError

logger = logging.getLogger(__name__)

app = FastAPI(
    title="DocuMind — RAG Document Q&A",
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="healthy",
        environment=settings.ENVIRONMENT,
    )


@app.post("/upload")
async def upload(
    file: UploadFile = File(...),
    collection_name: str = Form(default="documents"),
    chunking_strategy: str = Form(default=settings.CHUNKING_STRATEGY),
    chunk_size: int = Form(default=settings.CHUNK_SIZE),
    chunk_overlap: int = Form(default=settings.CHUNK_OVERLAP),
):
    """Upload a PDF and ingest it into ChromaDB."""
    if not file.filename or not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        loader = PDFLoader(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            strategy=chunking_strategy,
        )
        chunks = loader.load_pdf(tmp_path)

        if not chunks:
            raise ValidationError("No text could be extracted from the PDF.")

        for chunk in chunks:
            chunk.source = file.filename

        pipeline = RAGPipeline(collection_name)
        result = pipeline.ingest_chunks(chunks)

        total_tokens = sum(len(c.text.split()) for c in chunks)

        return ApiResponse(
            success=True,
            data=UploadResponse(
                collection=collection_name,
                chunks=result["chunks"],
                documents=result["documents"],
                total_tokens=total_tokens,
            ).model_dump(),
            metadata={
                "chunking_strategy": chunking_strategy,
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
            },
        )

    except (APIException, HTTPException):
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/ask")
async def ask(req: AskRequest):
    """Ask a question over uploaded documents."""
    try:
        pipeline = RAGPipeline(req.collection_name)

        result = pipeline.ask(
            query=req.query,
            top_k=req.top_k,
            temperature=req.temperature,
        )

        return ApiResponse(
            success=True,
            data=AskResponse(
                answer=result["answer"],
                cited_chunks=[CitedChunk(**c) for c in result["cited_chunks"]],
                retrieval_time_ms=result["retrieval_time_ms"],
                generation_time_ms=result["generation_time_ms"],
            ).model_dump(),
        )

    except APIException as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Ask error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/collections")
async def list_collections():
    """List all available document collections."""
    try:
        collections = chroma_db.get_client().list_collections()
        names = [c.name for c in collections]
        return ApiResponse(
            success=True,
            data=CollectionsResponse(collections=names).model_dump(),
        )
    except Exception as e:
        logger.error(f"Collections error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.exception_handler(APIException)
async def api_exception_handler(request: Request, exc: APIException):
    return JSONResponse(
        status_code=400,
        content=ApiResponse(success=False, error=exc.message).model_dump(),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content=ApiResponse(
            success=False,
            error=str(exc),
            metadata={"environment": settings.ENVIRONMENT},
        ).model_dump(),
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
