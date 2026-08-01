import logging

import google.generativeai as genai
from langchain_google_genai import GoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from app.config import settings

logger = logging.getLogger(__name__)


class GeminiClient:
    """Wrapper for Gemini client with retry + logging."""

    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.llm = GoogleGenerativeAI(model=settings.GEMINI_MODEL, google_api_key=settings.GEMINI_API_KEY)
        self.embedder = GoogleGenerativeAIEmbeddings(
            model=settings.EMBEDDING_MODEL, google_api_key=settings.GEMINI_API_KEY
        )
        logger.info(f"GeminiClient initialized: model={settings.GEMINI_MODEL}, embedding={settings.EMBEDDING_MODEL}")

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
