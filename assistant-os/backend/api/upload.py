"""
api/upload.py
=============
Document upload and management endpoints.

ENDPOINTS:
  POST   /upload              ← Upload a document for RAG
  GET    /documents           ← List all uploaded documents
  GET    /documents/{doc_id}  ← Get a specific document's info
  DELETE /documents/{doc_id}  ← Remove a document
  GET    /search              ← Search the knowledge base directly
"""

from typing import List, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

from config.settings import settings
from debug.logger import console_log
from rag.pipeline import rag_pipeline
from rag.retrieval.retriever import rag_retriever


router = APIRouter(tags=["Documents & RAG"])


# ─────────────────────────────────────────────
# Response models
# ─────────────────────────────────────────────

class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    status: str
    chunk_count: int = 0
    char_count: int = 0
    duration_ms: float = 0.0
    message: str = ""


class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    file_type: str = ""
    char_count: int = 0
    chunk_count: int = 0
    uploaded_at: str = ""


class SearchResult(BaseModel):
    text: str
    source: str
    score: float
    chunk_id: str
    chunk_index: int


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total_found: int


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@router.post(
    "/upload",
    response_model=UploadResponse,
    summary="Upload a document to the knowledge base",
    description=(
        "Upload a PDF, TXT, or CSV file. The document will be chunked, "
        "embedded, and stored in the FAISS vector index for RAG retrieval."
    ),
)
async def upload_document(
    file: UploadFile = File(..., description="PDF, TXT, or CSV file"),
) -> UploadResponse:
    """
    Upload and ingest a document.

    WHAT HAPPENS:
      1. Receive file bytes
      2. Validate file type
      3. Save to uploads/ directory
      4. Extract text (PDF/TXT/CSV)
      5. Split into chunks
      6. Generate embeddings
      7. Store in FAISS index
      8. Register in document registry

    SUPPORTED TYPES: .pdf, .txt, .csv, .md
    MAX SIZE: No hard limit, but large files take longer to process.
    """
    # Validate file type
    filename = file.filename or "unknown"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    allowed = {".pdf", ".txt", ".csv", ".md"}
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Allowed: {', '.join(allowed)}"
        )

    # Read file content
    content = await file.read()

    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    console_log.info(f"Upload received: {filename} ({len(content)} bytes)")

    try:
        result = rag_pipeline.ingest_bytes(content, filename)

        if result["status"] == "already_exists":
            return UploadResponse(
                doc_id=result["doc_id"],
                filename=filename,
                status="already_exists",
                chunk_count=result.get("chunk_count", 0),
                message="Document already in knowledge base. Delete it first to re-upload.",
            )

        return UploadResponse(
            doc_id=result["doc_id"],
            filename=filename,
            status="success",
            chunk_count=result["chunk_count"],
            char_count=result["char_count"],
            duration_ms=result["duration_ms"],
            message=f"Successfully ingested {result['chunk_count']} chunks",
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        console_log.error(f"Upload error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@router.get(
    "/documents",
    response_model=List[DocumentInfo],
    summary="List all documents in the knowledge base",
)
async def list_documents() -> List[DocumentInfo]:
    """Returns metadata for all uploaded documents."""
    docs = rag_pipeline.list_documents()
    return [
        DocumentInfo(
            doc_id=d["doc_id"],
            filename=d["filename"],
            file_type=d.get("file_type", ""),
            char_count=d.get("char_count", 0),
            chunk_count=d.get("chunk_count", 0),
            uploaded_at=d.get("uploaded_at", ""),
        )
        for d in docs
    ]


@router.get(
    "/documents/{doc_id}",
    response_model=DocumentInfo,
    summary="Get a specific document's info",
)
async def get_document(doc_id: str) -> DocumentInfo:
    """Returns metadata for a specific document."""
    doc = rag_pipeline.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")

    return DocumentInfo(
        doc_id=doc["doc_id"],
        filename=doc["filename"],
        file_type=doc.get("file_type", ""),
        char_count=doc.get("char_count", 0),
        chunk_count=doc.get("chunk_count", 0),
        uploaded_at=doc.get("uploaded_at", ""),
    )


@router.delete(
    "/documents/{doc_id}",
    summary="Remove a document from the knowledge base",
)
async def delete_document(doc_id: str):
    """
    Removes a document and all its chunks from the vector index.

    NOTE: This rebuilds the FAISS index, which may take a moment
    for large knowledge bases.
    """
    result = rag_pipeline.delete_document(doc_id)

    if result["status"] == "not_found":
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")

    return result


@router.get(
    "/search",
    response_model=SearchResponse,
    summary="Search the knowledge base",
    description=(
        "Perform a semantic search over uploaded documents. "
        "Returns the most relevant text chunks for your query."
    ),
)
async def search_knowledge_base(
    q: str = Query(..., min_length=1, description="Search query"),
    top_k: int = Query(default=4, ge=1, le=20, description="Number of results"),
    threshold: float = Query(default=0.3, ge=0.0, le=1.0, description="Min similarity score"),
) -> SearchResponse:
    """
    Semantic search over the knowledge base.

    This is the same retrieval used internally during chat.
    Use this to:
      - Test if your documents are indexed correctly
      - Debug why the assistant isn't finding relevant information
      - Explore what's in the knowledge base
    """
    if not rag_retriever.is_available():
        return SearchResponse(
            query=q,
            results=[],
            total_found=0,
        )

    chunks = rag_retriever.retrieve(q, top_k=top_k, score_threshold=threshold)

    results = [
        SearchResult(
            text=c["text"],
            source=c.get("metadata", {}).get("filename", "unknown"),
            score=c["score"],
            chunk_id=c.get("chunk_id", ""),
            chunk_index=c.get("chunk_index", 0),
        )
        for c in chunks
    ]

    return SearchResponse(query=q, results=results, total_found=len(results))
