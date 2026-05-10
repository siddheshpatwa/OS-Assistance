"""
rag/pipeline.py
================
Orchestrates the full document ingestion pipeline.

INGESTION PIPELINE:
  Upload file → Load text → Chunk → Embed → Store in FAISS → Save to disk

  This is the "write" side of RAG.
  The "read" side is retriever.py.

DOCUMENT REGISTRY:
  We keep a simple JSON registry of all uploaded documents.
  This lets us list documents, check for duplicates, and delete them.
  Stored at: data/faiss_index/documents.json

  Each entry:
  {
    "doc_id": "abc123",
    "filename": "report.pdf",
    "file_type": "pdf",
    "char_count": 45000,
    "chunk_count": 47,
    "uploaded_at": "2024-01-15T10:30:00",
    "metadata": {...}
  }
"""

import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from config.settings import settings
from debug.logger import console_log
from rag.ingestion.document_loader import document_loader
from rag.chunking.text_chunker import text_chunker
from rag.embeddings.embedder import embedder
from vectorstore.faiss_store import vector_store


REGISTRY_FILE = "documents.json"


class RAGPipeline:
    """
    Full document ingestion pipeline: file → FAISS index.

    USAGE:
        pipeline = RAGPipeline()
        pipeline.initialize()  # Load embedder + vector store

        # Ingest a file from disk
        result = pipeline.ingest_file("/path/to/document.pdf")

        # Ingest from bytes (API upload)
        result = pipeline.ingest_bytes(file_bytes, "document.pdf")
    """

    def __init__(self):
        self._registry: Dict[str, Dict] = {}
        self._registry_path = settings.faiss_index_dir / REGISTRY_FILE
        self._initialized = False

    def initialize(self) -> None:
        """
        Initialize the RAG pipeline.
        Loads the embedding model and FAISS index.
        Called once at server startup.
        """
        if self._initialized:
            return

        console_log.info("Initializing RAG pipeline...")

        # Load embedding model
        embedder.load()

        # Load or create FAISS index
        vector_store.load_or_create(embedding_dim=embedder.embedding_dim)

        # Load document registry
        self._load_registry()

        self._initialized = True
        stats = vector_store.get_stats()
        console_log.info(
            f"RAG pipeline ready: {stats['total_chunks']} chunks, "
            f"{stats['unique_documents']} documents"
        )

    def ingest_file(self, file_path: str | Path) -> Dict[str, Any]:
        """
        Ingest a document from disk into the RAG system.

        Returns:
            {
              "doc_id": str,
              "filename": str,
              "chunk_count": int,
              "char_count": int,
              "duration_ms": float,
              "status": "success"
            }
        """
        path = Path(file_path)
        doc_id = self._generate_doc_id(path.name)

        # Check for duplicate
        if doc_id in self._registry:
            console_log.warning(f"Document already ingested: {path.name}")
            return {
                "doc_id": doc_id,
                "filename": path.name,
                "status": "already_exists",
                "chunk_count": self._registry[doc_id].get("chunk_count", 0),
            }

        start = time.time()

        # Load → Chunk → Embed → Store
        document = document_loader.load(path)
        chunks = text_chunker.chunk_document(document, doc_id)
        vectors = embedder.embed_chunks(chunks)
        vector_store.add_chunks(chunks, vectors)
        vector_store.save()

        # Register document
        duration_ms = (time.time() - start) * 1000
        entry = {
            "doc_id": doc_id,
            "filename": path.name,
            "file_type": document["metadata"].get("file_type", "unknown"),
            "char_count": document["metadata"].get("char_count", 0),
            "chunk_count": len(chunks),
            "uploaded_at": datetime.now().isoformat(),
            "metadata": document["metadata"],
        }
        self._registry[doc_id] = entry
        self._save_registry()

        console_log.info(
            f"Ingested '{path.name}': {len(chunks)} chunks in {duration_ms:.0f}ms"
        )

        return {**entry, "duration_ms": round(duration_ms, 2), "status": "success"}

    def ingest_bytes(self, content: bytes, filename: str) -> Dict[str, Any]:
        """
        Ingest a document from raw bytes (used by the upload API endpoint).

        Saves the file to uploads/ then ingests it.
        """
        # Save to uploads directory
        upload_path = settings.uploads_dir / filename
        # Handle duplicate filenames
        if upload_path.exists():
            stem = upload_path.stem
            suffix = upload_path.suffix
            counter = 1
            while upload_path.exists():
                upload_path = settings.uploads_dir / f"{stem}_{counter}{suffix}"
                counter += 1

        upload_path.write_bytes(content)
        console_log.info(f"Saved upload: {upload_path}")

        # Ingest from the saved file
        return self.ingest_file(upload_path)

    def list_documents(self) -> List[Dict[str, Any]]:
        """Return all registered documents."""
        return list(self._registry.values())

    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific document's metadata."""
        return self._registry.get(doc_id)

    def delete_document(self, doc_id: str) -> Dict[str, Any]:
        """
        Remove a document from the index and registry.

        NOTE: This rebuilds the FAISS index without the deleted document's chunks.
        For large indexes, this can be slow. A production system would use
        a more sophisticated deletion strategy.
        """
        if doc_id not in self._registry:
            return {"status": "not_found", "doc_id": doc_id}

        doc_info = self._registry[doc_id]
        filename = doc_info.get("filename", doc_id)

        # Remove from vector store
        removed = vector_store.delete_by_doc_id(doc_id)

        # Remove from registry
        del self._registry[doc_id]
        self._save_registry()

        # Remove uploaded file if it exists
        upload_path = settings.uploads_dir / filename
        if upload_path.exists():
            upload_path.unlink()
            console_log.info(f"Deleted upload file: {filename}")

        console_log.info(f"Deleted document: {filename} ({removed} chunks removed)")

        return {
            "status": "deleted",
            "doc_id": doc_id,
            "filename": filename,
            "chunks_removed": removed,
        }

    def _generate_doc_id(self, filename: str) -> str:
        """Generate a stable doc_id from the filename."""
        return hashlib.md5(filename.encode()).hexdigest()[:12]

    def _load_registry(self) -> None:
        """Load document registry from disk."""
        if self._registry_path.exists():
            with open(self._registry_path, "r", encoding="utf-8") as f:
                self._registry = json.load(f)
            console_log.info(f"Loaded document registry: {len(self._registry)} documents")
        else:
            self._registry = {}

    def _save_registry(self) -> None:
        """Save document registry to disk."""
        self._registry_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._registry_path, "w", encoding="utf-8") as f:
            json.dump(self._registry, f, indent=2, ensure_ascii=False)


# Singleton
rag_pipeline = RAGPipeline()
