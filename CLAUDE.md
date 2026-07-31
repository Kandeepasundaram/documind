# CLAUDE.md

DocuMind is a RAG document Q&A app built on a cloneable GenAI scaffold (see [genai-template-main](https://github.com/Kandeepasundaram/genai-template-main)): FastAPI backend wired to Google Gemini (via LangChain) and a local ChromaDB vector store, paired with a React + Vite frontend.

Upload a PDF → it's chunked (fixed-size or recursive, configurable) → embedded via Gemini → stored in ChromaDB. Ask a question → top-k chunks retrieved → Gemini answers grounded in that context → answer + exact source quotes (with page numbers) returned.

For a fuller human-facing reference (feature list, user journey, full API examples), see `ks_docs/documind_dev_doc.html`.

## Where to add things

- New routes → `app/main.py`.
- New request/response shapes → `app/schemas.py` first, then wire into the route.
- New error types → subclass `APIException` in `app/errors.py`; raise from routes rather than letting raw exceptions escape (the global 500 handler intentionally swallows detail from anything unhandled).
- Runtime config → `app/config.py` (`Settings`, pydantic-settings, env-driven). Never hardcode a value that belongs in `.env`.
- Gemini access → `app/llm.py`'s `gemini_client` singleton: `.generate(prompt, temperature=...)`, `.get_embedder()` → `GoogleGenerativeAIEmbeddings` with `.embed_query(text)` / `.embed_documents(texts)`.
- Vector storage → `app/chromadb.py`'s `chroma_db` singleton: `.get_collection(name)` → `get_or_create_collection`.
- PDF parsing/chunking → `app/document_loader.py`'s `PDFLoader` (`fixed` or `recursive` strategy, configurable chunk size/overlap) producing `Chunk` objects.
- RAG orchestration → `app/rag.py`'s `RAGPipeline(collection_name)`: `.ingest_chunks(chunks)`, `.retrieve(query, top_k)`, `.generate_answer(query, chunks)`, `.ask(query, top_k, temperature)` (retrieve + generate combined).
- Frontend → `frontend/src/App.jsx` (layout/state), `frontend/src/components/` (`FileUpload`, `ChatBox`, `CitationPanel`), `frontend/src/api.js` (axios instance + error unwrapping).

## Response envelope convention

Success responses return their own Pydantic schema directly via `response_model=X` — see `/health`, `/upload`, `/ask`, `/collections`. They do **not** construct `ApiResponse`. `ApiResponse` (`app/schemas.py`) is built exclusively inside the two exception handlers in `main.py` to shape *error* payloads (`success: false`, `error`, `metadata: {code, environment}`). Don't wrap success payloads in it.

## Error handling convention

Raise `ValidationError` / `GeminiError` / `ChromaError` (or a new `APIException` subclass) from route code for anything expected-but-bad. `api_exception_handler` turns these into HTTP 400 + the envelope above. Anything unhandled becomes a generic HTTP 500 with no detail leaked to the client, logged server-side via `logger.error(..., exc_info=exc)`.

## CORS / port wiring

`settings.FRONTEND_PORT` drives `main.py`'s `CORSMiddleware(allow_origins=[f"http://localhost:{settings.FRONTEND_PORT}"])`. Change the frontend's port via `.env` / `docker-compose.yml`, not by editing `main.py` directly.

## Lint / format

- Backend: `ruff check .` / `ruff format .` (config in `pyproject.toml`).
- Frontend: `npm run lint` / `npm run format` inside `frontend/` (ESLint flat config + Prettier).
- Both: `pre-commit run --all-files` after `pre-commit install`.

**No test suite exists in this template.** Don't assume `pytest` or any test directory is present. If a project built from this template adds tests, update this file to reflect that at that point — don't claim it now.
