# DocuMind — Build Journal

## Project Overview
RAG document Q&A system. Upload PDF → ask questions → get answers with citations. Demonstrates embeddings, vector search, and source attribution.

---

## Build Decisions

### Chunking Strategy
Implemented both fixed-size and recursive chunking to showcase different approaches:
- **Fixed-size**: Predictable, faster, but may break semantic boundaries
- **Recursive**: Respects semantic structure, better for complex documents
- Made configurable via `CHUNKING_STRATEGY` env var

### Citation Design
- Each chunk stores: text, source filename, page number, chunk_id
- Answers include top-3 cited chunks (exact quotes)
- Metadata helps users verify claims and dig deeper into source

### Architecture Choices
- ChromaDB local: No cloud dependencies, works offline, persistence included
- Gemini embeddings: Free tier sufficient, built-in to genai SDK
- Separate upload + query flows: Clarity + reusability

---

## Technical Insights

### PDF Parsing Challenges
- PyPDF handles most PDFs well; some scanned PDFs may fail gracefully
- Page boundaries preserved in chunk metadata for precise citations

### Embedding Quality
- Gemini's text-embedding-004 produces 768-dim vectors
- Semantic search naturally handles paraphrasing (better than keyword matching)

### Performance Considerations
- Chunking is CPU-bound; embedding + retrieval are I/O-bound (API calls)
- Indexed ChromaDB retrieval: O(1) after initial build

---

## LinkedIn Post Ideas

### Post 1: "Why RAG Matters"
- Traditional LLMs have knowledge cutoff; RAG lets them answer about custom documents
- Example: "Upload your manual, ask questions, get verified answers"
- Hashtags: #GenerativeAI #RAG #LLM

### Post 2: "Chunking Strategies Compared"
- Fixed-size vs recursive: trade-offs
- Demo visualization showing how same PDF chunks differently
- "The right strategy depends on your content type"

### Post 3: "Trust Through Citations"
- Why users distrust AI answers without sources
- DocuMind shows exact quotes + page numbers
- Builds credibility in production systems

### Post 4: "From Scratch in Python"
- Architecture walkthrough with code snippets
- How embeddings work (simple explanation)
- Open-source: github.com/kandeepasundaramntk/documind

---

## Week 1 Build Milestones

- [x] Project scaffold (copy from template)
- [x] PDF ingestion + chunking (fixed + recursive)
- [x] ChromaDB embedding + storage
- [x] /upload endpoint (multipart file)
- [x] /ask endpoint (retrieval + prompt + citations)
- [x] React UI (upload, chat, citations)
- [x] End-to-end testing (live run with real `GEMINI_API_KEY`, 2026-08-02)
- [x] README
- [x] Mindmap feature (concept graph, grows from chat) — 2026-08-07
- [x] Mind Castle feature (memory palace + SM-2 flashcards) — 2026-08-07
- [x] Uvicorn access-log filter for `/health` polling noise — 2026-08-09
- [x] Mind Castle scan-into-existing-rooms (incremental, row-normalized storage) — 2026-08-09
- [x] Avast/grpc TLS fix scripted + documented — 2026-08-09
- [ ] Demo GIF
- [ ] Test suite

---

## Detours & Decisions Log

### Template re-sync, then feature restore (2026-08-01)
Pulled the latest changes from the upstream `genai-template-main` scaffold to pick up real fixes it had accumulated (Docker healthcheck was broken — `curl` missing from the image; `.dockerignore` sat in the wrong directory and was silently unused; CORS was hardcoded instead of deriving from `FRONTEND_PORT`) plus ruff/eslint/prettier/pre-commit tooling.

