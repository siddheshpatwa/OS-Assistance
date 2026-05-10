# Assistant OS — Build Progress

> All phases complete. This file is the single source of truth for the entire project.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18 + TailwindCSS + Vite |
| Backend | Python FastAPI + Uvicorn |
| LLM | TinyLlama (upgradeable: Qwen, Mistral, Phi-3, DeepSeek) |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |
| Vector DB | FAISS (faiss-cpu) |
| Memory | SQLite via aiosqlite |
| Voice STT | faster-whisper |
| Voice TTS | Piper TTS (fallback: pyttsx3) |
| Automation | subprocess, psutil |
| Documents | PDF (PyMuPDF), TXT, CSV, Markdown |

---

## Project Structure

```
assistant-os/
├── PROGRESS.md
├── data/                          ← FAISS index, exports (auto-created)
├── backend/
│   ├── main.py                    ← FastAPI entry point, all routers registered
│   ├── requirements.txt           ← All Python dependencies
│   ├── setup.py                   ← One-time setup verification script
│   ├── .env.example
│   │
│   ├── config/
│   │   └── settings.py            ← Central config: model, paths, params
│   │
│   ├── models/
│   │   ├── llm_loader.py          ← Loads TinyLlama once at startup
│   │   └── inference.py           ← Text generation, chat template assembly
│   │
│   ├── api/
│   │   ├── chat.py                ← POST /chat, GET+DELETE /chat/history/{id}
│   │   ├── upload.py              ← POST /upload, GET/DELETE /documents
│   │   ├── memory.py              ← /memory, /workflows, /sessions
│   │   ├── tools.py               ← POST /tools/run, GET /tools/*
│   │   ├── voice.py               ← POST /voice/transcribe, /speak, /chat
│   │   └── debug.py               ← GET /debug/context, /status, /logs
│   │
│   ├── brain/
│   │   ├── context/
│   │   │   └── context_manager.py ← Assembles full LLM context per request
│   │   ├── memory/
│   │   │   └── database.py        ← SQLite: sessions, messages, memory, workflows
│   │   ├── planner/               ← Placeholder (Phase 6 future)
│   │   └── reasoning/             ← Placeholder (Phase 6 future)
│   │
│   ├── rag/
│   │   ├── pipeline.py            ← Orchestrates full ingestion pipeline
│   │   ├── ingestion/
│   │   │   └── document_loader.py ← PDF/TXT/CSV text extraction
│   │   ├── chunking/
│   │   │   └── text_chunker.py    ← Overlapping chunk splitting
│   │   ├── embeddings/
│   │   │   └── embedder.py        ← sentence-transformers embedding
│   │   ├── retrieval/
│   │   │   └── retriever.py       ← Query → FAISS search → context string
│   │   └── prompting/             ← Placeholder
│   │
│   ├── vectorstore/
│   │   └── faiss_store.py         ← FAISS index: add, search, save, load
│   │
│   ├── tools/
│   │   ├── app_control/
│   │   │   └── app_launcher.py    ← Open apps, VS Code, URLs, files
│   │   ├── system/
│   │   │   └── shell_executor.py  ← Safe shell execution, system info
│   │   ├── automation/
│   │   │   └── workflow_runner.py ← Multi-step workflow execution
│   │   └── browser/               ← Placeholder
│   │
│   ├── voice/
│   │   ├── transcriber.py         ← faster-whisper STT
│   │   └── tts.py                 ← Piper TTS + pyttsx3 fallback
│   │
│   ├── debug/
│   │   └── logger.py              ← Structured request logging to JSON files
│   │
│   ├── database/                  ← SQLite .db file lives here
│   └── uploads/                   ← Uploaded documents stored here
│
└── frontend/
    ├── package.json
    ├── vite.config.js             ← Dev server + API proxy to :8000
    ├── tailwind.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx                ← Root: sidebar + panel layout
        ├── index.css              ← Tailwind + custom styles
        ├── api/
        │   └── client.js          ← All API calls in one place
        ├── hooks/
        │   ├── useChat.js         ← Chat state, session management
        │   └── useVoice.js        ← Microphone recording + transcription
        ├── components/
        │   ├── ChatMessage.jsx    ← Message bubble with Markdown rendering
        │   ├── ChatInput.jsx      ← Input bar with voice + settings
        │   ├── ChatSettings.jsx   ← RAG/memory toggles, temperature slider
        │   └── Sidebar.jsx        ← Navigation sidebar
        └── panels/
            ├── ChatPanel.jsx      ← Main chat interface
            ├── DocumentsPanel.jsx ← Upload, list, search knowledge base
            ├── MemoryPanel.jsx    ← Memory entries + workflow management
            ├── ToolsPanel.jsx     ← Shell, app launcher, URL, system info
            └── DebugPanel.jsx     ← Inspect prompts, chunks, tool calls
```

---

## API Endpoints (all implemented)

