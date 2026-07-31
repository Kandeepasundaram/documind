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


chroma_db = ChromaDB()