The template's own last commit had also rewritten its example endpoints into a generic `/documents` + `/query` demo — pulling that in wholesale would have deleted DocuMind's actual PDF upload/chunking/citation functionality. Went through with the full sync anyway (deliberate call, confirmed twice given the blast radius), then immediately rebuilt `/upload`, `/ask`, `/collections`, `document_loader.py`, and `rag.py` back on top — but adapted to the template's newer conventions rather than a straight revert: unwrapped `response_model` success payloads (`ApiResponse` is error-only now), `APIException` subclasses instead of raw `HTTPException`.

**Why go through the churn instead of just skipping the risky parts of the sync?** The Docker/CORS/tooling fixes were worth having, and doing the sync + restore properly means future template pulls are a smaller diff instead of a permanently diverged fork.

### PDF → Markdown conversion — evaluated, deferred
Considered swapping `pypdf` for Microsoft's `markitdown` (better table/header handling, cleaner text for chunking). Decided against it for now: `markitdown` concatenates a document into one markdown blob without reliable per-page markers, and DocuMind's citation feature depends on accurate `page` numbers per chunk. Revisit if table-heavy source documents become a real use case.

### First live end-to-end run — 4 real bugs found (2026-08-02)
First run against a real `GEMINI_API_KEY` (never done before this point) surfaced bugs no amount of code review would've caught:
- `Settings` forbade extra `.env` keys — crashed outside Docker on the Docker-only `BACKEND_PORT` var. Added `extra = "ignore"` in `config.py`.
- `GoogleGenerativeAIEmbeddings`/`GoogleGenerativeAI` don't inherit the key from `genai.configure()` — silently fell through to Google Application Default Credentials and crashed with no creds configured. Now pass `google_api_key` explicitly in `llm.py`.
- Default `EMBEDDING_MODEL` (`text-embedding-004`) is dead — 404 from the API.  Now `models/gemini-embedding-001`.
- Default `GEMINI_MODEL` (`gemini-1.5-flash`) is dead; `gemini-2.5-flash` is gated off new API keys. Now `gemini-flash-latest`.

Also hit two local-machine snags unrelated to the app: Python 3.13 has no numpy wheel compatible with chromadb/langchain's pin (needed 3.12), and Avast's TLS interception broke grpc's bundled CA roots. The numpy/Python version pin needs no in-repo fix. The Avast/grpc issue kept recurring on every fresh local run though, so it got a permanent fix on 2026-08-09 — see below.

### Developer doc added
Added `ks_docs/documind_dev_doc.html` — a single-file HTML reference (features, user journey, architecture, full API reference, config table) for anyone (including future me) onboarding onto the codebase without re-reading `README.md` + `CLAUDE.md` + the source.

