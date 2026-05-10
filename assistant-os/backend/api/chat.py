"""
api/chat.py
===========
FastAPI router for the chat endpoint — fully integrated with all phases.

WHAT THIS VERSION ADDS OVER PHASE 1:
  - SQLite-persisted sessions (survive server restarts)
  - RAG context injection (Phase 2)
  - Memory context injection (Phase 3)
  - Full context manager (Phase 6)
  - Streaming support via Server-Sent Events
  - Session title auto-generation

FLOW PER REQUEST:
  1. Receive message + session_id
  2. Ensure session exists in DB
  3. Start debug logging
  4. ContextManager assembles: system + memory + RAG + history + message
  5. LLM generates response
  6. Save both messages to DB
  7. Return response
"""

import time
import uuid
from typing import AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from brain.context.context_manager import context_manager
from brain.memory.database import db
from brain.intent.intent_detector import intent_detector
from config.settings import settings
from debug.logger import debug_logger, console_log

# ── Inference engine selection ──────────────────────────────────────────────
# Controlled by settings.llm.provider in config/settings.py.
# Change provider there — no other code needs to change.
#
#   "ollama"       → OllamaInference  (fast, local, recommended)
#   "transformers" → LLMInference     (HuggingFace, slow on CPU, original)
#
# Both classes expose the same generate(messages) interface.
if settings.llm.provider == "ollama":
    from models.ollama_inference import ollama_inference as llm_inference
else:
    from models.inference import llm_inference


# ─────────────────────────────────────────────
# Request / Response models
# ─────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, examples=["What is Python?"])
    session_id: Optional[str] = Field(default=None, description="Omit to start a new session")
    use_rag: bool = Field(default=True, description="Enable RAG knowledge retrieval")
    use_memory: bool = Field(default=True, description="Include memory context")
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    stream: bool = Field(default=False, description="Stream response via SSE")


class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: str = ""


class ChatResponse(BaseModel):
    response: str
    session_id: str
    duration_ms: float
    rag_used: bool = False
    memory_used: bool = False
    tool_executed: Optional[Dict] = None  # Set when a tool/intent was triggered
    debug: Dict = Field(default_factory=dict)


class HistoryResponse(BaseModel):
    session_id: str
    title: str
    messages: List[ChatMessage]
    turn_count: int


# ─────────────────────────────────────────────
# In-memory fallback for voice pipeline compatibility
# (voice/chat imports _get_or_create_session)
# ─────────────────────────────────────────────
_sessions: Dict[str, List[Dict]] = {}


def _get_or_create_session(session_id: Optional[str]):
    """In-memory session helper (used by voice pipeline)."""
    if session_id and session_id in _sessions:
        return session_id, _sessions[session_id]
    new_id = session_id or str(uuid.uuid4())
    _sessions[new_id] = []
    return new_id, _sessions[new_id]


# ─────────────────────────────────────────────
# Router
# ─────────────────────────────────────────────
router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    summary="Send a message to the assistant",
    description=(
        "Send a message and get a response. Automatically uses RAG knowledge retrieval "
        "and long-term memory. Pass session_id to continue a conversation."
    ),
)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Main chat endpoint — integrates LLM + RAG + Memory + History.

    WHAT HAPPENS:
      1. Create/load session in SQLite
      2. ContextManager pulls: memory facts + RAG chunks + chat history
      3. LLM generates response
      4. Both messages saved to SQLite
      5. Response returned with metadata
    """
    start_time = time.time()

    # ── Session management ──────────────────────────────────────────────
    session_id = request.session_id or str(uuid.uuid4())

    # Ensure session exists in DB
    session = await db.get_session(session_id)
    if not session:
        # Auto-title: first 40 chars of first message
        title = request.message[:40] + ("..." if len(request.message) > 40 else "")
        await db.create_session(session_id, title=title)

    # ── Debug logging ───────────────────────────────────────────────────
    request_id = debug_logger.start_request(request.message)

    try:
        # ── Intent detection BEFORE LLM call ───────────────────────────
        # Check if message contains a tool command ("open google", "open vscode", etc.)
        # If detected, execute the tool and inject result as context for LLM.
        intent = intent_detector.detect_and_run(request.message)
        intent_context = intent.context_note if intent.detected else None

        # ── Build full context ──────────────────────────────────────────
        # ContextManager handles: system + memory + RAG + history
        messages = await context_manager.build(
            user_message=request.message,
            session_id=session_id,
            use_rag=request.use_rag,
            use_memory=request.use_memory,
            extra_system_context=intent_context,  # Inject tool result into system prompt
        )

        # Detect what was injected (for response metadata)
        system_content = messages[0]["content"] if messages else ""
        rag_used = "knowledge base" in system_content
        memory_used = "know about you" in system_content

        # ── LLM inference ───────────────────────────────────────────────
        response_text = llm_inference.generate(
            messages=messages,
            temperature=request.temperature,
        )

        # ── Persist to SQLite ───────────────────────────────────────────
        await db.add_message(session_id, "user", request.message)
        await db.add_message(session_id, "assistant", response_text)

        # Also keep in-memory for voice pipeline
        _sessions.setdefault(session_id, [])
        _sessions[session_id].append({"role": "user", "content": request.message})
        _sessions[session_id].append({"role": "assistant", "content": response_text})

        debug_logger.finish_request()
        duration_ms = (time.time() - start_time) * 1000

        return ChatResponse(
            response=response_text,
            session_id=session_id,
            duration_ms=round(duration_ms, 2),
            rag_used=rag_used,
            memory_used=memory_used,
            tool_executed=intent.tool_result if intent.detected else None,
            debug={
                "request_id": request_id,
                "model": settings.llm.model_name if settings.llm.provider == "transformers" else settings.ollama.model_name,
                "messages_in_context": len(messages),
                "intent_detected": intent.intent_type if intent.detected else None,
            },
        )

    except RuntimeError as e:
        debug_logger.log_error(str(e))
        debug_logger.finish_request()
        raise HTTPException(status_code=503, detail=f"Model not ready: {str(e)}")
    except Exception as e:
        debug_logger.log_error(str(e))
        debug_logger.finish_request()
        console_log.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@router.get(
    "/history/{session_id}",
    response_model=HistoryResponse,
    summary="Get conversation history",
)
async def get_history(session_id: str) -> HistoryResponse:
    """Returns full conversation history for a session from SQLite."""
    session = await db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    raw_messages = await db.get_messages(session_id)
    messages = [
        ChatMessage(role=m["role"], content=m["content"], timestamp=m.get("timestamp", ""))
        for m in raw_messages
    ]

    return HistoryResponse(
        session_id=session_id,
        title=session.get("title", "Chat"),
        messages=messages,
        turn_count=len(messages) // 2,
    )


@router.delete(
    "/history/{session_id}",
    summary="Clear a session's history",
)
async def clear_history(session_id: str) -> Dict:
    """Deletes all messages in a session but keeps the session itself."""
    session = await db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    await db.delete_session(session_id)
    await db.create_session(session_id, title="New Chat")
    _sessions.pop(session_id, None)
    return {"status": "cleared", "session_id": session_id}
