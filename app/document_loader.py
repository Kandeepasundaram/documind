import logging
import os

from pypdf import PdfReader

from app.config import settings
from app.errors import ValidationError

logger = logging.getLogger(__name__)


class Chunk:
    """A text chunk with source metadata."""

    def __init__(
        self,
        text: str,
        source: str,
        page: int,
        chunk_id: str,
        start_idx: int = 0,
        end_idx: int = 0,
    ):
        self.text = text
        self.source = source
        self.page = page
        self.chunk_id = chunk_id
        self.start_idx = start_idx
        self.end_idx = end_idx


class PDFLoader:
    """Load and chunk PDF documents."""

    def __init__(
        self,
        chunk_size: int = settings.CHUNK_SIZE,
        chunk_overlap: int = settings.CHUNK_OVERLAP,
        strategy: str = settings.CHUNKING_STRATEGY,
    ):
        if strategy not in ("fixed", "recursive"):
            raise ValueError(f"Unknown strategy: {strategy}")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.strategy = strategy
        logger.info(f"PDFLoader initialized: strategy={strategy}, chunk_size={chunk_size}, overlap={chunk_overlap}")

    def load_pdf(self, file_path: str) -> list[Chunk]:
        """Parse a PDF file into chunks."""
        if not os.path.exists(file_path):
            raise ValidationError(f"File not found: {file_path}")

        try:
            reader = PdfReader(file_path)
        except Exception as e:
            logger.error(f"Failed to load PDF {file_path}: {e}")
            raise ValidationError(f"Failed to parse PDF: {e}") from e

        filename = os.path.basename(file_path)
        all_chunks = []

        for page_num, page in enumerate(reader.pages):
            text = page.extract_text()
            if not text or not text.strip():
                logger.warning(f"Empty page: {filename} page {page_num + 1}")
                continue

            all_chunks.extend(self._chunk_text(text, filename, page_num, len(all_chunks)))

        logger.info(f"Loaded {filename}: {len(reader.pages)} pages, {len(all_chunks)} chunks")
        return all_chunks

    def _chunk_text(self, text: str, source: str, page: int, chunk_offset: int) -> list[Chunk]:
        """Chunk text using the configured strategy."""
        if self.strategy == "fixed":
            return self._fixed_size_chunking(text, source, page, chunk_offset)
        return self._recursive_chunking(text, source, page, chunk_offset)

    def _fixed_size_chunking(self, text: str, source: str, page: int, chunk_offset: int) -> list[Chunk]:
        """Split into fixed-size chunks with overlap."""
        tokens = text.split()
        chunks = []
        chunk_idx = 0
        stride = max(self.chunk_size - self.chunk_overlap, 1)

        for i in range(0, len(tokens), stride):
            end_idx = min(i + self.chunk_size, len(tokens))
            chunk_text = " ".join(tokens[i:end_idx])

            if len(chunk_text.strip()) < 10:
                continue

            chunk_id = f"{source.replace('.pdf', '')}_chunk_{chunk_offset + chunk_idx}"
            chunks.append(
                Chunk(text=chunk_text, source=source, page=page + 1, chunk_id=chunk_id, start_idx=i, end_idx=end_idx)
            )
            chunk_idx += 1

        return chunks

    def _recursive_chunking(self, text: str, source: str, page: int, chunk_offset: int) -> list[Chunk]:
        """Recursive chunking: paragraphs → sentences → tokens."""
        chunks = []
        chunk_idx = 0

        paragraphs = text.split("\n\n")
        current_chunk_text = ""
        current_tokens = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            para_tokens = len(para.split())

            if current_tokens + para_tokens > self.chunk_size and current_chunk_text.strip():
                chunk_id = f"{source.replace('.pdf', '')}_chunk_{chunk_offset + chunk_idx}"
                chunks.append(Chunk(text=current_chunk_text.strip(), source=source, page=page + 1, chunk_id=chunk_id))
                chunk_idx += 1

                if self.chunk_overlap > 0:
                    sentence_tokens = current_chunk_text.split(".")
                    overlap_text = " ".join(sentence_tokens[-(self.chunk_overlap // 50) :])
                    current_chunk_text = overlap_text
                    current_tokens = len(overlap_text.split())
                else:
                    current_chunk_text = ""
                    current_tokens = 0

            current_chunk_text += " " + para
            current_tokens += para_tokens

        if current_chunk_text.strip():
            chunk_id = f"{source.replace('.pdf', '')}_chunk_{chunk_offset + chunk_idx}"
            chunks.append(Chunk(text=current_chunk_text.strip(), source=source, page=page + 1, chunk_id=chunk_id))

        return chunks