| Method | Endpoint | Phase | Description |
|---|---|---|---|
| GET | `/` | 1 | Health check, component status |
| POST | `/chat` | 1+3+6 | Chat with LLM + RAG + Memory |
| GET | `/chat/history/{id}` | 3 | Get session history from SQLite |
| DELETE | `/chat/history/{id}` | 3 | Clear session history |
| POST | `/upload` | 2 | Upload document for RAG |
| GET | `/documents` | 2 | List all documents |
| GET | `/documents/{id}` | 2 | Get document info |
| DELETE | `/documents/{id}` | 2 | Remove document |
| GET | `/search` | 2 | Semantic search knowledge base |
| POST | `/memory/save` | 3 | Save memory entry |
| GET | `/memory` | 3 | List memory entries |
| GET | `/memory/search` | 3 | Search memory |
| GET | `/memory/{key}` | 3 | Get specific memory |
| DELETE | `/memory/{key}` | 3 | Delete memory entry |
| POST | `/workflows` | 3 | Save workflow |
| GET | `/workflows` | 3 | List workflows |
| GET | `/workflows/{name}` | 3 | Get workflow |
| DELETE | `/workflows/{name}` | 3 | Delete workflow |
| GET | `/sessions` | 3 | List chat sessions |
| DELETE | `/sessions/{id}` | 3 | Delete session |
| POST | `/tools/run` | 4 | Execute tool |
| GET | `/tools/list` | 4 | List available tools |
| GET | `/tools/apps` | 4 | List launchable apps |
| GET | `/tools/system` | 4 | System info (CPU/RAM/disk) |
| GET | `/tools/processes` | 4 | List running processes |
| POST | `/voice/transcribe` | 5 | Audio file → text |
| POST | `/voice/speak` | 5 | Text → audio |
| POST | `/voice/chat` | 5 | Audio → LLM → audio |
| GET | `/voice/status` | 5 | Voice system availability |
| POST | `/voice/record` | 5 | Record from server mic |
| GET | `/debug/context` | all | Last request full context |
| GET | `/debug/status` | all | Component status |
| GET | `/debug/logs` | all | List debug log files |
| GET | `/debug/logs/{file}` | all | Read a debug log |

---

## How to Run

### Backend
```bash
cd assistant-os/backend

# Install dependencies (once)
pip install -r requirements.txt

# Start server
python main.py

# Server starts at http://localhost:8000
# API docs at  http://localhost:8000/docs
# First run downloads TinyLlama (~2GB)
```

### Frontend
```bash
cd assistant-os/frontend

# Install dependencies (once)
npm install

# Start dev server
npm run dev

# Opens at http://localhost:3000
```

### Test the API
```bash
# Health check
curl http://localhost:8000/

# Chat
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello! What can you do?"}'

# Upload a document
curl -X POST http://localhost:8000/upload \
  -F "file=@/path/to/document.pdf"

# Search knowledge base
curl "http://localhost:8000/search?q=refund+policy"

# Save a memory
curl -X POST http://localhost:8000/memory/save \
  -H "Content-Type: application/json" \
  -d '{"key": "user_name", "value": "Alice", "category": "preference"}'

# Run a shell command
curl -X POST http://localhost:8000/tools/run \
  -H "Content-Type: application/json" \
  -d '{"type": "shell", "command": "echo Hello"}'

# Open VS Code
curl -X POST http://localhost:8000/tools/run \
  -H "Content-Type: application/json" \
  -d '{"type": "open_app", "app": "vscode"}'

# Inspect last request internals
curl http://localhost:8000/debug/context
```

---

## Upgrade the LLM

Edit one line in `backend/config/settings.py`:
```python
model_name: str = "Qwen/Qwen2.5-1.5B-Instruct"
# or
model_name: str = "microsoft/Phi-3-mini-4k-instruct"
# or
model_name: str = "mistralai/Mistral-7B-Instruct-v0.3"
```
No other changes needed.

---

## Phase Status

| Phase | Feature | Status |
|---|---|---|
| 1 | Local LLM chat (TinyLlama + FastAPI) | ✅ Complete |
| 2 | RAG: upload, chunk, embed, FAISS search | ✅ Complete |
| 3 | Memory: SQLite sessions, long-term memory, workflows | ✅ Complete |
| 4 | Tools: shell, app launcher, URL, automation | ✅ Complete |
| 5 | Voice: faster-whisper STT, Piper TTS | ✅ Complete |
| 6 | Brain: context manager integrating all phases | ✅ Complete |
| — | React frontend: Chat, Docs, Memory, Tools, Debug | ✅ Complete |

---

## Debugging Guide

**Bad LLM response?**
1. `GET /debug/context` — see exact prompt sent
2. Check `system_prompt` — is it clear?
3. Check `rag_chunks` — did retrieval find the right content?
4. Check `conversation_history` — is context correct?

**RAG not finding relevant content?**
1. `GET /search?q=your+query` — test retrieval directly
2. Lower `similarity_threshold` in `settings.py` (try 0.2)
3. Increase `top_k_results` (try 6)
4. Check chunk size — too large = noisy, too small = no context

**Voice not working?**
1. `GET /voice/status` — check what's available
2. Install: `pip install faster-whisper` for STT
3. Install: `pip install pyttsx3` for TTS fallback
4. For Piper TTS: `pip install piper-tts` then download a voice model

**Tool execution failing?**
1. Check the command in `GET /debug/context` → `tool_calls`
2. Shell commands run in user home directory by default
3. App names must match the registry in `app_launcher.py`

---

*All 6 phases complete. 45 Python files. 45/45 syntax verified.*
