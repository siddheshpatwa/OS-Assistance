"""
rag/embeddings/embedder.py
===========================
Converts text chunks into dense vector embeddings.

WHAT ARE EMBEDDINGS:
  An embedding is a list of numbers (a vector) that represents the
  semantic meaning of a piece of text.

  Example:
    "Python is a programming language" → [0.12, -0.34, 0.89, ...]  (384 numbers)
    "Python is used for coding"        → [0.11, -0.31, 0.91, ...]  (similar!)
    "I love pizza"                     → [-0.45, 0.67, -0.12, ...]  (very different)

  Texts with similar meaning have similar vectors (high cosine similarity).
  This is how semantic search works — find vectors close to the query vector.

WHY all-MiniLM-L6-v2:
  - 384-dimensional embeddings (small = fast)
  - 6 transformer layers (L6 = 6 layers)
  - Trained specifically for semantic similarity tasks
  - ~90MB download
  - Runs fast on CPU
  - Excellent quality for its size

HOW SENTENCE-TRANSFORMERS WORKS:
  1. Tokenize text → token IDs
  2. Run through transformer → token embeddings (one per token)
  3. Mean pooling → single vector (average all token embeddings)
  4. Normalize → unit vector (length = 1, enables cosine similarity via dot product)

BATCH PROCESSING:
  We embed multiple chunks at once (batch) for efficiency.
  GPU: batch of 64 is fast. CPU: batch of 8-16 is reasonable.
  Larger batches use more RAM but fewer forward passes.
"""

import time
from typing import List, Dict, Any, Optional

import numpy as np

from config.settings import settings
from debug.logger import console_log


class Embedder:
    """
    Generates embeddings for text using sentence-transformers.

    USAGE:
        embedder = Embedder()
        embedder.load()  # Load model once

        # Embed a query
        query_vec = embedder.embed_query("What is Python?")

        # Embed multiple chunks
        chunk_vecs = embedder.embed_chunks(chunks)
    """

    def __init__(self):
        self._model = None
        self._model_name = settings.rag.embedding_model
        self._is_loaded = False
        self._embedding_dim: Optional[int] = None

    def load(self) -> None:
        """
        Load the embedding model.
        Called once at startup (or lazily on first use).
        """
        if self._is_loaded:
            return

        console_log.info(f"Loading embedding model: {self._model_name}")
        start = time.time()

        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self._model_name)
            # Get embedding dimension by encoding a test string
            test_vec = self._model.encode("test", convert_to_numpy=True)
            self._embedding_dim = len(test_vec)
            self._is_loaded = True
            elapsed = time.time() - start
            console_log.info(
                f"Embedding model loaded in {elapsed:.1f}s. "
                f"Dimension: {self._embedding_dim}"
            )
        except ImportError:
            raise ImportError(
                "sentence-transformers not installed. "
                "Run: pip install sentence-transformers"
            )

    def _ensure_loaded(self):
        """Lazy load — load model on first use if not already loaded."""
        if not self._is_loaded:
            self.load()

    def embed_query(self, query: str) -> np.ndarray:
        """
        Embed a single query string.

        Returns:
            numpy array of shape (embedding_dim,) — a 1D vector

        WHY SEPARATE FROM embed_chunks:
          Queries are single strings. Chunks are batches.
          Some models use different prompts for queries vs documents
          (e.g., "query: " prefix for asymmetric retrieval).
          Keeping them separate allows this optimization later.
        """
        self._ensure_loaded()
        vector = self._model.encode(
            query,
            convert_to_numpy=True,
            normalize_embeddings=True,  # Unit vector → cosine sim = dot product
        )
        return vector.astype(np.float32)

    def embed_chunks(self, chunks: List[Dict[str, Any]]) -> List[np.ndarray]:
        """
        Embed a list of chunk dicts.

        Args:
            chunks: List of chunk dicts (from TextChunker), each with "text" key

        Returns:
            List of numpy arrays, one per chunk, shape (embedding_dim,)

        BATCH PROCESSING:
          All chunks are embedded in one batch call for efficiency.
          show_progress_bar=True displays a tqdm progress bar for large batches.
        """
        self._ensure_loaded()

        if not chunks:
            return []

        texts = [chunk["text"] for chunk in chunks]

        console_log.info(f"Embedding {len(texts)} chunks...")
        start = time.time()

        # encode() handles batching internally
        # batch_size controls how many texts are processed at once
        vectors = self._model.encode(
            texts,
            batch_size=16,           # Process 16 chunks at a time
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > 20,  # Show progress for large batches
        )

        elapsed = time.time() - start
        console_log.info(
            f"Embedded {len(texts)} chunks in {elapsed:.1f}s "
            f"({elapsed/len(texts)*1000:.0f}ms per chunk)"
        )

        return [v.astype(np.float32) for v in vectors]

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """
        Embed a list of raw strings.

        Returns:
            numpy array of shape (n_texts, embedding_dim)
        """
        self._ensure_loaded()
        vectors = self._model.encode(
            texts,
            batch_size=16,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return vectors.astype(np.float32)

    @property
    def embedding_dim(self) -> int:
        self._ensure_loaded()
        return self._embedding_dim

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded


# Singleton
embedder = Embedder()
