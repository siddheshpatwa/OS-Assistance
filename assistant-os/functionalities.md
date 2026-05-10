# Jarvis — Assistant OS: Functionalities

> **Status:** Tested & Documented | Last updated: 2026-05-08  
> **Stack:** FastAPI (Python) + React (Vite) + Ollama (local LLM) + FAISS + SQLite

---

## ✅ Core Functionalities

### 1. 💬 Chat (Text)
- **Endpoint:** `POST /chat`
- **How to use:** Type any question in the chat UI and press Enter or click Send
- **Features:**
  - Context-aware responses (remembers recent turns)
  - RAG toggle (searches your uploaded documents)
  - Memory toggle (uses saved facts about you)
  - Temperature control (focused ↔ creative)
  - Response speed metadata (ms, tokens/sec)

---

### 2. 🎙 Voice Input (Speech-to-Text)
- **Endpoint:** `POST /voice/transcribe`
- **How to use:** Click the mic button in the chat input → speak → it auto-fills the text box
- **Engine:** `faster-whisper` (Whisper `base` model, ~74MB, downloads once)
- **Formats supported:** WAV, MP3, M4A, WebM, OGG, FLAC
- **Features:**
  - Auto-detects language (99 languages supported)
  - Voice Activity Detection (ignores silence)
  - Word-level timestamps in API response
  - Animated recording orb in UI

---

### 3. 🔊 Text-to-Speech (TTS)
- **Endpoint:** `POST /voice/speak`
- **How to use:** Use the API or the voice panel
- **Engine:** pyttsx3 (built-in fallback) / Piper TTS (optional, higher quality)
- **Features:**
  - Server-side playback (`return_audio: false`)
  - Download WAV file (`return_audio: true`)

---

### 4. 🗣 Full Voice Round-Trip
- **Endpoint:** `POST /voice/chat`
- **How to use:** Upload audio → transcribes → sends to LLM → returns response
- **Pipeline:** Audio → Whisper STT → LLM → (optional) TTS → response

---

### 5. 📄 Document Upload (RAG Ingestion)
- **Endpoint:** `POST /upload`
- **How to use:** Go to Documents panel → drag and drop or click to upload
- **Supported formats:** PDF, TXT, CSV
- **What happens internally:**
  1. File saved to `backend/uploads/`
  2. Text extracted and split into chunks (600 chars, 200 overlap)
  3. Each chunk embedded via `all-MiniLM-L6-v2`
  4. Embeddings stored in FAISS vector index
- **After upload:** Chat will automatically search documents when relevant

---

### 6. 🔍 Semantic Search (RAG Retrieval)
- **Endpoint:** `GET /search?q=your+query&top_k=2`
- **How to use:** Documents panel → Search tab, or via API
- **Features:**
  - Similarity threshold: 0.4 (only high-quality matches injected)
  - Top-K: 2 chunks per query (tuned for low RAM)
  - Results include: text, source file, similarity score, chunk ID

---

### 7. 📁 Document Management
- **Endpoints:**
  - `GET /documents` — list all uploaded docs
  - `DELETE /documents/{id}` — remove a document + its embeddings
- **How to use:** Documents panel in the UI

---

### 8. 🧠 Long-Term Memory
- **Endpoints:**
  - `POST /memory/save` — save a key-value fact
  - `GET /memory` — list all memories
  - `DELETE /memory/{key}` — remove a memory
  - `GET /memory/search?q=query` — semantic memory search
- **How to use:** Memory panel in the UI
- **Categories:** `preference`, `fact`, `workflow`, `general`
- **Storage:** SQLite (`backend/database/assistant.db`)
- **Effect:** Saved facts are automatically injected into every chat prompt

---

### 9. 🛠 Tool Execution (PC Control)
- **Endpoint:** `POST /tools/run`
- **How to use:** Type naturally in chat OR use Tools panel

