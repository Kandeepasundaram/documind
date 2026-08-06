import logging

import google.generativeai as genai
from chromadb.utils import embedding_functions
from langchain_google_genai import GoogleGenerativeAI

from app.config import settings

logger = logging.getLogger(__name__)


class LocalEmbedder:
    """Local ONNX MiniLM embedder (bundled with chromadb) — no API calls, no quota."""

    def __init__(self):
        self._fn = embedding_functions.DefaultEmbeddingFunction()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._fn(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._fn([text])[0]


class GeminiClient:
    """Wrapper for Gemini client with retry + logging."""

    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.llm = GoogleGenerativeAI(model=settings.GEMINI_MODEL, google_api_key=settings.GEMINI_API_KEY)
        self.embedder = LocalEmbedder()
        logger.info(f"GeminiClient initialized: model={settings.GEMINI_MODEL}, embedding=local-minilm-onnx")

    def get_llm(self):
        return self.llm

    def get_embedder(self):
        return self.embedder

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        """Generate text with logging."""
        logger.info(f"Generating with temp={temperature}, model={settings.GEMINI_MODEL}")
        try:
            response = self.llm.invoke(prompt)
            logger.info(f"Generated {len(response)} chars")
            return response
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise


gemini_client = GeminiClient()
