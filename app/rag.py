import logging
import time
from typing import List, Tuple
from app.chromadb import chroma_db
from app.llm import gemini_client
from app.document_loader import Chunk
from app.errors import ChromaError, GeminiError

logger = logging.getLogger(__name__)


class RAGPipeline:
    """RAG pipeline: embed, store, retrieve, and generate answers."""

    def __init__(self, collection_name: str):
        self.collection_name = collection_name
        self.collection = chroma_db.get_collection(collection_name)
        self.embedder = gemini_client.get_embedder()
        self.llm = gemini_client.get_llm()
        logger.info(f"RAGPipeline initialized for collection: {collection_name}")

    def ingest_chunks(self, chunks: List[Chunk]) -> dict:
        """Embed and store chunks in ChromaDB."""
        try:
            if not chunks:
                raise ValueError("No chunks to ingest")

            chunk_texts = [chunk.text for chunk in chunks]
            chunk_ids = [chunk.chunk_id for chunk in chunks]
            metadatas = [
                {
                    "source": chunk.source,
                    "page": chunk.page,
                    "start_idx": chunk.start_idx,
                    "end_idx": chunk.end_idx,
                }
                for chunk in chunks
            ]

            logger.info(f"Embedding {len(chunks)} chunks...")
            embeddings = self.embedder.embed_documents(chunk_texts)

            logger.info(f"Storing {len(chunks)} chunks in ChromaDB...")
            self.collection.add(
                ids=chunk_ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=chunk_texts,
            )

            logger.info(
                f"Ingested {len(chunks)} chunks from "
                f"{len(set(c.source for c in chunks))} documents"
            )
            return {
                "chunks": len(chunks),
                "documents": list(set(c.source for c in chunks)),
            }

        except Exception as e:
            logger.error(f"Error ingesting chunks: {e}")
            raise ChromaError(f"Failed to ingest chunks: {str(e)}")

    def retrieve(self, query: str, top_k: int = 3) -> List[dict]:
        """Retrieve top-k relevant chunks."""
        try:
            start_time = time.time()

            query_embedding = self.embedder.embed_query(query)
            logger.info(f"Query embedded, retrieving top {top_k}...")

            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
            )

            elapsed = (time.time() - start_time) * 1000

            retrieved_chunks = []
            if results and results["documents"] and len(results["documents"]) > 0:
                for i, doc_text in enumerate(results["documents"][0]):
                    metadata = results["metadatas"][0][i]
                    chunk_id = results["ids"][0][i]
                    distance = results["distances"][0][i] if results["distances"] else 0

                    retrieved_chunks.append(
                        {
                            "text": doc_text,
                            "chunk_id": chunk_id,
                            "source": metadata.get("source", "unknown"),
                            "page": metadata.get("page", 0),
                            "distance": distance,
                        }
                    )

            logger.info(f"Retrieved {len(retrieved_chunks)} chunks in {elapsed:.1f}ms")
            return retrieved_chunks, elapsed

        except Exception as e:
            logger.error(f"Error retrieving chunks: {e}")
            raise ChromaError(f"Failed to retrieve chunks: {str(e)}")

    def generate_answer(
        self, query: str, context_chunks: List[dict], temperature: float = 0.7
    ) -> Tuple[str, float]:
        """Generate answer using LLM with retrieved context."""
        try:
            start_time = time.time()

            context_text = "\n\n".join(
                [f"[{c['source']} - p.{c['page']}]\n{c['text']}" for c in context_chunks]
            )

            prompt = f"""You are a helpful assistant. Answer the user's question using only the provided context.
If the answer is not in the context, say "I don't have information about this in the provided documents."

Context:
{context_text}

Question: {query}

Answer:"""

            logger.info(f"Generating answer with {len(context_chunks)} chunks...")
            response = self.llm.invoke(prompt)

            elapsed = (time.time() - start_time) * 1000
            logger.info(f"Answer generated in {elapsed:.1f}ms")

            return response, elapsed

        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            raise GeminiError(f"Failed to generate answer: {str(e)}")

    def ask(
        self, query: str, top_k: int = 3, temperature: float = 0.7
    ) -> dict:
        """Full RAG pipeline: retrieve + generate."""
        try:
            retrieved, retrieval_time = self.retrieve(query, top_k)

            if not retrieved:
                return {
                    "answer": "No relevant documents found.",
                    "cited_chunks": [],
                    "retrieval_time_ms": retrieval_time,
                    "generation_time_ms": 0,
                }

            answer, generation_time = self.generate_answer(
                query, retrieved, temperature
            )

            cited_chunks = [
                {
                    "text": chunk["text"],
                    "source": chunk["source"],
                    "page": chunk["page"],
                    "chunk_id": chunk["chunk_id"],
                }
                for chunk in retrieved
            ]

            return {
                "answer": answer,
                "cited_chunks": cited_chunks,
                "retrieval_time_ms": retrieval_time,
                "generation_time_ms": generation_time,
            }

        except Exception as e:
            logger.error(f"Error in ask pipeline: {e}")
            raise
