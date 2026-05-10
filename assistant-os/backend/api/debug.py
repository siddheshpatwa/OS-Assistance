"""
api/debug.py
============
Observability endpoints — inspect the assistant's internal reasoning.

WHY THIS IS CRITICAL:
  Without these endpoints, the assistant is a black box.
  You send a message, get a response, and have no idea:
    - What prompt was actually sent to the LLM?
    - Were any RAG chunks retrieved? Which ones?
    - What tools were called?
    - Why did the LLM say that?

  These endpoints make everything transparent and debuggable.

ENDPOINTS:
  GET /debug/context   ← Full context of the last request
  GET /debug/logs      ← List recent log files
  GET /debug/logs/{filename} ← Read a specific log file
"""

import json
from pathlib import Path
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from config.settings import settings
from debug.logger import debug_logger


router = APIRouter(
    prefix="/debug",
    tags=["Debug & Observability"],
)


class DebugContext(BaseModel):
    """The full debug context of a request."""
    request_id: str = ""
    timestamp: str = ""
    user_message: str = ""
    system_prompt: str = ""
    conversation_history: List[Dict] = []
    rag_chunks: List[Dict] = []
    tool_calls: List[Dict] = []
    memory_lookups: List[Dict] = []
    final_prompt: str = ""
    llm_response: str = ""
    duration_ms: float = 0
    errors: List[Dict] = []


@router.get(
    "/context",
    response_model=DebugContext,
    summary="Inspect the last request's full context",
    description=(
        "Returns everything that happened during the last chat request: "
        "the exact prompt sent to the LLM, retrieved RAG chunks, tool calls, "
        "memory lookups, and the generated response. "
        "Use this to understand why the assistant responded the way it did."
    ),
)
async def get_last_context() -> DebugContext:
    """
    Returns the full debug context of the most recent request.

    HOW TO USE THIS FOR DEBUGGING:
      1. Send a chat message that gives a bad response
      2. Call GET /debug/context
      3. Look at 'final_prompt' — is the context correct?
      4. Look at 'rag_chunks' — did retrieval find the right content?
      5. Look at 'system_prompt' — is the instruction clear?
      6. Adjust and retry
    """
    context = debug_logger.get_last_context()

    if not context:
        return DebugContext()

    return DebugContext(**context)


@router.get(
    "/logs",
    summary="List recent debug log files",
)
async def list_logs(limit: int = 20) -> Dict:
    """
    Lists the most recent debug log files.
    Each file corresponds to one request.
    """
    log_dir = settings.debug_log_dir

    if not log_dir.exists():
        return {"logs": [], "message": "No logs yet. Send a chat message first."}

    log_files = sorted(log_dir.glob("*.json"), reverse=True)[:limit]

    return {
        "logs": [
            {
                "filename": f.name,
                "size_bytes": f.stat().st_size,
                "modified": f.stat().st_mtime,
            }
            for f in log_files
        ],
        "total": len(list(log_dir.glob("*.json"))),
    }


@router.get(
    "/logs/{filename}",
    summary="Read a specific debug log file",
)
async def read_log(filename: str) -> Dict:
    """
    Returns the full content of a specific debug log file.

    SECURITY NOTE:
      We validate the filename to prevent path traversal attacks.
      Only .json files in the logs directory are accessible.
    """
    # Validate: only allow simple filenames, no path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    if not filename.endswith(".json"):
        raise HTTPException(status_code=400, detail="Only .json log files are accessible")

    log_path = settings.debug_log_dir / filename

    if not log_path.exists():
        raise HTTPException(status_code=404, detail=f"Log file '{filename}' not found")

    with open(log_path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get(
    "/status",
    summary="Check system status",
)
async def get_status() -> Dict:
    """
    Returns the current status of all system components.
    Useful for health checks and understanding what's loaded.
    """
    from models.llm_loader import model_loader

    # Count log files
    log_count = 0
    if settings.debug_log_dir.exists():
        log_count = len(list(settings.debug_log_dir.glob("*.json")))

    # Count uploaded documents
    upload_count = 0
    if settings.uploads_dir.exists():
        upload_count = len([
            f for f in settings.uploads_dir.iterdir()
            if f.is_file() and not f.name.startswith(".")
        ])

    return {
        "components": {
            "llm": {
                "loaded": model_loader.is_loaded,
                "model": model_loader.model_name,
            },
            "rag": {
                "status": "pending (Phase 2)",
                "documents_uploaded": upload_count,
            },
            "memory": {
                "status": "pending (Phase 3)",
            },
            "tools": {
                "status": "pending (Phase 4)",
            },
            "voice": {
                "status": "pending (Phase 5)",
            },
        },
        "storage": {
            "debug_logs": log_count,
            "uploads": upload_count,
            "database": str(settings.database_path),
            "faiss_index": str(settings.faiss_index_dir),
        },
    }
