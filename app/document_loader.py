import logging
import os
from typing import List, Literal
from pypdf import PdfReader
from app.config import settings
from app.errors import ValidationError

logger = logging.getLogger(__name__)


class Chunk:
    """Represents a text chunk with metadata."""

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

    def to_dict(self):
        return {
            "text": self.text,
            "source": self.source,
            "page": self.page,
            "chunk_id": self.chunk_id,
            "start_idx": self.start_idx,
            "end_idx": self.end_idx,
        }


class PDFLoader:
    """Load and chunk PDF documents."""

    def __init__(
        self,
        chunk_size: int = settings.CHUNK_SIZE,
        chunk_overlap: int = settings.CHUNK_OVERLAP,
        strategy: str = settings.CHUNKING_STRATEGY,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.strategy = strategy
        if strategy not in ["fixed", "recursive"]:
            raise ValueError(f"Unknown strategy: {strategy}")
        logger.info(
            f"PDFLoader initialized: strategy={strategy}, "
            f"chunk_size={chunk_size}, overlap={chunk_overlap}"
        )

    def load_pdf(self, file_path: str) -> List[Chunk]:
        """Load PDF and return chunks."""
        if not os.path.exists(file_path):
            raise ValidationError(f"File not found: {file_path}")

        try:
            reader = PdfReader(file_path)
            filename = os.path.basename(file_path)
            all_chunks = []

            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if not text or text.strip() == "":
                    logger.warning(f"Empty page: {filename} page {page_num + 1}")
                    continue

                chunks = self._chunk_text(
                    text, filename, page_num, len(all_chunks)
                )
                all_chunks.extend(chunks)

            logger.info(
                f"Loaded {filename}: {len(reader.pages)} pages, "
                f"{len(all_chunks)} chunks"
            )
            return all_chunks

        except Exception as e:
            logger.error(f"Failed to load PDF {file_path}: {e}")
            raise ValidationError(f"Failed to parse PDF: {str(e)}")

    def _chunk_text(
        self, text: str, source: str, page: int, chunk_offset: int
    ) -> List[Chunk]:
        """Chunk text using selected strategy."""
        if self.strategy == "fixed":
            return self._fixed_size_chunking(text, source, page, chunk_offset)
        else:
            return self._recursive_chunking(text, source, page, chunk_offset)

    def _fixed_size_chunking(
        self, text: str, source: str, page: int, chunk_offset: int
    ) -> List[Chunk]:
        """Split into fixed-size chunks with overlap."""
        tokens = text.split()
        chunks = []
        chunk_idx = 0

        for i in range(0, len(tokens), self.chunk_size - self.chunk_overlap):
            end_idx = min(i + self.chunk_size, len(tokens))
            chunk_text = " ".join(tokens[i:end_idx])

            if len(chunk_text.strip()) < 10:
                continue

            chunk_id = f"{source.replace('.pdf', '')}_chunk_{chunk_offset + chunk_idx}"
            chunk = Chunk(
                text=chunk_text,
                source=source,
                page=page + 1,
                chunk_id=chunk_id,
                start_idx=i,
                end_idx=end_idx,
            )
            chunks.append(chunk)
            chunk_idx += 1

        return chunks

    def _recursive_chunking(
        self, text: str, source: str, page: int, chunk_offset: int
    ) -> List[Chunk]:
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

            if current_tokens + para_tokens > self.chunk_size:
                if current_chunk_text.strip():
                    chunk_id = (
                        f"{source.replace('.pdf', '')}_chunk_{chunk_offset + chunk_idx}"
                    )
                    chunk = Chunk(
                        text=current_chunk_text.strip(),
                        source=source,
                        page=page + 1,
                        chunk_id=chunk_id,
                    )
                    chunks.append(chunk)
                    chunk_idx += 1

                    if self.chunk_overlap > 0:
                        sentence_tokens = current_chunk_text.split(".")
                        overlap_text = " ".join(
                            sentence_tokens[-(self.chunk_overlap // 50) :]
                        )
                        current_chunk_text = overlap_text
                        current_tokens = len(overlap_text.split())
                    else:
                        current_chunk_text = ""
                        current_tokens = 0

            current_chunk_text += " " + para
            current_tokens += para_tokens

        if current_chunk_text.strip():
            chunk_id = (
                f"{source.replace('.pdf', '')}_chunk_{chunk_offset + chunk_idx}"
            )
            chunk = Chunk(
                text=current_chunk_text.strip(),
                source=source,
                page=page + 1,
                chunk_id=chunk_id,
            )
            chunks.append(chunk)

        return chunks
