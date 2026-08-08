# DocuMind — RAG Document Q&A

**Retrieval-Augmented Generation (RAG) for documents. Upload a PDF, ask questions, get answers with citations.**

DocuMind demonstrates core AI Architect competencies: embeddings, vector search, prompt chaining, and source attribution in LLM responses. Built on a [reusable GenAI scaffold](https://github.com/Kandeepasundaram/genai-template-main) (FastAPI + Gemini + ChromaDB + React/Vite).

## What It Does

1. **Upload** → Parse PDF into chunks (configurable strategy)
2. **Embed** → Convert chunks to vectors via local MiniLM (ONNX, bundled with ChromaDB — no API quota)
3. **Store** → Persist in ChromaDB for semantic search
4. **Query** → User asks a question
5. **Retrieve** → Find top-k relevant chunks
6. **Generate** → Feed chunks to Gemini with context
7. **Cite** → Return answer + exact source quotes + page numbers

**Example:**
```
Q: "What are the main benefits of RAG?"
A: "RAG improves LLM accuracy by grounding responses in real documents...
    (Page 3, chunk from 'RAG Architecture Overview')"
```

## Tech Stack

| Layer | Technology | Details |
|-------|-----------|---------|
| **Backend** | Python 3.11 | FastAPI, Pydantic |
| **LLM** | Gemini 1.5 Flash | Answer generation (free tier) |
| **Embeddings** | MiniLM (ONNX, local) | Bundled with ChromaDB, no API quota |
| **Vector DB** | ChromaDB | Local persistent storage |
| **PDF** | pypdf | Parsing and text extraction |
| **Frontend** | React 18 + Vite | Single-page app |
| **Container** | Docker Compose | Full-stack locally |

## Chunking Strategies

DocuMind implements **two configurable chunking strategies**:

### 1. Fixed-Size Chunking
- Splits documents into fixed chunks (e.g., 512 tokens)
- Constant overlap (e.g., 50 tokens) for context continuity
- **Pros:** Predictable, fast, works well for uniform content
- **Cons:** May break semantic boundaries

### 2. Recursive Chunking
- Splits on natural boundaries (paragraphs → sentences → tokens)
- Preserves semantic structure
- **Pros:** Better context preservation
- **Cons:** Slightly slower, variable chunk sizes

Set the default via `.env`, or override per upload from the UI/API:
```
CHUNKING_STRATEGY=recursive  # or "fixed"
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

## Setup & Run

### Prerequisites
- Docker and Docker Compose
- Python 3.11+ (if running locally without Docker)
- Node.js 20+ (if running locally without Docker)
- Google Gemini API key (free tier at [aistudio.google.com](https://aistudio.google.com))

### With Docker Compose (Recommended)

```bash
cp .env.example .env
# Edit .env: add your GEMINI_API_KEY

docker-compose up
```

Backend: http://localhost:8000
Frontend: http://localhost:5173
API Docs: http://localhost:8000/docs

The backend container has a healthcheck against `/health`; the frontend container waits for the backend to report healthy before starting.

### Local Development

**Backend:**
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with GEMINI_API_KEY
uvicorn app.main:app --reload
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

By default the frontend calls `http://localhost:8000` (see `VITE_API_URL` in `frontend/src/api.js`).

### Troubleshooting: Gemini calls fail with `SSL_ERROR_SSL: CERTIFICATE_VERIFY_FAILED`

On Windows, if every Gemini call hangs and the backend log fills with `grpc` handshake
failures (`unable to get local issuer certificate`), it's almost always antivirus TLS
interception (Avast confirmed; likely any AV that scans HTTPS traffic) — it terminates HTTPS
with its own self-signed root, but `grpc` (used under `google-generativeai`) ships its own
bundled CA list and ignores the Windows trust store entirely, so it never trusts that root.

Fix: run `scripts/fix_avast_grpc_cert.ps1` (PowerShell). It exports every cert from the
Windows `LocalMachine\Root` store, appends them to `certifi`'s CA bundle, and writes the
result to `certs/combined_ca_bundle.pem` (gitignored — regenerate per machine). Then set in
`.env`:
```
GRPC_DEFAULT_SSL_ROOTS_FILE_PATH=<path the script printed>
```
and restart the backend. Re-run the script any time the handshake failures come back (e.g.
after Avast rotates its root cert).

## Development — Lint, Format & Pre-commit

```bash
# One-time setup
pip install -r requirements-dev.txt
pre-commit install
cd frontend && npm install && cd ..

# Backend
ruff check .          # lint
ruff format .         # format

# Frontend
cd frontend
npm run lint
npm run format

# Both, via pre-commit
pre-commit run --all-files
```

There is no test suite yet — `pre-commit run --all-files` covers lint + format only.

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  Frontend (React + Vite)                                      │
│  ├── File upload dropzone                                    │
│  ├── Chat interface (question input)                         │
│  └── Citations panel (sources + excerpts)                    │
└──────────────────────────────────────────────────────────────┘
                         ↕ (HTTP/REST, CORS-restricted)
┌──────────────────────────────────────────────────────────────┐
│  FastAPI Backend                                              │
│  ├── POST /upload         → Ingest PDF                       │
│  ├── POST /ask            → Q&A with retrieval               │
│  └── GET /collections     → List available docs              │
└──────────────────────────────────────────────────────────────┘
         ↕                           ↕                    ↕
   ┌──────────────┐          ┌──────────────┐      ┌──────────────┐
   │ PDF Loader   │          │  Gemini LLM  │      │  ChromaDB    │
   │              │          │              │      │  (Vector DB) │
   │ FixedSize    │          │  1. Embed    │      │              │
   │ Recursive    │          │  2. Generate │      │ Collections: │
   │ Chunking     │          │              │      │ per upload   │
   └──────────────┘          └──────────────┘      └──────────────┘
```

## Project Structure

```
.
├── app/                         # Backend code
│   ├── main.py                  # FastAPI app, CORS, routes, exception handlers
│   ├── config.py                # Env-driven settings (pydantic-settings)
│   ├── llm.py                   # Gemini client wrapper (generate/embed)
│   ├── chromadb.py              # ChromaDB persistent client wrapper
│   ├── document_loader.py       # PDF parsing + chunking (fixed/recursive)
│   ├── rag.py                   # RAG pipeline: ingest, retrieve, generate
│   ├── schemas.py                # Request/response models
│   └── errors.py                 # APIException + GeminiError/ChromaError/ValidationError
├── frontend/
│   ├── src/App.jsx              # Main layout
│   ├── src/components/
│   │   ├── FileUpload.jsx       # PDF upload zone
│   │   ├── ChatBox.jsx          # Q&A interface
│   │   └── CitationPanel.jsx    # Source citations display
│   └── src/api.js               # Axios instance + error unwrapping
├── docker/Dockerfile             # Multi-stage build (backend + frontend targets)
├── docker-compose.yml            # Local deployment
├── requirements-dev.txt          # ruff + pre-commit
├── pyproject.toml                # Ruff config
├── .pre-commit-config.yaml       # Pre-commit hooks (ruff + eslint/prettier)
├── ks_docs/                      # Standalone HTML developer documentation
├── CLAUDE.md                     # Agent-facing guidance for this repo
└── README.md
```

## API Endpoints

### `POST /upload`
Upload a PDF document (multipart form).

**Form fields:** `file` (PDF, required), `collection_name` (default `documents`), `chunking_strategy` (`fixed`/`recursive`), `chunk_size`, `chunk_overlap`.

**Response 200:**
```json
{
  "collection": "my_docs",
  "chunks": 42,
  "documents": ["doc1.pdf"],
  "total_tokens": 12543
}
```

### `POST /ask`
Ask a question about uploaded documents.

**Request:**
```json
{
  "query": "What is RAG?",
  "collection_name": "my_docs",
  "top_k": 3,
  "temperature": 0.7
}
```

**Response 200:**
```json
{
  "answer": "RAG (Retrieval-Augmented Generation) is...",
  "cited_chunks": [
    { "text": "RAG improves LLM accuracy by...", "source": "doc1.pdf", "page": 3, "chunk_id": "doc1_chunk_5" }
  ],
  "retrieval_time_ms": 145,
  "generation_time_ms": 892
}
```

### `GET /collections`
List all available document collections.

**Response 200:**
```json
{ "collections": ["my_docs", "research_papers"] }
```

### `GET /health`
Liveness/readiness check — also what the Docker healthcheck polls.

**Response 200:**
```json
{ "status": "healthy", "version": "0.1.0", "environment": "development" }
```

### `GET /docs`, `GET /openapi.json`
FastAPI's auto-generated Swagger UI and OpenAPI schema.

## Error Handling

Success responses return their schema directly (no wrapper) — see the examples above. Errors use a consistent envelope (`ApiResponse` in `app/schemas.py`), built only by the exception handlers in `main.py`:

**Error (raised `APIException` subclass — bad PDF, embedding failure, Chroma failure — HTTP 400):**
```json
{
  "success": false,
  "error": "Only PDF files are supported.",
  "metadata": { "environment": "development", "code": "VALIDATION_ERROR" }
}
```

**Error (unhandled exception, HTTP 500):**
```json
{
  "success": false,
  "error": "Internal server error",
  "metadata": { "environment": "development" }
}
```

Unhandled exceptions are logged with full detail server-side (`logger.error(..., exc_info=exc)`) but never echoed to the client.

## Environment Variables

**Required:**
- `GEMINI_API_KEY` — API key from [aistudio.google.com](https://aistudio.google.com)

**Optional:**
- `GEMINI_MODEL` — Default: `gemini-1.5-flash`
- `CHUNKING_STRATEGY` — `fixed` or `recursive` (default: `recursive`)
- `CHUNK_SIZE` — Chunk size in tokens (default: `512`)
- `CHUNK_OVERLAP` — Overlap in tokens (default: `50`)
- `ENVIRONMENT` — Default: `development`
- `LOG_LEVEL` — Default: `INFO`
- `CHROMA_PERSIST_DIR` — Default: `./chroma_data`
- `FRONTEND_PORT` — Default: `5173` — also drives the backend's CORS allow-list
- `BACKEND_PORT` — Default: `8000` — Docker Compose port mapping only
- `GRPC_DEFAULT_SSL_ROOTS_FILE_PATH` — Windows only, only needed if Gemini calls fail with `SSL_ERROR_SSL` (see [Troubleshooting](#troubleshooting-gemini-calls-fail-with-ssl_error_ssl-certificate_verify_failed))

## Demo Use Case

1. Upload a research paper (e.g., "Attention Is All You Need")
2. Ask: "What is the transformer architecture?"
3. Get: Exact answer + quotes from the paper + page numbers
4. Ask follow-ups: "How does it compare to RNNs?"
5. Citations help you verify claims and go deeper

## What This Demonstrates

**For AI Architect interviews:**
- ✅ Embeddings: Local MiniLM (ONNX) via ChromaDB, avoids external API quota limits
- ✅ Vector Search: ChromaDB semantic retrieval
- ✅ Prompt Engineering: Context + question formatting
- ✅ Error Handling: Structured exceptions, graceful fallbacks for malformed PDFs
- ✅ UX Design: Making AI outputs trustworthy via citations
- ✅ Full-stack: Backend + frontend integration

## Known Limitations

- Single collection at a time per query (no cross-collection search)
- No auth/authorization on any route
- No PDF caching (re-parses on each upload)
- No rate limiting or input sanitization beyond Pydantic's type validation
- `GeminiClient` and `ChromaDB` are module-level singletons — fine for a single-process dev server, reconsider for a hot-reload-heavy multi-worker deployment
- No test suite

## Documentation

- [ks_docs/documind_dev_doc.html](ks_docs/documind_dev_doc.html) — single-file HTML reference: features, user journey, architecture, full API reference, config table. Open it directly in a browser.
- [journal.md](journal.md) — build notes, decisions, detours, and insights for LinkedIn posts.

## License

MIT — See [LICENSE](LICENSE)

## Author

Kandeepa Sundaram | AI Architect
