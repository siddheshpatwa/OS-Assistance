"""
models/ollama_inference.py
==========================
Inference engine using Ollama — fast, local, free, no API key needed.

WHY THIS EXISTS:
  HuggingFace Transformers on CPU = ~1-2 tokens/sec (slow)
  Ollama (llama.cpp) on CPU       = ~10-20 tokens/sec (fast)

  Both run 100% on your machine. No internet after model download.
  No API key. No cost. Ever.

HOW OLLAMA WORKS INTERNALLY:
  1. You install Ollama: https://ollama.com/download/windows
  2. Ollama runs as a background Windows service.
  3. It exposes a local HTTP API at http://localhost:11434
  4. Under the hood, it uses llama.cpp — a C++ inference engine
     optimized with CPU-specific SIMD instructions (AVX2, etc.)
  5. We send chat messages to it via HTTP POST — same format as OpenAI API.
  6. It streams or returns the response.

WHY LLAMA.CPP IS FASTER THAN TRANSFORMERS:
  - Transformers: Python + PyTorch (general purpose, lots of overhead)
  - llama.cpp: C++ compiled with CPU-specific optimizations
  - llama.cpp also uses quantized models (4-bit or 8-bit weights)
    This means TinyLlama at 4-bit = ~600MB RAM instead of ~2GB
    And it runs faster because smaller data = less memory bandwidth needed.

OLLAMA API FORMAT (OpenAI-compatible):
  POST http://localhost:11434/v1/chat/completions
  Body: {
    "model": "tinyllama",
    "messages": [
      {"role": "system", "content": "You are a helpful assistant."},
      {"role": "user", "content": "Hello!"}
    ]
  }
  Response: same format as OpenAI API

DEBUGGING COMMON ISSUES:
  - "Connection refused": Ollama is not running. Start it or reinstall.
  - "Model not found": Run `ollama pull tinyllama` first.
  - Slow first request: Normal — Ollama loads model into RAM on first use.
    Subsequent requests are fast (model stays in RAM).
"""

import time
from typing import Dict, List, Optional

import requests

from config.settings import settings
from debug.logger import console_log, debug_logger


class OllamaInference:
    """
    Handles text generation using the local Ollama server.

    SAME INTERFACE AS LLMInference (inference.py):
      generate(messages) → full response string

    This is a drop-in replacement. The rest of the codebase
    (chat.py, context_manager.py, etc.) calls generate() the same way.

    INTERNAL FLOW:
      1. Build HTTP POST payload with model name + messages
      2. Send to Ollama's local API endpoint
      3. Parse the response
      4. Return the assistant's text
    """

    def __init__(self):
        # Ollama API endpoint for chat completions (OpenAI-compatible)
        self._chat_url = f"{settings.ollama.api_base}/v1/chat/completions"
        # Cache: don't hit /api/tags on every single request — check once then cache
        self._ollama_confirmed = False

    def _check_ollama_running(self) -> bool:
        """
        Quick health check: is Ollama running?

        WHY: If Ollama isn't running, we get a confusing 'Connection refused' error.
        This gives a clear, actionable error message instead.
        """
        try:
            resp = requests.get(
                f"{settings.ollama.api_base}/api/tags",
                timeout=3,
            )
            return resp.status_code == 200
        except requests.exceptions.ConnectionError:
            return False

    def generate(
        self,
        messages: List[Dict[str, str]],
        max_new_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
    ) -> str:
        """
        Generate a response using the local Ollama server.

        Args:
            messages: List of {"role": ..., "content": ...} dicts.
                      Same format as OpenAI — no changes needed from caller.
            max_new_tokens: Max tokens to generate (defaults from settings)
            temperature: Randomness control (defaults from settings)
            top_p: Nucleus sampling threshold (defaults from settings)

        Returns:
            The assistant's response as a plain string.

        WHAT HAPPENS INTERNALLY:
          1. Check Ollama is running (helpful error if not)
          2. Build the request payload
          3. POST to localhost:11434/v1/chat/completions
          4. Extract response text from JSON
          5. Log timing and token speed
          6. Return response string
        """
        start_time = time.time()

        max_tokens = max_new_tokens or settings.llm.max_new_tokens
        temp = temperature or settings.llm.temperature
        tp = top_p or settings.llm.top_p
        model = settings.ollama.model_name

        console_log.debug(f"Ollama request → model={model}, max_tokens={max_tokens}")

        # ── Step 1: Verify Ollama is accessible (cached after first success) ──
        if not self._ollama_confirmed:
            if not self._check_ollama_running():
                raise RuntimeError(
                    "Ollama is not running!\n"
                    "Fix: Open a terminal and run: ollama serve\n"
                    "Or reinstall from: https://ollama.com/download/windows"
                )
            self._ollama_confirmed = True  # Don't check again until restart

        # ── Step 2: Build the request payload ──────────────────────────────
        # This is the standard OpenAI chat completions format.
        # Ollama accepts it directly — no conversion needed.
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temp,
            "top_p": tp,
            "stream": False,
            # keep_alive: how long Ollama keeps the model loaded in RAM after a request.
            # "5m" = stays loaded for 5 minutes, then auto-unloads to free RAM.
            # This means fast repeated requests + RAM freed when idle.
            "keep_alive": "5m",
        }

        # ── Step 3: Send request to local Ollama server ─────────────────────
        try:
            response = requests.post(
                self._chat_url,
                json=payload,
                timeout=settings.ollama.timeout,
            )
            response.raise_for_status()  # Raises exception for 4xx/5xx errors

        except requests.exceptions.ConnectionError as e:
            raise RuntimeError(
                f"Cannot connect to Ollama at {settings.ollama.api_base}. "
                "Is Ollama running? Run: ollama serve"
            ) from e
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama request timed out after {settings.ollama.timeout}s. "
                "The model may be loading — try again in a moment."
            )
        except requests.exceptions.HTTPError as e:
            body = response.text[:500] if response else "no response"
            raise RuntimeError(f"Ollama HTTP error: {e}\nResponse: {body}") from e

        # ── Step 4: Extract the response text ──────────────────────────────
        data = response.json()

        # OpenAI-compatible response format:
        # { "choices": [{ "message": { "role": "assistant", "content": "..." } }] }
        text = data["choices"][0]["message"]["content"].strip()

        # ── Step 5: Log metrics ─────────────────────────────────────────────
        duration_ms = (time.time() - start_time) * 1000
        usage = data.get("usage", {})
        completion_tokens = usage.get("completion_tokens", 0)
        tokens_per_sec = (
            completion_tokens / (duration_ms / 1000) if duration_ms > 0 else 0
        )

        console_log.info(
            f"Ollama response: {completion_tokens} tokens in {duration_ms:.0f}ms "
            f"({tokens_per_sec:.1f} tok/s) — model={model}"
        )
        debug_logger.log_response(text, duration_ms)

        return text


# ─────────────────────────────────────────────
# Singleton instance
# Import this wherever you need fast local inference:
#   from models.ollama_inference import ollama_inference
# ─────────────────────────────────────────────
ollama_inference = OllamaInference()
