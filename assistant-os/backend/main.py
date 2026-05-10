"""
main.py
=======
FastAPI application entry point — all phases integrated.

STARTUP SEQUENCE:
  1. Create all directories
  2. Initialize SQLite database (create tables)
  3. Load LLM model (TinyLlama)
  4. Initialize RAG pipeline (load embedder + FAISS index)
  5. Initialize TTS engine
  6. Server ready

ALL REGISTERED ROUTES:
  /           → health check
  /chat       → Phase 1+3+6: LLM chat with memory + RAG
  /upload     → Phase 2: document upload
  /documents  → Phase 2: document management
  /search     → Phase 2: knowledge base search
  /memory     → Phase 3: long-term memory
  /workflows  → Phase 3: saved workflows
  /sessions   → Phase 3: chat session management
  /tools      → Phase 4: tool execution
  /voice      → Phase 5: STT + TTS
  /debug      → All phases: observability
  /docs       → Auto-generated Swagger UI
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Add backend/ to Python path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import settings
from debug.logger import console_log


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""

    console_log.info("=" * 60)
    console_log.info(f"  {settings.assistant.name} Assistant OS — Starting Up")
    console_log.info("=" * 60)

    # ── 1. Directories ──────────────────────────────────────────────────
    console_log.info("Creating directories...")
    settings.ensure_directories()

    # ── 2. Database ─────────────────────────────────────────────────────
    console_log.info("Initializing database...")
    from brain.memory.database import db
    await db.initialize()

    # ── 3. LLM ──────────────────────────────────────────────────────────
    if settings.llm.provider == "ollama":
        # Ollama manages its own model loading.
        # It runs as a separate background service on your machine.
        # No loading needed here — first chat request will trigger it.
        console_log.info(f"LLM provider: Ollama → model: {settings.ollama.model_name}")
        console_log.info(f"  Ollama API: {settings.ollama.api_base}")
        console_log.info("  To change model: edit settings.ollama.model_name in config/settings.py")
        console_log.info("  Available models: run `ollama list` in terminal")
    else:
        # Transformers: load the entire model into RAM at startup (slow, one-time)
        console_log.info(f"Loading LLM: {settings.llm.model_name}")
        console_log.info("  (First run downloads ~2GB — be patient)")
        from models.llm_loader import model_loader
        model_loader.load()

    # ── 4. RAG pipeline ─────────────────────────────────────────────────
    console_log.info("Initializing RAG pipeline...")
    try:
        from rag.pipeline import rag_pipeline
        rag_pipeline.initialize()
    except Exception as e:
        console_log.warning(f"RAG init failed (non-fatal): {e}")

    # ── 5. TTS ──────────────────────────────────────────────────────────
    console_log.info("Initializing TTS...")
    try:
        from voice.tts import tts
        engine = tts.initialize()
        console_log.info(f"  TTS engine: {engine}")
    except Exception as e:
        console_log.warning(f"TTS init failed (non-fatal): {e}")

    console_log.info("=" * 60)
    console_log.info(f"  Ready → http://localhost:{settings.server.port}")
    console_log.info(f"  Docs  → http://localhost:{settings.server.port}/docs")
    console_log.info("=" * 60)

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────
    console_log.info("Shutting down...")


# ─────────────────────────────────────────────
# App
# ─────────────────────────────────────────────
app = FastAPI(
    title=f"{settings.assistant.name} — Local AI Assistant OS",
    description=(
        "A fully local AI assistant OS. No cloud. No paid APIs. "
        "Chat · RAG · Memory · Tools · Voice · Automation."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ─────────────────────────────────────────────
# CORS — allow React frontend on port 3000
# ─────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Routers
# ─────────────────────────────────────────────
from api.chat import router as chat_router
from api.debug import router as debug_router
from api.upload import router as upload_router
from api.memory import router as memory_router
from api.tools import router as tools_router
from api.voice import router as voice_router

app.include_router(chat_router)
app.include_router(upload_router)
app.include_router(memory_router)
app.include_router(tools_router)
app.include_router(voice_router)
app.include_router(debug_router)


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────
@app.get("/", tags=["Health"])
async def root():
    from models.llm_loader import model_loader
    from vectorstore.faiss_store import vector_store
    return {
        "name": f"{settings.assistant.name} Assistant OS",
        "version": "1.0.0",
        "status": "running",
        "components": {
            "llm": {"loaded": model_loader.is_loaded, "model": settings.llm.model_name},
            "rag": {"chunks": vector_store.total_chunks if vector_store.is_loaded else 0},
            "voice": "available",
            "tools": "available",
            "memory": "sqlite",
        },
        "docs": f"http://localhost:{settings.server.port}/docs",
    }


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=settings.server.reload,
        log_level=settings.server.log_level,
    )
