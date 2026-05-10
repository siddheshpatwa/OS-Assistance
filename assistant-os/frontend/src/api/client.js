/**
 * api/client.js
 * =============
 * Centralized API client for all backend calls.
 *
 * WHY A CENTRALIZED CLIENT:
 *   - One place to change the base URL
 *   - Consistent error handling across all calls
 *   - Easy to add auth headers later
 *   - All endpoints documented in one file
 */

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

/**
 * Core fetch wrapper with error handling.
 * Throws an Error with the server's detail message on non-2xx responses.
 */
async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })

  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      detail = body.detail || detail
    } catch {}
    throw new Error(detail)
  }

  // 204 No Content
  if (res.status === 204) return null
  return res.json()
}

// ─────────────────────────────────────────────
// Chat
// ─────────────────────────────────────────────
export const chatApi = {
  /** Send a message, returns { response, session_id, duration_ms, rag_used, memory_used } */
  send: (message, sessionId, options = {}) =>
    request('/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        session_id: sessionId || undefined,
        use_rag: options.useRag ?? true,
        use_memory: options.useMemory ?? true,
        temperature: options.temperature,
      }),
    }),

  /** Get full conversation history for a session */
  getHistory: (sessionId) => request(`/chat/history/${sessionId}`),

  /** Clear a session's history */
  clearHistory: (sessionId) =>
    request(`/chat/history/${sessionId}`, { method: 'DELETE' }),
}

// ─────────────────────────────────────────────
// Documents & RAG
// ─────────────────────────────────────────────
export const docsApi = {
  /** Upload a file (FormData) */
  upload: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/upload', {
      method: 'POST',
      headers: {},  // Let browser set multipart boundary
      body: form,
    })
  },

  /** List all uploaded documents */
  list: () => request('/documents'),

  /** Delete a document by ID */
  delete: (docId) => request(`/documents/${docId}`, { method: 'DELETE' }),

  /** Semantic search */
  search: (query, topK = 4) =>
    request(`/search?q=${encodeURIComponent(query)}&top_k=${topK}`),
}

// ─────────────────────────────────────────────
// Memory
// ─────────────────────────────────────────────
export const memoryApi = {
  /** Save a memory entry */
  save: (key, value, category = 'general') =>
    request('/memory/save', {
      method: 'POST',
      body: JSON.stringify({ key, value, category }),
    }),

  /** List all memory entries */
  list: (category) =>
    request(`/memory${category ? `?category=${category}` : ''}`),

  /** Delete a memory entry */
  delete: (key, category = 'general') =>
    request(`/memory/${encodeURIComponent(key)}?category=${category}`, {
      method: 'DELETE',
    }),

  /** Search memory */
  search: (q) => request(`/memory/search?q=${encodeURIComponent(q)}`),
}

// ─────────────────────────────────────────────
// Workflows
// ─────────────────────────────────────────────
export const workflowApi = {
  /** List all workflows */
  list: () => request('/workflows'),

  /** Save a workflow */
  save: (name, description, steps) =>
    request('/workflows', {
      method: 'POST',
      body: JSON.stringify({ name, description, steps }),
    }),

  /** Delete a workflow */
  delete: (name) =>
    request(`/workflows/${encodeURIComponent(name)}`, { method: 'DELETE' }),
}

// ─────────────────────────────────────────────
// Sessions
// ─────────────────────────────────────────────
export const sessionsApi = {
  list: () => request('/sessions'),
  delete: (sessionId) =>
    request(`/sessions/${sessionId}`, { method: 'DELETE' }),
}

// ─────────────────────────────────────────────
// Tools
// ─────────────────────────────────────────────
export const toolsApi = {
  /** Run a tool */
  run: (type, params) =>
    request('/tools/run', {
      method: 'POST',
      body: JSON.stringify({ type, ...params }),
    }),

  /** Get system info */
  systemInfo: () => request('/tools/system'),

  /** List available apps */
  listApps: () => request('/tools/apps'),

  /** Run a workflow */
  runWorkflow: (workflowName) =>
    request('/tools/run', {
      method: 'POST',
      body: JSON.stringify({ type: 'workflow', workflow_name: workflowName }),
    }),
}

// ─────────────────────────────────────────────
// Voice
// ─────────────────────────────────────────────
export const voiceApi = {
  /** Transcribe an audio file */
  transcribe: (audioBlob, filename = 'recording.wav') => {
    const form = new FormData()
    form.append('file', audioBlob, filename)
    return request('/voice/transcribe', {
      method: 'POST',
      headers: {},
      body: form,
    })
  },

  /** Get voice system status */
  status: () => request('/voice/status'),
}

// ─────────────────────────────────────────────
// Debug
// ─────────────────────────────────────────────
export const debugApi = {
  /** Get last request's full context */
  getContext: () => request('/debug/context'),

  /** Get system status */
  getStatus: () => request('/debug/status'),

  /** List debug logs */
  listLogs: () => request('/debug/logs'),
}

/** Health check */
export const healthCheck = () => request('/')
