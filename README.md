# DocuMind — RAG Document Q&A

**Retrieval-Augmented Generation (RAG) for documents. Upload a PDF, ask questions, get answers with citations.**

DocuMind demonstrates core AI Architect competencies: embeddings, vector search, prompt chaining, and source attribution in LLM responses.

## What It Does

1. **Upload** → Parse PDF into chunks (configurable strategies)
2. **Embed** → Convert chunks to vectors via Gemini embeddings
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

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  Frontend (React + Vite)                                      │
│  ├── File upload dropzone                                    │
│  ├── Chat interface (question input)                         │
│  └── Citations panel (sources + excerpts)                    │
└──────────────────────────────────────────────────────────────┘
                         ↕ (HTTP/REST)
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
   │ Chunking     │          │              │      │ - documents  │
   └──────────────┘          └──────────────┘      └──────────────┘
```

## Tech Stack

| Layer | Technology | Details |
|-------|-----------|---------|
| **Backend** | Python 3.11 | FastAPI, Pydantic |
| **LLM** | Gemini 1.5 Flash | Generation + embeddings (free tier) |
| **Vector DB** | ChromaDB | Local persistent storage |
| **PDF** | PyPDF | Parsing and text extraction |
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

**Configure in `.env`:**
```
CHUNKING_STRATEGY=recursive  # or "fixed"
CHUNK_SIZE=512
CHUNK_OVERLAP=50
```

## Setup & Run

### With Docker Compose (Recommended)

```bash
cp .env.example .env
# Edit .env: add your GEMINI_API_KEY from https://aistudio.google.com

docker-compose up
```

Backend: http://localhost:8000  
Frontend: http://localhost:5173  
API Docs: http://localhost:8000/docs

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

## API Endpoints

### `POST /upload`
Upload a PDF document.

**Request:**
```json
{
  "file": "<binary PDF>",
  "collection_name": "my_docs",
  "chunking_strategy": "recursive"
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "collection": "my_docs",
    "chunks": 42,
    "documents": ["doc1.pdf"],
    "total_tokens": 12543
  }
}
```

### `POST /ask`
Ask a question about uploaded documents.

**Request:**
```json
{
  "query": "What is RAG?",
  "collection_name": "my_docs",
  "top_k": 3
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "answer": "RAG (Retrieval-Augmented Generation) is...",
    "cited_chunks": [
      {
        "text": "RAG improves LLM accuracy by...",
        "source": "doc1.pdf",
        "page": 3,
        "chunk_id": "doc1_chunk_5"
      }
    ],
    "retrieval_time_ms": 145,
    "generation_time_ms": 892
  }
}
```

### `GET /collections`
List all available document collections.

**Response:**
```json
{
  "success": true,
  "data": {
    "collections": ["my_docs", "research_papers"]
  }
}
```

## Key Features

✅ **Configurable Chunking** — Choose fixed or recursive strategy per upload  
✅ **Source Attribution** — Every answer includes exact quotes + page numbers  
✅ **ChromaDB Persistence** — Documents survive container restarts  
✅ **Multi-document Support** — Ask across multiple PDFs in one collection  
✅ **Semantic Search** — Find relevant chunks via embeddings, not keyword matching  
✅ **Streaming UI** — Chat-like interface mirrors real-world use  

## Project Journal

See [journal.md](journal.md) for build notes, decisions, and insights for LinkedIn posts.

## Files Overview

```
├── app/
│   ├── main.py             # FastAPI routes (/upload, /ask, /collections)
│   ├── config.py           # Environment settings
│   ├── llm.py              # Gemini client wrapper
│   ├── chromadb.py         # Vector DB initialization
│   ├── document_loader.py  # PDF parsing + chunking
│   ├── rag.py              # RAG pipeline (embed, retrieve, generate)
│   └── schemas.py          # Pydantic models
├── frontend/
│   ├── src/App.jsx         # Main component
│   ├── src/components/
│   │   ├── FileUpload.jsx  # PDF upload zone
│   │   ├── ChatBox.jsx     # Q&A interface
│   │   └── CitationPanel.jsx # Source citations display
│   └── src/api.js          # Backend API calls
├── docker-compose.yml      # Local deployment
└── README.md
```

## Environment Variables

**Required:**
- `GEMINI_API_KEY` — API key from [aistudio.google.com](https://aistudio.google.com)

**Optional:**
- `CHUNKING_STRATEGY` — `fixed` or `recursive` (default: `recursive`)
- `CHUNK_SIZE` — Chunk size in tokens (default: `512`)
- `CHUNK_OVERLAP` — Overlap in tokens (default: `50`)
- `BACKEND_PORT` — FastAPI port (default: `8000`)
- `FRONTEND_PORT` — React dev port (default: `5173`)

## Demo Use Case

1. Upload a research paper (e.g., "Attention Is All You Need")
2. Ask: "What is the transformer architecture?"
3. Get: Exact answer + quotes from the paper + page numbers
4. Ask follow-ups: "How does it compare to RNNs?"
5. Citations help you verify claims and go deeper

## What This Demonstrates

**For AI Architect interviews:**
- ✅ Embeddings: Using Gemini's text-embedding-004
- ✅ Vector Search: ChromaDB semantic retrieval
- ✅ Prompt Engineering: Context + question formatting
- ✅ Error Handling: Graceful fallbacks for malformed PDFs
- ✅ UX Design: Making AI outputs trustworthy via citations
- ✅ Full-stack: Backend + frontend integration

## License

MIT — See [LICENSE](LICENSE)

## Author

Kandeepa Sundaram | AI Architect
