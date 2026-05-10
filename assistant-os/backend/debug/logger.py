"""
debug/logger.py
===============
Observability layer for the assistant OS.

WHY THIS EXISTS:
  When the LLM gives a bad answer, you need to know:
    - What exact prompt was sent?
    - What context/chunks were injected?
    - What tool calls were made?
    - What did memory return?

  This module logs all of that to:
    1. Console (colored, readable)
    2. JSON log files in debug/logs/ (inspectable, searchable)

  The GET /debug/context endpoint reads from this to expose
  the last request's internals via API.

HOW IT WORKS:
  - DebugLogger is a singleton (one instance for the whole app)
  - Each request gets a unique request_id
  - All events for that request are grouped together
  - The last request's data is always accessible via get_last_context()
"""

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import settings


# ─────────────────────────────────────────────
# Standard Python logger setup
# ─────────────────────────────────────────────

def _setup_console_logger() -> logging.Logger:
    """
    Creates a Python logger that prints to console with timestamps.
    This is separate from our structured JSON logging.
    """
    logger = logging.getLogger("assistant_os")
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


console_log = _setup_console_logger()


# ─────────────────────────────────────────────
# Structured debug context tracker
# ─────────────────────────────────────────────

class DebugLogger:
    """
    Tracks the full context of each request for observability.

    WHAT IT STORES PER REQUEST:
      - request_id: unique ID for this request
      - timestamp: when the request started
      - user_message: what the user said
      - system_prompt: the system instructions sent to LLM
      - conversation_history: prior turns included in context
      - rag_chunks: retrieved document chunks (Phase 2+)
      - tool_calls: tools invoked (Phase 4+)
      - memory_lookups: memory queries (Phase 3+)
      - final_prompt: the complete assembled prompt
      - llm_response: what the LLM generated
      - duration_ms: how long the request took

    DEBUGGING WORKFLOW:
      1. Send a chat message
      2. Get a bad response
      3. Call GET /debug/context
      4. See exactly what prompt was sent and why the LLM responded that way
      5. Fix the prompt template or retrieval logic
    """

    def __init__(self):
        self._current_context: Dict[str, Any] = {}
        self._last_context: Dict[str, Any] = {}
        self._log_dir = settings.debug_log_dir

    def start_request(self, user_message: str) -> str:
        """
        Call this at the start of every request.
        Returns a request_id you can pass to other log methods.
        """
        request_id = str(uuid.uuid4())[:8]  # Short ID for readability

        self._current_context = {
            "request_id": request_id,
            "timestamp": datetime.now().isoformat(),
            "user_message": user_message,
            "system_prompt": "",
            "conversation_history": [],
            "rag_chunks": [],
            "tool_calls": [],
            "memory_lookups": [],
            "final_prompt": "",
            "llm_response": "",
            "duration_ms": 0,
            "errors": [],
        }

        console_log.info(f"[{request_id}] New request: {user_message[:80]}...")
        return request_id

    def log_system_prompt(self, prompt: str):
        """Log the system prompt being used."""
        self._current_context["system_prompt"] = prompt
        console_log.debug(f"System prompt set ({len(prompt)} chars)")

    def log_conversation_history(self, history: List[Dict]):
        """Log the conversation turns included in context."""
        self._current_context["conversation_history"] = history
        console_log.debug(f"Context includes {len(history)} prior turns")

    def log_rag_chunks(self, chunks: List[Dict]):
        """
        Log retrieved RAG chunks.
        Each chunk should have: text, source, score, chunk_id
        """
        self._current_context["rag_chunks"] = chunks
        console_log.debug(f"Retrieved {len(chunks)} RAG chunks")
        for i, chunk in enumerate(chunks):
            score = chunk.get("score", "?")
            source = chunk.get("source", "unknown")
            console_log.debug(f"  Chunk {i+1}: score={score:.3f}, source={source}")

    def log_tool_call(self, tool_name: str, args: Dict, result: Any):
        """Log a tool invocation and its result."""
        entry = {
            "tool": tool_name,
            "args": args,
            "result": str(result)[:500],
            "timestamp": datetime.now().isoformat(),
        }
        # Guard: only append if inside an active request context
        if "tool_calls" in self._current_context:
            self._current_context["tool_calls"].append(entry)
        console_log.info(f"Tool called: {tool_name}({args}) → {str(result)[:100]}")

    def log_memory_lookup(self, query: str, results: List[Dict]):
        """Log a memory retrieval operation."""
        entry = {"query": query, "results": results}
        self._current_context["memory_lookups"].append(entry)
        console_log.debug(f"Memory lookup: '{query}' → {len(results)} results")

    def log_final_prompt(self, prompt: str):
        """Log the complete assembled prompt sent to the LLM."""
        self._current_context["final_prompt"] = prompt
        console_log.debug(f"Final prompt assembled ({len(prompt)} chars)")

    def log_response(self, response: str, duration_ms: float):
        """Log the LLM's response and request duration."""
        self._current_context["llm_response"] = response
        self._current_context["duration_ms"] = round(duration_ms, 2)
        console_log.info(
            f"[{self._current_context['request_id']}] "
            f"Response generated in {duration_ms:.0f}ms ({len(response)} chars)"
        )

    def log_error(self, error: str):
        """Log an error that occurred during request processing."""
        self._current_context["errors"].append({
            "error": error,
            "timestamp": datetime.now().isoformat(),
        })
        console_log.error(f"Error: {error}")

    def finish_request(self):
        """
        Call this when the request is complete.
        Saves context to disk and makes it available via get_last_context().
        """
        self._last_context = dict(self._current_context)
        self._save_to_disk()

    def get_last_context(self) -> Dict[str, Any]:
        """
        Returns the full debug context of the last request.
        Used by GET /debug/context endpoint.
        """
        return self._last_context

    def _save_to_disk(self):
        """
        Saves the request context as a JSON file in debug/logs/.
        Filename: YYYYMMDD_HHMMSS_{request_id}.json

        WHY JSON FILES:
          - Human readable
          - Easy to grep/search
          - Can be loaded into any tool for analysis
          - No database needed for debugging
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            request_id = self._current_context.get("request_id", "unknown")
            filename = f"{timestamp}_{request_id}.json"
            filepath = self._log_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(self._current_context, f, indent=2, ensure_ascii=False)

            console_log.debug(f"Debug context saved: {filename}")

        except Exception as e:
            # Never let logging failures crash the main request
            console_log.warning(f"Failed to save debug log: {e}")


# ─────────────────────────────────────────────
# Singleton instance
# ─────────────────────────────────────────────
debug_logger = DebugLogger()
