import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.chromadb import chroma_db
from app.config import settings
from app.errors import APIException, ChromaError, GeminiError
from app.llm import gemini_client
from app.schemas import (
    ApiResponse,
    DocumentIn,
    DocumentResponse,
    HealthResponse,
    QueryRequest,
    QueryResponse,
    SourceDocument,
)

logger = logging.getLogger(__name__)

DOCUMENTS_COLLECTION = "documents"

app = FastAPI(title="GenAI Project Template", version="0.1.0", docs_url="/docs", openapi_url="/openapi.json")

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


@app.post("/documents", response_model=DocumentResponse)
async def add_document(doc: DocumentIn):
    """Example RAG endpoint: embed a document and store it in ChromaDB. Replace with your own domain logic."""
    try:
        embedding = gemini_client.get_embedder().embed_documents([doc.text])[0]
    except Exception as e:
        logger.error(f"Embedding failed for document {doc.id}: {e}")
        raise GeminiError(f"Failed to embed document: {e}") from e

    try:
        collection = chroma_db.get_collection(DOCUMENTS_COLLECTION)
        collection.add(
            ids=[doc.id],
            embeddings=[embedding],
            documents=[doc.text],
            metadatas=[doc.metadata] if doc.metadata else None,
        )
    except Exception as e:
        logger.error(f"Chroma add failed for document {doc.id}: {e}")
        raise ChromaError(f"Failed to store document: {e}") from e

    return DocumentResponse(id=doc.id, status="stored")


@app.post("/query", response_model=QueryResponse)
async def query_documents(req: QueryRequest):
    """Example RAG endpoint: retrieve relevant documents, generate a grounded answer. Replace with your own logic."""
    try:
        query_embedding = gemini_client.get_embedder().embed_query(req.question)
    except Exception as e:
        logger.error(f"Embedding failed for question: {e}")
        raise GeminiError(f"Failed to embed question: {e}") from e

    try:
        collection = chroma_db.get_collection(DOCUMENTS_COLLECTION)
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=req.top_k,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        logger.error(f"Chroma query failed: {e}")
        raise ChromaError(f"Failed to query documents: {e}") from e

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    sources = [
        SourceDocument(id=doc_id, text=text, metadata=meta, distance=dist)
        for doc_id, text, meta, dist in zip(ids, documents, metadatas, distances, strict=True)
    ]

    context = "\n\n".join(f"- {s.text}" for s in sources) if sources else "No relevant documents found."
    prompt = (
        "Answer the question using only the context below. "
        "If the context doesn't contain the answer, say you don't know.\n\n"
        f"Context:\n{context}\n\nQuestion: {req.question}\nAnswer:"
    )

    try:
        answer = gemini_client.generate(prompt)
    except Exception as e:
        logger.error(f"Generation failed: {e}")
        raise GeminiError(f"Failed to generate answer: {e}") from e

    return QueryResponse(answer=answer, sources=sources)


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
