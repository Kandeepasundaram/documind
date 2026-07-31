# GenAI Project Template

**Reusable scaffold for GenAI portfolio projects.**

A minimal, opinionated starting point for building LLM-backed web apps: a FastAPI backend wired to Google Gemini (via LangChain) and a local ChromaDB vector store, paired with a React + Vite frontend. Clone it, add your project's endpoints and prompts, ship faster.

## What This Is

A **template**, not a deployable product. Out of the box it gives you:

- A working FastAPI app with CORS, structured logging, a standard success/error response envelope, and a `/health` endpoint
- A `GeminiClient` wrapper around `langchain-google-genai` for text generation and embeddings
- A `ChromaDB` wrapper for creating/fetching persistent vector collections
- A worked example RAG pair (`POST /documents`, `POST /query`) wiring the Gemini and ChromaDB wrappers together end to end — a pattern to copy and replace, not a feature to keep
- A React SPA with an Axios client and a `useApi` hook (loading/error state, one call site per action) with demo UI for `/health`, `/documents`, and `/query`
- Docker + Docker Compose setup for running both services together
- Ruff (backend) and ESLint/Prettier (frontend) lint/format config, wired through pre-commit

What it does **not** include: any actual product logic beyond the RAG example, no chat endpoints, no auth, no persistence beyond the raw ChromaDB client, no test suite. Projects that use this template (e.g. DocuMind, AgentForge, PromptGuard) copy the scaffold and add:

- Custom endpoints and request/response schemas
- Project-specific LLM prompts and chains
- Domain-specific ChromaDB collections or database tables
- Custom React components and workflows

## Tech Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| **Backend** | Python | 3.11 |
| **API** | FastAPI | 0.115.0 |
| **ASGI server** | Uvicorn (standard) | 0.30.6 |
| **Validation** | Pydantic / pydantic-settings | 2.9.2 / 2.5.2 |
| **LLM orchestration** | LangChain / langchain-community | 0.3.3 / 0.3.2 |
| **LLM** | Google Gemini (via langchain-google-genai) | gemini-1.5-flash by default |
| **Embeddings** | Gemini text-embedding-004 | — |
| **Vector DB** | ChromaDB (persistent client) | 0.5.11 |
| **PDF parsing** | pypdf | 5.0.1 (dependency present, unused by default) |
| **Frontend** | React | 18.2.0 |
| **Build tool** | Vite | 5.0.0 |
| **HTTP client** | Axios | 1.6.2 |
| **Container** | Docker (multi-stage) | — |
| **Orchestration** | Docker Compose | 3.8 |

## Quick Start

