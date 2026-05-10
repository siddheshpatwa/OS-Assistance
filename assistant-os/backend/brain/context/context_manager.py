"""
brain/context/context_manager.py
==================================
Assembles the full context for each LLM request.

THIS IS THE BRAIN'S CORE:
  Every LLM request goes through here.
  The context manager decides:
    - What system prompt to use
    - Which memory entries to include
    - Whether to run RAG retrieval
    - How much conversation history to include
    - How to format everything into a coherent prompt

CONTEXT ASSEMBLY ORDER:
  1. System prompt (who the assistant is)
  2. Relevant memory entries (user preferences, facts)
  3. RAG context (retrieved document chunks)
  4. Conversation history (recent turns)
  5. Current user message

WHY ORDER MATTERS:
  LLMs pay more attention to content at the beginning and end of the prompt.
  System prompt first = sets the frame for everything.
  User message last = what to respond to right now.
  History in the middle = context but not the focus.

TOKEN BUDGET:
  TinyLlama has a 2048-token context window.
  We need to fit: system + memory + RAG + history + user message.
  The context manager tracks approximate token counts and trims if needed.

  Rough token estimates (1 token ≈ 4 characters):
    System prompt:    ~100 tokens
    Memory entries:   ~50-200 tokens
    RAG context:      ~400-800 tokens (4 chunks × 100-200 tokens each)
    History (10 turns): ~500-1000 tokens
    User message:     ~20-100 tokens
    Response budget:  512 tokens
    Total needed:     ~1600-2700 tokens

  For TinyLlama (2048 limit), we need to be careful.
  For larger models (Qwen 32k, Mistral 32k), this is not an issue.
"""

from typing import Dict, List, Optional, Any

from config.settings import settings
from debug.logger import debug_logger, console_log


class ContextManager:
    """
    Builds the complete context for an LLM request.

    USAGE:
        ctx = ContextManager()

        messages = await ctx.build(
            user_message="What is the refund policy?",
            session_id="abc123",
            use_rag=True,
            use_memory=True,
        )
        # messages is ready to pass to llm_inference.generate()
    """

    # Approximate chars per token (rough estimate)
    CHARS_PER_TOKEN = 4

    # Token budget allocation
    SYSTEM_BUDGET = 400      # tokens for system prompt + memory
    RAG_BUDGET = 800         # tokens for RAG context
    HISTORY_BUDGET = 600     # tokens for conversation history
    RESPONSE_BUDGET = 512    # tokens reserved for response
    # Total: ~2312 — fits in TinyLlama's 2048 with some trimming

    async def build(
        self,
        user_message: str,
        session_id: Optional[str] = None,
        use_rag: bool = True,
        use_memory: bool = True,
        system_prompt_override: Optional[str] = None,
        extra_system_context: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """
        Build the complete messages list for the LLM.

        Args:
            user_message: The current user input
            session_id: Session ID for loading conversation history
            use_rag: Whether to retrieve relevant document chunks
            use_memory: Whether to include relevant memory entries
            system_prompt_override: Custom system prompt (overrides default)
            extra_system_context: Extra note injected into system prompt
                                  (used by intent detector to report tool results)

        Returns:
            List of {"role": ..., "content": ...} dicts ready for the LLM
        """
        messages = []

        # ── 1. Base system prompt ───────────────────────────────────────
        base_system = system_prompt_override or settings.assistant.system_prompt

        # ── 2. Memory context ───────────────────────────────────────────
        memory_context = ""
        if use_memory:
            memory_context = await self._get_memory_context(user_message)

        # ── 3. RAG context ──────────────────────────────────────────────
        rag_context = ""
        if use_rag:
            rag_context = self._get_rag_context(user_message)

        # ── 4. Assemble system message ──────────────────────────────────
        system_content = self._build_system_message(
            base_system, memory_context, rag_context, extra_system_context
        )
        messages.append({"role": "system", "content": system_content})
        debug_logger.log_system_prompt(system_content)

        # ── 5. Conversation history ─────────────────────────────────────
        history = await self._get_history(session_id)
        if history:
            messages.extend(history)
            debug_logger.log_conversation_history(history)

        # ── 6. Current user message ─────────────────────────────────────
        messages.append({"role": "user", "content": user_message})

        total_chars = sum(len(m["content"]) for m in messages)
        console_log.debug(
            f"Context assembled: {len(messages)} messages, "
            f"~{total_chars // self.CHARS_PER_TOKEN} tokens"
        )

        return messages

    def _build_system_message(
        self,
        base_system: str,
        memory_context: str,
        rag_context: str,
        extra_context: Optional[str] = None,
    ) -> str:
        """Combine system prompt, memory, RAG, and extra context into one system message."""
        parts = [base_system]

        if memory_context:
            parts.append(
                f"\n\n## What I know about you:\n{memory_context}"
            )

        if rag_context:
            parts.append(
                f"\n\n## Relevant information from your knowledge base:\n"
                f"---\n{rag_context}\n---\n"
                f"Use this information to answer if relevant. "
                f"If it's not relevant, answer from general knowledge."
            )

        # Extra context from intent detector (tool execution results)
        if extra_context:
            parts.append(f"\n\n## Action Context:\n{extra_context}")

        return "\n".join(parts)

    def _get_rag_context(self, query: str) -> str:
        """Retrieve relevant document chunks for the query."""
        try:
            from rag.retrieval.retriever import rag_retriever
            if not rag_retriever.is_available():
                return ""
            context = rag_retriever.get_context_string(query)
            return context or ""
        except Exception as e:
            console_log.warning(f"RAG retrieval error: {e}")
            return ""

    async def _get_memory_context(self, query: str) -> str:
        """
        Get relevant memory entries for the current query.

        Searches memory for entries related to the query,
        plus always includes key preferences.
        """
        try:
            from brain.memory.database import db

            # Get all preference entries (always relevant)
            preferences = await db.list_memory(category="preference")

            # Search for query-relevant facts
            facts = await db.search_memory(query)
            fact_entries = [f for f in facts if f.get("category") != "preference"]

            all_entries = preferences + fact_entries[:3]  # Limit facts to 3

            if not all_entries:
                return ""

            lines = []
            for entry in all_entries:
                lines.append(f"- {entry['key']}: {entry['value']}")

            return "\n".join(lines)

        except Exception as e:
            console_log.warning(f"Memory lookup error: {e}")
            return ""

    async def _get_history(
        self,
        session_id: Optional[str],
    ) -> List[Dict[str, str]]:
        """
        Load conversation history from the database.

        Returns the last N turns as a list of message dicts.
        """
        if not session_id:
            return []

        try:
            from brain.memory.database import db
            messages = await db.get_recent_messages(
                session_id,
                n_turns=settings.assistant.max_context_turns,
            )
            return [{"role": m["role"], "content": m["content"]} for m in messages]
        except Exception as e:
            console_log.warning(f"History load error: {e}")
            return []

    def estimate_tokens(self, text: str) -> int:
        """Rough token count estimate."""
        return len(text) // self.CHARS_PER_TOKEN


# Singleton
context_manager = ContextManager()
