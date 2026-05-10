"""
config/settings.py
==================
Central configuration for the entire assistant OS.

WHY THIS EXISTS:
  All magic strings, paths, and tunable parameters live here.
  To change the LLM model, chunk size, port, etc. — edit ONE file.
  No hunting through code.

HOW IT WORKS:
  We use Python dataclasses for structured, typed config.
  Settings are imported wherever needed:
    from config.settings import settings

LLM PROVIDER OPTIONS:
  "ollama"       → Fast, local, free. Recommended. Uses llama.cpp under the hood.
                   Requires Ollama installed: https://ollama.com/download/windows
  "transformers" → Original HuggingFace setup. Slow on CPU. Kept as fallback.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

# ─────────────────────────────────────────────
# Base paths — everything is relative to the backend/ folder
# ─────────────────────────────────────────────

# __file__ is this file: backend/config/settings.py
# .parent      → backend/config/
# .parent.parent → backend/
BACKEND_DIR = Path(__file__).parent.parent

# Project root: assistant-os/
PROJECT_ROOT = BACKEND_DIR.parent

# Data directory for persistent files (indexes, exports)
DATA_DIR = PROJECT_ROOT / "data"

# Where uploaded documents are stored
UPLOADS_DIR = BACKEND_DIR / "uploads"

# Where FAISS index files are saved
FAISS_INDEX_DIR = DATA_DIR / "faiss_index"

# SQLite database file
DATABASE_PATH = BACKEND_DIR / "database" / "assistant.db"

# Debug logs directory
DEBUG_LOG_DIR = BACKEND_DIR / "debug" / "logs"


@dataclass
class OllamaConfig:
    """
    Configuration for the Ollama local inference engine.

    WHY OLLAMA OVER HUGGINGFACE TRANSFORMERS:
      HuggingFace Transformers runs models in Python/PyTorch.
      Ollama uses llama.cpp — a highly optimized C++ engine with CPU-specific
      instructions (AVX2, NEON, etc.). This makes it 5-10x faster on the same
      hardware with no GPU.

    HOW IT WORKS:
      Ollama runs as a background service on your machine (like a local server).
      It exposes an OpenAI-compatible HTTP API at http://localhost:11434.
      Our FastAPI backend talks to it via simple HTTP requests.
      No internet needed after the initial model download.

    SETUP (one-time):
      1. Download: https://ollama.com/download/windows
      2. Pull model: ollama pull tinyllama
      3. Ollama runs automatically in the background.

    MODEL UPGRADE PATH (all free, all local):
      ollama pull tinyllama        → 1.1B, fastest, our default
      ollama pull llama3.2:1b     → better quality, similar speed
      ollama pull llama3.2:3b     → good quality, slightly slower
      ollama pull mistral:7b      → excellent quality, needs more RAM
      ollama pull qwen2.5:1.5b    → very fast, good quality
      ollama pull phi3:mini        → Microsoft's small efficient model
    """

    # Ollama's local API base URL — this is always localhost, never the internet
    api_base: str = "http://localhost:11434"

    # The model name as known to Ollama (run: ollama list)
    # Change this to upgrade — no code changes needed elsewhere
    model_name: str = "tinyllama"

    # Request timeout in seconds
    # Ollama is fast but first request may take a moment to load model into RAM
    timeout: int = 120


@dataclass
class LLMConfig:
    """
    Configuration for the LLM inference engine.

    PROVIDER SWITCH:
      Change `provider` to swap inference engines with zero other code changes.

      "ollama"       → Ollama (recommended): fast, local, free forever
      "transformers" → HuggingFace Transformers: original setup, slow on CPU

    LOCAL MODEL UPGRADE PATH (transformers provider):
      "TinyLlama/TinyLlama-1.1B-Chat-v1.0"   ← default, runs on CPU
      "Qwen/Qwen2.5-1.5B-Instruct"            ← better quality, needs more RAM
      "microsoft/Phi-3-mini-4k-instruct"       ← excellent small model
      "mistralai/Mistral-7B-Instruct-v0.3"     ← best quality, needs GPU
    """

    # ── PROVIDER SWITCH ────────────────────────────────────────────────────
    # "ollama"       → Fast local inference via Ollama (recommended)
    # "transformers" → Slow HuggingFace inference (original fallback)
    provider: str = "ollama"

    # HuggingFace model ID — only used when provider="transformers"
    model_name: str = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"

    # Device — only used when provider="transformers"
    # "cpu" always works. "cuda" needs NVIDIA GPU.
    device: str = "cpu"

    # Maximum tokens to generate per response
    # TUNED FOR LOW RAM: 256 gives complete answers while keeping generation fast
    # Increase to 400 only if you have free RAM and want longer responses
    max_new_tokens: int = 256

    # Temperature: randomness (0.0 = focused/deterministic, 1.0 = creative)
    temperature: float = 0.7

    # Top-p nucleus sampling
    top_p: float = 0.9

    # Transformers-only: 8-bit quantization (needs GPU + bitsandbytes)
    load_in_8bit: bool = False

    # Transformers-only: float16 half precision (faster on GPU)
    use_fp16: bool = False


@dataclass
class RAGConfig:
    """
    Configuration for the RAG (Retrieval-Augmented Generation) pipeline.
    Phase 2 will use these settings.
    """

    # Embedding model — small, fast, good quality
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Chunk size in characters (not tokens)
    # Smaller chunks = more precise retrieval but less context per chunk
    chunk_size: int = 1000

    # Overlap between consecutive chunks
    # Prevents context loss at chunk boundaries
    chunk_overlap: int = 200

    # How many chunks to retrieve per query
    # TUNED FOR LOW RAM: 2 chunks instead of 4 — less context = less tokens = faster
    # Increase to 4 if you have >4GB free RAM
    top_k_results: int = 2

    # Minimum similarity score to include a chunk (0.0 to 1.0)
    # Raised to 0.4 to filter weaker matches — only inject high-quality context
    similarity_threshold: float = 0.4


@dataclass
class ServerConfig:
    """FastAPI server configuration."""

    host: str = "0.0.0.0"   # Listen on all interfaces (accessible from local network)
    port: int = 8000
    reload: bool = True      # Auto-reload on code changes (development mode)
    log_level: str = "info"


@dataclass
class AssistantConfig:
    """
    Top-level assistant personality and behavior config.
    """

    # The assistant's name (used in system prompt)
    name: str = "Jarvis"

    # System prompt — kept concise to minimize tokens per request
    system_prompt: str = (
        "You are Jarvis, a concise local AI assistant. "
        "Help with coding, PC tasks, questions, and automation. "
        "Be brief and direct. No unnecessary filler."
    )

    # Maximum conversation turns to keep in context (short-term memory)
    # Each turn = 1 user message + 1 assistant response
    # TUNED FOR LOW RAM: 5 turns ≈ 10 messages max in prompt
    # Increase to 10 only if you have spare RAM
    max_context_turns: int = 5


@dataclass
class Settings:
    """
    Master settings object. Import this everywhere.

    Usage:
        from config.settings import settings
        print(settings.llm.provider)       # "ollama" or "transformers"
        print(settings.ollama.model_name)  # Ollama model
        print(settings.llm.model_name)     # HuggingFace model (transformers only)
        print(settings.server.port)
    """

    llm: LLMConfig = field(default_factory=LLMConfig)
    ollama: OllamaConfig = field(default_factory=OllamaConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    assistant: AssistantConfig = field(default_factory=AssistantConfig)

    # Paths (not dataclass fields — just references to module-level constants)
    backend_dir: Path = field(default_factory=lambda: BACKEND_DIR)
    data_dir: Path = field(default_factory=lambda: DATA_DIR)
    uploads_dir: Path = field(default_factory=lambda: UPLOADS_DIR)
    faiss_index_dir: Path = field(default_factory=lambda: FAISS_INDEX_DIR)
    database_path: Path = field(default_factory=lambda: DATABASE_PATH)
    debug_log_dir: Path = field(default_factory=lambda: DEBUG_LOG_DIR)

    def ensure_directories(self):
        """
        Create all required directories if they don't exist.
        Called once at startup in main.py.
        """
        dirs = [
            self.data_dir,
            self.uploads_dir,
            self.faiss_index_dir,
            self.database_path.parent,
            self.debug_log_dir,
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────
# Singleton instance — import this everywhere
# ─────────────────────────────────────────────
settings = Settings()