### Mindmap + Mind Castle features added (2026-08-07)
Two knowledge-helper features on top of the core RAG Q&A:
- **Mindmap**: Gemini extracts a concept graph from the uploaded document, rendered via `reactflow`; grows fire-and-forget after each chat answer as new concepts surface.
- **Mind Castle**: a memory-palace generator — Gemini builds rooms/loci from the document, paired with a from-scratch SM-2 spaced-repetition flashcard system for review.
- New `app/store.py` for sqlite persistence (graphs, rooms, flashcard/review state) — first non-ChromaDB storage in the app.
- Gemini JSON extraction wrapped with a repair-retry (model output isn't always valid JSON on the first pass) and dedup-on-merge so repeated growth calls don't duplicate nodes.
- Also switched embeddings from Gemini API to a bundled ONNX MiniLM model running locally — cuts embedding calls out of the Gemini quota entirely.

### Health-check log noise filtered (2026-08-09)
Docker healthcheck polls `/health` every few seconds; uvicorn's access log was logging each one at INFO, drowning real request logs. Added a `logging.Filter` on the `uvicorn.access` logger (`app/logging.py`) that drops any record containing `/health`. Other routes still log normally.

### Mind Castle: scan a new PDF into existing rooms (2026-08-09)
Mind Castle's only operation used to be full wipe-and-regenerate — uploading a second PDF into a collection meant either ignoring it entirely or nuking every room, locus, and all SM-2 review progress just to fold it in. Added an incremental path instead:
- **Storage rewrite**: `mindcastle_palace`'s single JSON blob replaced with row-per-room / row-per-locus tables (`mindcastle_rooms`, `mindcastle_loci`), mirroring the pattern `mindmap_nodes`/`mindmap_edges` already used — that's what makes a true incremental insert possible instead of read-modify-write on a blob. Existing blob data auto-migrates into the new tables once, on backend startup, and is left in place afterward (untouched, just unused going forward).
- **`POST /mindcastle/{collection}/scan`**: takes the filename(s) from a just-completed upload, samples only *that* document's chunks out of Chroma (new `sample_text_for_sources`, filtered by `metadata.source`), and asks Gemini to place each extracted fact into one of the collection's existing rooms by `room_id` — never trusting the LLM's room claim blindly, only accepting IDs that actually exist. Placed facts get their own new flashcard; nothing about existing loci/flashcards is touched, so SM-2 review history survives.
- **Unplaced facts, staged for the user**: rather than silently dropping facts that don't fit any existing room, or silently inventing a room for them, they come back in the response unpersisted. New `POST /mindcastle/{collection}/resolve/existing-room` and `.../resolve/new-room` let the user manually route each one — pick a room from a dropdown, or type a name/description to spin up a brand-new room on the spot.
- Frontend: a "Scan into castle" button appears in `MindCastleView` once a palace already exists and a PDF was just uploaded; a new `MindCastleScanReview` component renders the staged-item review list.
- "Regenerate" (full wipe) keeps its exact old behavior — only the storage target changed, not the contract.

Verified live end-to-end: uploaded a "Renaissance" PDF, generated a castle (5 rooms, 10 loci), graded one flashcard, then uploaded a second PDF mixing on-topic facts (Renaissance architecture) with off-topic ones (photosynthesis). Scan correctly placed the architecture facts into existing rooms and staged the photosynthesis facts as unplaced (all three suggesting the same sensible new room). Diffed before/after: all 5 original rooms and 10 original loci untouched byte-for-byte, and the graded flashcard's SM-2 state (`ease_factor`/`interval_days`/`repetitions`/`due_date`) was identical in sqlite after the scan — confirming old data survives a second-PDF scan.

### Avast/grpc TLS interception — permanent fix (2026-08-09)
The `SSL_ERROR_SSL: CERTIFICATE_VERIFY_FAILED` grpc handshake failures noted back on 2026-08-02 (Avast intercepting HTTPS with its own root cert, which `grpc`'s bundled CA list doesn't trust) kept recurring on every fresh local run and blocked live-testing the Mind Castle scan feature above until diagnosed again. Rather than re-deriving the fix each time, added `scripts/fix_avast_grpc_cert.ps1` — exports the Windows `LocalMachine\Root` store, appends it to `certifi`'s CA bundle, writes `certs/combined_ca_bundle.pem` (gitignored, per-machine). Point `GRPC_DEFAULT_SSL_ROOTS_FILE_PATH` at the printed path in `.env` and restart the backend. Documented in `README.md` (Troubleshooting) and the dev doc.

---

## Known Limitations & Future Enhancements

**Current limitations:**
- Single collection at a time (not multi-tenancy)
- No PDF caching (re-parses on each startup)
- Basic LLM prompting (no fine-tuning)

**Future ideas:**
- Support for multiple filetypes (Markdown, DOCX, HTML) — possibly via `markitdown`, if per-page citation tracking can be preserved
- Query refinement (ask Claude to improve question before search)
- Hybrid search (keyword + semantic)
- PDF metadata extraction (title, author, dates)

---

## Resources & References

- ChromaDB docs: https://docs.trychroma.com/
- Gemini API: https://ai.google.dev/
- RAG patterns: https://arxiv.org/abs/2005.11401

---

*Last updated: 2026-08-09 (Mind Castle scan feature, verified live; Avast/grpc permanent fix)*
