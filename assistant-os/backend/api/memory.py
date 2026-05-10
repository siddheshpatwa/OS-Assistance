"""
api/memory.py
=============
Memory and workflow management endpoints.

ENDPOINTS:
  POST   /memory/save           ← Save a memory entry
  GET    /memory                ← List all memory entries
  GET    /memory/{key}          ← Get a specific memory entry
  DELETE /memory/{key}          ← Delete a memory entry
  GET    /memory/search         ← Search memory

  POST   /workflows             ← Save a workflow
  GET    /workflows             ← List all workflows
  GET    /workflows/{name}      ← Get a specific workflow
  DELETE /workflows/{name}      ← Delete a workflow

  GET    /sessions              ← List chat sessions
  DELETE /sessions/{session_id} ← Delete a session
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from brain.memory.database import db
from debug.logger import console_log


router = APIRouter(tags=["Memory & Workflows"])


# ─────────────────────────────────────────────
# Request / Response models
# ─────────────────────────────────────────────

class MemorySaveRequest(BaseModel):
    key: str
    value: str
    category: str = "general"


class MemoryEntry(BaseModel):
    key: str
    value: str
    category: str
    created_at: str = ""
    updated_at: str = ""


class WorkflowStep(BaseModel):
    """A single step in a workflow."""
    type: str           # "shell", "open_app", "open_url", "wait", "message"
    command: str = ""   # For shell steps
    app: str = ""       # For open_app steps
    url: str = ""       # For open_url steps
    seconds: float = 0  # For wait steps
    message: str = ""   # For message steps
    description: str = ""


class WorkflowSaveRequest(BaseModel):
    name: str
    description: str = ""
    steps: List[WorkflowStep]


class WorkflowInfo(BaseModel):
    name: str
    description: str
    steps: List[Dict]
    created_at: str = ""
    last_run: Optional[str] = None


class SessionInfo(BaseModel):
    session_id: str
    title: str
    created_at: str
    updated_at: str


# ─────────────────────────────────────────────
# Memory endpoints
# ─────────────────────────────────────────────

@router.post(
    "/memory/save",
    response_model=MemoryEntry,
    summary="Save a memory entry",
    description=(
        "Store a key-value pair in long-term memory. "
        "Use categories to organize: 'preference', 'fact', 'workflow', etc."
    ),
)
async def save_memory(request: MemorySaveRequest) -> MemoryEntry:
    """
    Save or update a memory entry.

    EXAMPLES:
      {"key": "user_name", "value": "Alice", "category": "preference"}
      {"key": "favorite_editor", "value": "VS Code", "category": "preference"}
      {"key": "project_path", "value": "/home/alice/projects", "category": "fact"}
    """
    result = await db.save_memory(request.key, request.value, request.category)
    return MemoryEntry(**result)


@router.get(
    "/memory",
    response_model=List[MemoryEntry],
    summary="List all memory entries",
)
async def list_memory(
    category: Optional[str] = Query(default=None, description="Filter by category"),
) -> List[MemoryEntry]:
    """Returns all stored memory entries, optionally filtered by category."""
    entries = await db.list_memory(category)
    return [MemoryEntry(**e) for e in entries]


@router.get(
    "/memory/search",
    response_model=List[MemoryEntry],
    summary="Search memory entries",
)
async def search_memory(
    q: str = Query(..., min_length=1, description="Search query"),
) -> List[MemoryEntry]:
    """Full-text search over memory keys and values."""
    entries = await db.search_memory(q)
    return [MemoryEntry(**e) for e in entries]


@router.get(
    "/memory/{key}",
    summary="Get a specific memory entry",
)
async def get_memory(
    key: str,
    category: str = Query(default="general"),
) -> Dict:
    """Get a specific memory entry by key and category."""
    value = await db.get_memory(key, category)
    if value is None:
        raise HTTPException(status_code=404, detail=f"Memory key '{key}' not found in category '{category}'")
    return {"key": key, "value": value, "category": category}


@router.delete(
    "/memory/{key}",
    summary="Delete a memory entry",
)
async def delete_memory(
    key: str,
    category: str = Query(default="general"),
) -> Dict:
    """Delete a specific memory entry."""
    deleted = await db.delete_memory(key, category)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Memory key '{key}' not found")
    return {"status": "deleted", "key": key, "category": category}


# ─────────────────────────────────────────────
# Workflow endpoints
# ─────────────────────────────────────────────

@router.post(
    "/workflows",
    response_model=WorkflowInfo,
    summary="Save a workflow",
    description=(
        "Save a named multi-step workflow. "
        "Workflows can be executed via POST /tools/run with type='workflow'."
    ),
)
async def save_workflow(request: WorkflowSaveRequest) -> WorkflowInfo:
    """
    Save a workflow.

    EXAMPLE WORKFLOW — "coding_setup":
    {
      "name": "coding_setup",
      "description": "Open my development environment",
      "steps": [
        {"type": "open_app", "app": "code", "description": "Open VS Code"},
        {"type": "shell", "command": "start cmd", "description": "Open terminal"},
        {"type": "message", "message": "Development environment ready!"}
      ]
    }
    """
    steps_dicts = [s.model_dump() for s in request.steps]
    result = await db.save_workflow(request.name, request.description, steps_dicts)
    return WorkflowInfo(**result)


@router.get(
    "/workflows",
    response_model=List[WorkflowInfo],
    summary="List all saved workflows",
)
async def list_workflows() -> List[WorkflowInfo]:
    """Returns all saved workflows."""
    workflows = await db.list_workflows()
    return [WorkflowInfo(**w) for w in workflows]


@router.get(
    "/workflows/{name}",
    response_model=WorkflowInfo,
    summary="Get a specific workflow",
)
async def get_workflow(name: str) -> WorkflowInfo:
    """Get a workflow by name."""
    workflow = await db.get_workflow(name)
    if not workflow:
        raise HTTPException(status_code=404, detail=f"Workflow '{name}' not found")
    return WorkflowInfo(**workflow)


@router.delete(
    "/workflows/{name}",
    summary="Delete a workflow",
)
async def delete_workflow(name: str) -> Dict:
    """Delete a saved workflow."""
    deleted = await db.delete_workflow(name)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Workflow '{name}' not found")
    return {"status": "deleted", "name": name}


# ─────────────────────────────────────────────
# Session endpoints
# ─────────────────────────────────────────────

@router.get(
    "/sessions",
    response_model=List[SessionInfo],
    summary="List all chat sessions",
)
async def list_sessions() -> List[SessionInfo]:
    """Returns all chat sessions, most recent first."""
    sessions = await db.list_sessions()
    return [SessionInfo(**s) for s in sessions]


@router.delete(
    "/sessions/{session_id}",
    summary="Delete a chat session and its history",
)
async def delete_session(session_id: str) -> Dict:
    """Permanently delete a session and all its messages."""
    session = await db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    await db.delete_session(session_id)
    return {"status": "deleted", "session_id": session_id}
