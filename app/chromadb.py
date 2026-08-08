import logging

import chromadb

from app.config import settings

logger = logging.getLogger(__name__)


class ChromaDB:
    """Wrapper for ChromaDB client."""

    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
        logger.info(f"ChromaDB initialized at {settings.CHROMA_PERSIST_DIR}")

    def get_client(self):
        return self.client

    def get_collection(self, name: str):
        """Get or create a collection."""
        return self.client.get_or_create_collection(name=name)

    def sample_text(self, name: str, max_chars: int = 12000) -> str:
        """Pull document text back out of a collection, spread across the whole document if it's large."""
        result = self.get_collection(name).get(include=["documents"])
        documents = result.get("documents") or []
        if not documents:
            return ""

        combined = "\n\n".join(documents)
        if len(combined) <= max_chars:
            return combined

        stride = max(len(documents) // 20, 1)
        sampled = documents[::stride]
        return "\n\n".join(sampled)[:max_chars]

    def sample_text_for_sources(self, name: str, sources: list[str], max_chars: int = 12000) -> str:
        """Like sample_text but restricted to chunks whose `source` metadata is in `sources`."""
        if not sources:
            return ""
        result = self.get_collection(name).get(where={"source": {"$in": sources}}, include=["documents"])
        documents = result.get("documents") or []
        if not documents:
            return ""

        combined = "\n\n".join(documents)
        if len(combined) <= max_chars:
            return combined

        stride = max(len(documents) // 20, 1)
        sampled = documents[::stride]
        return "\n\n".join(sampled)[:max_chars]


chroma_db = ChromaDB()