### Prerequisites
- Docker and Docker Compose
- Python 3.11+ (if running locally without Docker)
- Node.js 20+ (if running locally without Docker)
- Google Gemini API key (free tier at [aistudio.google.com](https://aistudio.google.com))

### Setup

1. **Clone/copy this template**
   ```bash
   cp -r project-0-template my-new-project
   cd my-new-project
   ```

2. **Create `.env` file**
   ```bash
   cp .env.example .env
   # Edit .env and add your GEMINI_API_KEY
   ```

3. **Run with Docker Compose**
   ```bash
   docker-compose up
   ```

   Backend: http://localhost:8000 (or `${BACKEND_PORT}` if configured)
   Frontend: http://localhost:5173 (or `${FRONTEND_PORT}` if configured)

   The backend container has a healthcheck against `/health`; the frontend container waits for the backend to report healthy before starting.

4. **Verify health endpoint**
   ```bash
   curl http://localhost:8000/health
   ```

   Expected response:
   ```json
   {
     "status": "healthy",
     "version": "0.1.0",
     "environment": "development"
   }
   ```

5. **Open the frontend** at http://localhost:5173 — it calls `/health` on load and via a "Test API Call" button, and renders the JSON response.

### Local Development (Without Docker)

**Backend:**
```bash
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API key
uvicorn app.main:app --reload
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

By default the frontend calls `http://localhost:8000` (see `VITE_API_URL` in `frontend/src/api.js`). When running outside Docker, no `.env` is needed on the frontend side unless you want to point it somewhere else — set `VITE_API_URL` before `npm run dev`.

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

There is no test suite in this template — `pre-commit run --all-files` covers lint + format only.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│  React + Vite (Frontend)                                 │
│  - Single-page app                                       │
│  - Axios client (api.js) + useApi hook                   │
│  - Loading/error state, JSON result rendering             │
└─────────────────────────────────────────────────────────┘
                           ↕ (HTTP/REST, CORS-restricted)
┌─────────────────────────────────────────────────────────┐
│  FastAPI + Pydantic (Backend)                            │
│  ├── config.py        — Env-driven settings              │
│  ├── logging.py        — stdout logging setup            │
│  ├── llm.py            — Gemini client wrapper            │
│  ├── chromadb.py        — Vector DB client wrapper         │
│  ├── schemas.py         — ApiResponse / HealthResponse     │
│  ├── errors.py          — APIException + subclasses        │
│  └── main.py             — FastAPI app, CORS, routes,       │
│                             exception handlers               │
└─────────────────────────────────────────────────────────┘
                           ↕
┌─────────────────────────────────────────────────────────┐
│  Google Gemini API                                       │
│  ├── LLM (gemini-1.5-flash by default; pro for quality)  │
│  └── Embeddings (text-embedding-004)                      │
└─────────────────────────────────────────────────────────┘
                           ↕
┌─────────────────────────────────────────────────────────┐
│  ChromaDB (local persistent vector store)                 │
│  └── Data persisted to CHROMA_PERSIST_DIR                 │
│      (default ./chroma_data, mounted as a Docker volume)  │
└─────────────────────────────────────────────────────────┘
```

## Project Structure

```
.
├── app/                         # Backend code
│   ├── __init__.py
│   ├── main.py                  # FastAPI app, CORS, routes, exception handlers
│   ├── config.py                # Env-driven settings (pydantic-settings)
│   ├── llm.py                   # Gemini client wrapper (generate/embed)
│   ├── chromadb.py              # ChromaDB persistent client wrapper
│   ├── schemas.py                # ApiResponse / HealthResponse / RAG example schemas
│   ├── errors.py                 # APIException + GeminiError/ChromaError/ValidationError
│   └── logging.py                # stdout logging config
├── frontend/                    # React + Vite frontend
│   ├── src/
│   │   ├── App.jsx              # Main component (health-check + RAG demo UI)
│   │   ├── main.jsx             # React entry point
│   │   ├── api.js               # Axios instance + response/error unwrapping
│   │   ├── hooks/useApi.js      # Reusable API call hook (loading/error state)
│   │   └── App.css
│   ├── eslint.config.js         # ESLint flat config
│   ├── .prettierrc.json          # Prettier config
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── docker/
│   └── Dockerfile               # Multi-stage build (backend + frontend targets)
├── docker-compose.yml           # Container orchestration
├── .dockerignore                 # Build-context excludes (repo root, per Docker convention)
├── requirements.txt              # Python (runtime) dependencies
├── requirements-dev.txt          # Python dev-only tooling (ruff, pre-commit)
├── pyproject.toml                 # Ruff config
├── .pre-commit-config.yaml        # Pre-commit hooks (ruff + eslint/prettier)
├── .env.example                  # Environment template
├── .gitignore
├── LICENSE (MIT)
├── README.md
├── CLAUDE.md                      # Agent-facing guidance for this scaffold
└── journal.md                    # Build notes / LinkedIn post ideas
```

## API Reference

### `GET /health`

Liveness/readiness check. Returns environment info; also what the Docker healthcheck polls.

**Response 200:**
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "environment": "development"
}
```

### `POST /documents`

Example RAG endpoint. Embeds `text` via Gemini and stores it in the `"documents"` ChromaDB collection. **This is a worked example, not a feature to keep** — replace with your own domain logic.

**Request:**
```json
{
  "id": "doc1",
  "text": "The Eiffel Tower is located in Paris, France.",
  "metadata": { "source": "wiki" }
}
```

**Response 200:**
```json
{ "id": "doc1", "status": "stored" }
```

### `POST /query`

Example RAG endpoint. Embeds `question`, retrieves the `top_k` nearest documents from the `"documents"` collection, and asks Gemini to answer using only that context.

**Request:**
```json
{ "question": "Where is the Eiffel Tower?", "top_k": 3 }
```

**Response 200:**
```json
{
  "answer": "...Paris...",
  "sources": [
    { "id": "doc1", "text": "The Eiffel Tower is located in Paris, France.", "metadata": { "source": "wiki" }, "distance": 0.12 }
  ]
}
```

### `GET /docs`, `GET /openapi.json`

FastAPI's auto-generated Swagger UI and OpenAPI schema — useful once you've added your own endpoints.

Add new endpoints following the pattern in [Customization Guide](#customization-guide) below.

## Customization Guide

### Adding a New Endpoint

**1. Define request/response schema** in `app/schemas.py`:
```python
class MyRequestSchema(BaseModel):
    input: str
    temperature: float = 0.7

class MyResponseSchema(BaseModel):
    output: str
    tokens_used: int
```

**2. Create endpoint** in `app/main.py`:
```python
from app.llm import gemini_client
from app.schemas import MyRequestSchema, MyResponseSchema

@app.post("/my-endpoint", response_model=MyResponseSchema)
async def my_endpoint(req: MyRequestSchema):
    output = gemini_client.generate(req.input, temperature=req.temperature)
    return MyResponseSchema(output=output, tokens_used=len(output.split()))
```

**3. Call from frontend** in `frontend/src/App.jsx` (or a new component):
```jsx
const response = await apiCall('POST', '/my-endpoint', { input: 'hello' })
```

### Adding a ChromaDB Collection

Projects use ChromaDB for vector storage. Collections are created on demand via `get_or_create_collection`:

**Backend** (in any route):
```python
from app.chromadb import chroma_db

collection = chroma_db.get_collection("my_documents")
collection.add(
    ids=["doc1", "doc2"],
    metadatas=[{"source": "file1"}, {"source": "file2"}],
    documents=["text of doc1", "text of doc2"]
)
```

ChromaDB data persists to `CHROMA_PERSIST_DIR` (default `./chroma_data`), mounted as a volume in `docker-compose.yml` so it survives container restarts.

### Raising Errors

Raise `app.errors.APIException` subclasses from route handlers; the global handler in `main.py` catches them and returns the standard error envelope with a 400 status and the exception's error `code`. Anything else (unexpected exceptions) is caught by a separate handler and returns a generic 500 without leaking internals to the client — details are logged server-side.

```python
from app.errors import GeminiError, ChromaError, ValidationError

raise GeminiError("Could not generate response")
```

### Overriding Configuration

Edit `.env` to customize:
```
GEMINI_MODEL=gemini-1.5-pro          # Use Pro instead of Flash
ENVIRONMENT=production
LOG_LEVEL=DEBUG
BACKEND_PORT=9000
FRONTEND_PORT=3000
```

`FRONTEND_PORT` also controls the backend's CORS allow-list (`app/main.py` builds it from `settings.FRONTEND_PORT`), so the frontend origin stays in sync with whatever port you actually run it on.

## Error Handling

All API responses follow a consistent envelope (`ApiResponse` in `app/schemas.py`):

**Success:**
```json
{
  "success": true,
  "data": { "result": "..." },
  "metadata": { "tokens_used": 150 }
}
```

**Error (raised `APIException`, HTTP 400):**
```json
{
  "success": false,
  "error": "Descriptive error message",
  "metadata": { "environment": "development", "code": "GEMINI_ERROR" }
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

Unhandled exceptions are logged with full detail server-side (`logger.error(..., exc_info=exc)`) but never echoed to the client — only `APIException` subclasses (raised deliberately in your own route code) surface a specific `error` message.

## Logging

Logs go to stdout, configured once in `app/logging.py` on import. Level controlled by `LOG_LEVEL` env var (default: `INFO`).

Format: `timestamp - logger_name - level - message`

**Example:**
```
2026-07-31 10:22:33,456 - app.llm - INFO - GeminiClient initialized: model=gemini-1.5-flash, embedding=text-embedding-004
2026-07-31 10:22:34,123 - app.chromadb - INFO - ChromaDB initialized at ./chroma_data
```

## Environment Variables

### Required
- `GEMINI_API_KEY` — Your Gemini API key (get at [aistudio.google.com](https://aistudio.google.com)). App startup fails without it (`Settings` is a required pydantic field).

### Optional
- `GEMINI_MODEL` — Default: `gemini-1.5-flash`
- `EMBEDDING_MODEL` — Default: `text-embedding-004`
- `ENVIRONMENT` — Default: `development`
- `LOG_LEVEL` — Default: `INFO`
- `CHROMA_PERSIST_DIR` — Default: `./chroma_data`
- `FRONTEND_PORT` — Default: `5173` — also drives the backend's CORS allow-list
- `BACKEND_PORT` — Default: `8000` — Docker Compose port mapping only (not read by the app itself)

## Known Limitations

This is a bare scaffold, not a finished app:

- No auth/authorization on any route
- No rate limiting or input sanitization beyond Pydantic's type validation
- `GeminiClient` and `ChromaDB` are instantiated once at import time as module-level singletons — fine for a single-process dev server, reconsider for anything with hot-reload-heavy multi-worker deployment
- `pypdf` and the full LangChain stack are in `requirements.txt` for convenience (common RAG needs) but unused until your project's endpoints call them
- The frontend has exactly one working feature: a "Test API Call" button that hits `/health`

## Deployment Notes

This template is **not production-ready out of the box**. For production:
- Add authentication (JWT, OAuth)
- Use a real database (PostgreSQL) instead of SQLite
- Add rate limiting and request validation
- Configure HTTPS + proper CORS
- Use a reverse proxy (Nginx)
- Add observability (structured logging, APM)

## License

MIT — See [LICENSE](LICENSE)

## Author

Kandeepa Sundaram
