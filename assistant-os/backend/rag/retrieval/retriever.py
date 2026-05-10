"""
rag/retrieval/retriever.py
===========================
Orchestrates the full RAG retrieval pipeline.

THE FULL RAG FLOW:
  User asks: "What is the refund policy?"

  1. EMBED QUERY:
     "What is the refund policy?" → [0.12, -0.34, ...] (384-dim vector)

  2. VECTOR SEARCH:
     Compare query vector to all stored chunk vectors
     → Top 4 most similar chunks returned

  3. FORMAT CONTEXT:
     Combine chunk texts into a readable context block

  4. INJECT INTO PROMPT:
     System prompt + context block + user question → LLM

  5. LLM GENERATES ANSWER:
     "According to the policy, refunds must be requested within 30 days..."

WHY THIS WORKS:
  The embedding model learned that "refund policy" and "return policy"
  and "money back guarantee" are semantically similar.
  So even if the document uses different words, the right chunks are found.

RETRIEVAL QUALITY TIPS:
  - More chunks (top_k=6) = more context but longer prompt
  - Higher threshold (0.5) = only very relevant chunks
  - Lower threshold (0.2) = more chunks but some may be irrelevant
  - Chunk size matters: too small = no context, too large = noisy
"""

from typing import List, Dict, Any, Optional

from config.settings import settings
from debug.logger import debug_logger, console_log
from rag.embeddings.embedder import embedder
from vectorstore.faiss_store import vector_store


class RAGRetriever:
    """
    Retrieves relevant document chunks for a given query.

    USAGE:
        retriever = RAGRetriever()

        # Get relevant chunks
        chunks = retriever.retrieve("What is the refund policy?")

        # Get formatted context string for LLM prompt
        context = retriever.get_context_string("What is the refund policy?")
    """

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Find the most relevant chunks for a query.

        Args:
            query: The user's question or search query
            top_k: Max number of chunks to return
            score_threshold: Min similarity score (0.0 to 1.0)

        Returns:
            List of chunk dicts with "score" field, sorted by relevance
        """
        if not vector_store.is_loaded or vector_store.total_chunks == 0:
            console_log.debug("RAG: No documents in index, skipping retrieval")
            return []

        # Embed the query
        query_vector = embedder.embed_query(query)

        # Search the vector store
        results = vector_store.search(
            query_vector=query_vector,
            top_k=top_k or settings.rag.top_k_results,
            score_threshold=score_threshold,
        )

        # Log for observability
        debug_logger.log_rag_chunks(results)

        if results:
            console_log.info(
                f"RAG retrieved {len(results)} chunks. "
                f"Top score: {results[0]['score']:.3f}"
            )
        else:
            console_log.info("RAG: No relevant chunks found above threshold")

        return results

    def get_context_string(
        self,
        query: str,
        top_k: Optional[int] = None,
    ) -> Optional[str]:
        """
        Retrieve chunks and format them as a context string for the LLM prompt.

        Returns:
            Formatted context string, or None if no relevant chunks found.

        FORMAT:
            [Source: document.pdf | Score: 0.87]
            The refund policy states that customers must submit...

            [Source: faq.txt | Score: 0.72]
            Returns are accepted within 30 days of purchase...
        """
        chunks = self.retrieve(query, top_k=top_k)

        if not chunks:
            return None

        context_parts = []
        for chunk in chunks:
            source = chunk.get("metadata", {}).get("filename", "unknown")
            score = chunk.get("score", 0)
            text = chunk.get("text", "")

            context_parts.append(
                f"[Source: {source} | Relevance: {score:.2f}]\n{text}"
            )

        return "\n\n".join(context_parts)

    def is_available(self) -> bool:
        """Check if RAG is ready (embedder loaded + documents in index)."""
        return (
            embedder.is_loaded
            and vector_store.is_loaded
            and vector_store.total_chunks > 0
        )


# Singleton
rag_retriever = RAGRetriever()