| Command in chat       | What happens              |
|----------------------|---------------------------|
| `open google`        | Opens Google in browser   |
| `open youtube`       | Opens YouTube             |
| `open vscode`        | Launches VS Code          |
| `open chrome`        | Launches Chrome           |
| `open terminal`      | Opens CMD terminal        |
| `open calculator`    | Opens Calculator          |
| `open github`        | Opens GitHub in browser   |
| `open gmail`         | Opens Gmail in browser    |
| `open https://...`   | Opens any URL             |

- **Tool types available:**
  - `shell` — run any shell command
  - `open_app` — launch registered apps
  - `open_url` — open any URL
  - `open_file` — open file with default app
  - `open_vscode` — VS Code with specific workspace
  - `workflow` — run saved multi-step workflows
  - `system_info` — CPU, RAM, disk stats

---

### 10. 🔄 Workflow Automation
- **Endpoints:**
  - `GET /workflows` — list saved workflows
  - `POST /workflows` — create a workflow
  - `DELETE /workflows/{name}` — remove a workflow
- **How to use:** Memory panel → Workflows tab, or API
- **Example workflow:**
  ```json
  {
    "name": "coding_setup",
    "steps": [
      {"type": "open_app", "app": "vscode"},
      {"type": "wait", "seconds": 2},
      {"type": "open_url", "url": "https://github.com"}
    ]
  }
  ```
- **Trigger via chat:** `POST /tools/run` with `type: "workflow", workflow_name: "coding_setup"`

---

### 11. 🐛 Debug & Observability
- **Endpoints:**
  - `GET /debug/context` — full context of last request (prompt, RAG chunks, tool calls)
  - `GET /debug/status` — system health
  - `GET /debug/logs` — list debug log files
- **How to use:** Debug panel in UI
- **What you can inspect:**
  - Exact system prompt sent to LLM
  - RAG chunks retrieved and their scores
  - Tool calls made and results
  - Memory lookups
  - Token counts
  - Response time

---

### 12. 📊 System Info
- **Endpoint:** `GET /tools/system`
- **Returns:** CPU usage, RAM usage, disk usage, platform info, Python version

---

### 13. 🏥 Health Check
- **Endpoint:** `GET /`
- **Returns:** LLM status, model loaded, vector store chunks, component availability

---

## 🔧 Performance Tuning (Current Settings)

| Setting | Value | Why |
|---|---|---|
| `max_new_tokens` | 256 | Shorter = faster, still complete |
| `max_context_turns` | 5 | Less history = fewer tokens per request |
| `top_k_results` (RAG) | 2 | Less context injected = less RAM |
| `similarity_threshold` | 0.4 | Only inject high-quality matches |
| `keep_alive` (Ollama) | 5 min | RAM freed when idle, fast when active |
| Ollama health check | Cached | Not checked on every request |

**To increase quality** (if you get more RAM):
```python
# In config/settings.py
max_new_tokens: int = 400     # Longer answers
max_context_turns: int = 10   # More history
top_k_results: int = 4        # More document context
```

---

## 🚀 How to Start

```powershell
# Terminal 1 — Backend
cd assistant-os/backend
.\venv\Scripts\activate
python main.py

# Terminal 2 — Frontend
cd assistant-os/frontend
npm run dev

# Open browser
http://localhost:3000
```

---

## 📦 Tech Stack

| Component | Technology |
|---|---|
| LLM Engine | Ollama (`tinyllama`) — local, free, fast |
| STT | faster-whisper (Whisper base) |
| TTS | pyttsx3 / Piper TTS |
| Embeddings | `all-MiniLM-L6-v2` (sentence-transformers) |
| Vector DB | FAISS (in-memory + disk persistence) |
| Memory DB | SQLite |
| Backend | FastAPI + uvicorn |
| Frontend | React + Vite + TailwindCSS |
| Intent Detection | Custom NLP pattern matcher (brain/intent/) |

---

## ⚠ Known Limitations

| Limitation | Workaround |
|---|---|
| RAM usage is high (~7.4GB) | Optimizations applied; close other apps |
| Voice input needs mic permission | Allow browser mic access |
| TTS plays on server, not browser | Use `return_audio: true` to download WAV |
| Ollama must be installed separately | One-time install: ollama.com/download/windows |
| First voice transcription is slow | Whisper model downloads ~74MB on first use |
