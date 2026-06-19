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
- [ ] PDF ingestion + chunking (fixed + recursive)
- [ ] ChromaDB embedding + storage
- [ ] /upload endpoint (multipart file)
- [ ] /ask endpoint (retrieval + prompt + citations)
- [ ] React UI (upload, chat, citations)
- [ ] End-to-end testing
- [ ] README + demo GIF

---

## Known Limitations & Future Enhancements

**Current limitations:**
- Single collection at a time (not multi-tenancy)
- No PDF caching (re-parses on each startup)
- Basic LLM prompting (no fine-tuning)

**Future ideas:**
- Support for multiple filetypes (Markdown, DOCX, HTML)
- Query refinement (ask Claude to improve question before search)
- Hybrid search (keyword + semantic)
- PDF metadata extraction (title, author, dates)

---

## Resources & References

- ChromaDB docs: https://docs.trychroma.com/
- Gemini API: https://ai.google.dev/
- RAG patterns: https://arxiv.org/abs/2005.11401

---

*Last updated: 2026-06-20*
