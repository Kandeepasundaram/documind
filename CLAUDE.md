# CLAUDE.md

This repo is a **cloneable scaffold** for GenAI portfolio projects, not a finished product: FastAPI backend wired to Google Gemini (via LangChain) and a local ChromaDB vector store, paired with a React + Vite frontend.

If you're working inside a project that was cloned *from* this template, treat the `/documents` + `/query` endpoints and the corresponding frontend forms as a **worked example to replace**, not a feature to preserve. Same for the health-check-only parts of the original demo UI.

## Where to add things

- New routes → `app/main.py`.
- New request/response shapes → `app/schemas.py` first, then wire into the route.
- New error types → subclass `APIException` in `app/errors.py`; raise from routes rather than letting raw exceptions escape (the global 500 handler intentionally swallows detail from anything unhandled).
- Runtime config → `app/config.py` (`Settings`, pydantic-settings, env-driven). Never hardcode a value that belongs in `.env`.
- Gemini access → `app/llm.py`'s `gemini_client` singleton: `.generate(prompt, temperature=...)`, `.get_embedder()` → `GoogleGenerativeAIEmbeddings` with `.embed_query(text)` / `.embed_documents(texts)`.
- Vector storage → `app/chromadb.py`'s `chroma_db` singleton: `.get_collection(name)` → `get_or_create_collection`.
- Frontend demo → `frontend/src/App.jsx` (single component), `frontend/src/api.js` (axios instance + error unwrapping), `frontend/src/hooks/useApi.js` (`{apiCall, loading, error}` hook — call it once per independent action if each needs its own loading/error state, as `App.jsx` does for its three demo actions).

## Response envelope convention

Success responses return their own Pydantic schema directly via `response_model=X` — see `/health`, `/documents`, `/query`. They do **not** construct `ApiResponse`. `ApiResponse` (`app/schemas.py`) is built exclusively inside the two exception handlers in `main.py` to shape *error* payloads (`success: false`, `error`, `metadata: {code, environment}`). Don't wrap success payloads in it.

## Error handling convention

Raise `ValidationError` / `GeminiError` / `ChromaError` (or a new `APIException` subclass) from route code for anything expected-but-bad. `api_exception_handler` turns these into HTTP 400 + the envelope above. Anything unhandled becomes a generic HTTP 500 with no detail leaked to the client, logged server-side via `logger.error(..., exc_info=exc)`.

## CORS / port wiring

`settings.FRONTEND_PORT` drives `main.py`'s `CORSMiddleware(allow_origins=[f"http://localhost:{settings.FRONTEND_PORT}"])`. Change the frontend's port via `.env` / `docker-compose.yml`, not by editing `main.py` directly.

## Lint / format

- Backend: `ruff check .` / `ruff format .` (config in `pyproject.toml`).
- Frontend: `npm run lint` / `npm run format` inside `frontend/` (ESLint flat config + Prettier).
- Both: `pre-commit run --all-files` after `pre-commit install`.

**No test suite exists in this template.** Don't assume `pytest` or any test directory is present. If a project built from this template adds tests, update this file to reflect that at that point — don't claim it now.
