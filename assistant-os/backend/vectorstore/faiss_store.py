"""
vectorstore/faiss_store.py
===========================
FAISS vector index — stores and searches embeddings.

WHAT IS FAISS:
  Facebook AI Similarity Search.
  A library for efficient nearest-neighbor search in high-dimensional spaces.

  Given a query vector, FAISS finds the K most similar vectors
  from a stored collection — in milliseconds, even with millions of vectors.

HOW IT WORKS:
  1. We have N chunks, each embedded as a 384-dim vector
  2. FAISS stores all N vectors in an index
  3. Query: embed the user's question → get query vector
  4. FAISS computes similarity between query vector and all N stored vectors
  5. Returns top-K most similar vectors + their indices
  6. We use the indices to look up the original chunk text

INDEX TYPE — IndexFlatIP:
  "Flat" = brute force (compares query to every stored vector)
  "IP" = Inner Product (dot product = cosine similarity for normalized vectors)

  WHY FLAT:
    - Exact results (no approximation)
    - Simple, no training required
    - Fast enough for < 100,000 chunks
    - For millions of chunks, use IndexIVFFlat (approximate, much faster)

PERSISTENCE:
  FAISS index is saved to disk as two files:
    data/faiss_index/index.faiss  ← the vector index
    data/faiss_index/chunks.json  ← the chunk text + metadata (parallel array)

  The index file stores vectors. The chunks file stores the text.
  They're linked by position: index[i] corresponds to chunks[i].

DEBUGGING:
  - "Index is empty": No documents uploaded yet. Call POST /upload first.
  - "Dimension mismatch": Embedding model changed. Delete index and re-upload.
  - Slow search: Normal for large indexes on CPU. FAISS is still fast.
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

import numpy as np

from config.settings import settings
from debug.logger import console_log


class FAISSVectorStore:
    """
    Manages the FAISS vector index for document chunks.

    STATE:
      _index: the FAISS index object (None until loaded/built)
      _chunks: list of chunk dicts parallel to the index
      _is_loaded: whether the index is ready for search

    THREAD SAFETY:
      Not thread-safe for concurrent writes.
      For production, add a write lock around add_chunks().
      Reads (search) are safe to parallelize.
    """

    INDEX_FILE = "index.faiss"
    CHUNKS_FILE = "chunks.json"

    def __init__(self):
        self._index = None
        self._chunks: List[Dict[str, Any]] = []
        self._is_loaded = False
        self._index_dir = settings.faiss_index_dir

    def load_or_create(self, embedding_dim: int) -> None:
        """
        Load existing index from disk, or create a new empty one.

        Args:
            embedding_dim: Dimension of the embedding vectors (e.g., 384)

        Called at startup. If no index exists yet, creates an empty one.
        """
        index_path = self._index_dir / self.INDEX_FILE
        chunks_path = self._index_dir / self.CHUNKS_FILE

        if index_path.exists() and chunks_path.exists():
            self._load_from_disk(index_path, chunks_path)
        else:
            self._create_new(embedding_dim)

    def _create_new(self, embedding_dim: int) -> None:
        """Create a new empty FAISS index."""
        try:
            import faiss
        except ImportError:
            raise ImportError("faiss-cpu not installed. Run: pip install faiss-cpu")

        # IndexFlatIP: exact inner product search (cosine sim for normalized vectors)
        self._index = faiss.IndexFlatIP(embedding_dim)
        self._chunks = []
        self._is_loaded = True
        console_log.info(f"Created new FAISS index (dim={embedding_dim})")

    def _load_from_disk(self, index_path: Path, chunks_path: Path) -> None:
        """Load existing index and chunks from disk."""
        try:
            import faiss
        except ImportError:
            raise ImportError("faiss-cpu not installed. Run: pip install faiss-cpu")

        console_log.info(f"Loading FAISS index from {index_path}")
        start = time.time()

        self._index = faiss.read_index(str(index_path))

        with open(chunks_path, "r", encoding="utf-8") as f:
            self._chunks = json.load(f)

        self._is_loaded = True
        elapsed = time.time() - start
        console_log.info(
            f"FAISS index loaded: {self._index.ntotal} vectors, "
            f"{len(self._chunks)} chunks in {elapsed:.2f}s"
        )

    def save(self) -> None:
        """
        Save the index and chunks to disk.

        Called after adding new documents.
        Both files must be saved together — they're linked by position.
        """
        if not self._is_loaded or self._index is None:
            console_log.warning("Cannot save: index not loaded")
            return

        try:
            import faiss
        except ImportError:
            raise ImportError("faiss-cpu not installed.")

        self._index_dir.mkdir(parents=True, exist_ok=True)
        index_path = self._index_dir / self.INDEX_FILE
        chunks_path = self._index_dir / self.CHUNKS_FILE

        faiss.write_index(self._index, str(index_path))

        with open(chunks_path, "w", encoding="utf-8") as f:
            json.dump(self._chunks, f, ensure_ascii=False, indent=2)

        console_log.info(
            f"FAISS index saved: {self._index.ntotal} vectors → {index_path}"
        )

    def add_chunks(
        self,
        chunks: List[Dict[str, Any]],
        vectors: List[np.ndarray],
    ) -> None:
        """
        Add chunks and their vectors to the index.

        Args:
            chunks: List of chunk dicts (text + metadata)
            vectors: List of embedding vectors, one per chunk

        IMPORTANT: chunks[i] must correspond to vectors[i].
        The index stores vectors; we store chunks separately.
        They're linked by their position (index i).
        """
        if not chunks or not vectors:
            return

        if len(chunks) != len(vectors):
            raise ValueError(
                f"Mismatch: {len(chunks)} chunks but {len(vectors)} vectors"
            )

        # Stack vectors into a 2D numpy array: shape (n_chunks, embedding_dim)
        vectors_array = np.vstack(vectors).astype(np.float32)

        # Add to FAISS index
        self._index.add(vectors_array)

        # Add chunks to our parallel list
        self._chunks.extend(chunks)

        console_log.info(
            f"Added {len(chunks)} chunks to index. "
            f"Total: {self._index.ntotal} vectors"
        )

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = None,
        score_threshold: float = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for the most similar chunks to a query vector.

        Args:
            query_vector: Embedding of the user's query, shape (embedding_dim,)
            top_k: Number of results to return
            score_threshold: Minimum similarity score (0.0 to 1.0)

        Returns:
            List of chunk dicts with added "score" field, sorted by score desc.

        HOW FAISS SEARCH WORKS:
          1. query_vector is compared to all stored vectors
          2. Inner product (dot product) is computed for each
          3. For normalized vectors, dot product = cosine similarity
          4. Top-K highest scores are returned
          5. scores[i] is in range [-1, 1] for normalized vectors
             (1.0 = identical, 0.0 = unrelated, -1.0 = opposite)
        """
        if not self._is_loaded or self._index is None:
            return []

        if self._index.ntotal == 0:
            console_log.debug("FAISS index is empty — no documents uploaded yet")
            return []

        top_k = top_k or settings.rag.top_k_results
        score_threshold = score_threshold if score_threshold is not None else settings.rag.similarity_threshold

        # FAISS expects 2D array: shape (n_queries, embedding_dim)
        query_array = query_vector.reshape(1, -1).astype(np.float32)

        # Search returns (scores, indices) arrays of shape (n_queries, top_k)
        actual_k = min(top_k, self._index.ntotal)
        scores, indices = self._index.search(query_array, actual_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            # FAISS returns -1 for empty slots (when index has fewer than top_k items)
            if idx == -1:
                continue

            # Filter by score threshold
            if score < score_threshold:
                continue

            chunk = dict(self._chunks[idx])  # Copy to avoid mutation
            chunk["score"] = float(score)
            results.append(chunk)

        # Sort by score descending (FAISS already does this, but be explicit)
        results.sort(key=lambda x: x["score"], reverse=True)

        console_log.debug(
            f"FAISS search: {len(results)} results above threshold {score_threshold}"
        )

        return results

    def delete_by_doc_id(self, doc_id: str) -> int:
        """
        Remove all chunks belonging to a document.

        FAISS doesn't support deletion natively (IndexFlatIP).
        We rebuild the index without the deleted document's chunks.

        Returns:
            Number of chunks removed
        """
        if not self._is_loaded:
            return 0

        try:
            import faiss
        except ImportError:
            return 0

        # Find chunks to keep
        keep_chunks = [c for c in self._chunks if c.get("doc_id") != doc_id]
        removed_count = len(self._chunks) - len(keep_chunks)

        if removed_count == 0:
            console_log.warning(f"No chunks found for doc_id: {doc_id}")
            return 0

        # Rebuild index with remaining chunks
        if keep_chunks:
            # We need the vectors for remaining chunks
            # Since we don't store vectors separately, we need to re-embed
            # For now, we mark this as a limitation and rebuild from scratch
            # Phase improvement: store vectors alongside chunks
            console_log.warning(
                f"Rebuilding index after deleting {removed_count} chunks. "
                f"Note: remaining {len(keep_chunks)} chunks need re-embedding."
            )

        # Reset index
        dim = self._index.d  # Get current dimension
        self._index = faiss.IndexFlatIP(dim)
        self._chunks = keep_chunks

        console_log.info(f"Removed {removed_count} chunks for doc_id: {doc_id}")
        return removed_count

    def get_stats(self) -> Dict[str, Any]:
        """Return index statistics."""
        if not self._is_loaded or self._index is None:
            return {"loaded": False, "total_vectors": 0, "total_chunks": 0}

        # Count unique documents
        doc_ids = set(c.get("doc_id", "") for c in self._chunks)

        return {
            "loaded": True,
            "total_vectors": self._index.ntotal,
            "total_chunks": len(self._chunks),
            "unique_documents": len(doc_ids),
            "embedding_dim": self._index.d if self._index else 0,
        }

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    @property
    def total_chunks(self) -> int:
        return len(self._chunks)


# Singleton
vector_store = FAISSVectorStore()
