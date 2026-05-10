/**
 * hooks/useChat.js
 * ================
 * Custom React hook managing all chat state and logic.
 *
 * WHY A CUSTOM HOOK:
 *   Keeps the Chat component clean — it only handles rendering.
 *   All state, API calls, and side effects live here.
 *   Easy to test and reuse.
 *
 * STATE:
 *   messages    — array of { id, role, content, timestamp, duration_ms, rag_used }
 *   sessionId   — current session UUID (persisted in localStorage)
 *   isLoading   — true while waiting for LLM response
 *   error       — last error message (null if none)
 *   settings    — { useRag, useMemory, temperature }
 */

import { useState, useCallback, useRef, useEffect } from 'react'
import { chatApi } from '../api/client'

const STORAGE_KEY = 'jarvis_session_id'

export function useChat() {
  const [messages, setMessages] = useState([])
  const [sessionId, setSessionId] = useState(() => localStorage.getItem(STORAGE_KEY))
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [chatSettings, setChatSettings] = useState({
    useRag: true,
    useMemory: true,
    temperature: null,
  })
  const abortRef = useRef(null)

  // Persist session ID
  useEffect(() => {
    if (sessionId) localStorage.setItem(STORAGE_KEY, sessionId)
  }, [sessionId])

  // Load history for existing session on mount
  useEffect(() => {
    if (sessionId) {
      chatApi.getHistory(sessionId)
        .then(data => {
          if (data?.messages?.length > 0) {
            setMessages(data.messages.map((m, i) => ({
              id: `loaded-${i}`,
              role: m.role,
              content: m.content,
              timestamp: m.timestamp,
            })))
          }
        })
        .catch(() => {
          // Session expired or not found — start fresh
          localStorage.removeItem(STORAGE_KEY)
          setSessionId(null)
        })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const sendMessage = useCallback(async (text) => {
    if (!text.trim() || isLoading) return

    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: text.trim(),
      timestamp: new Date().toISOString(),
    }

    setMessages(prev => [...prev, userMsg])
    setIsLoading(true)
    setError(null)

    try {
      const data = await chatApi.send(text.trim(), sessionId, chatSettings)

      // Save session ID from first response
      if (data.session_id && data.session_id !== sessionId) {
        setSessionId(data.session_id)
      }

      const assistantMsg = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: data.response,
        timestamp: new Date().toISOString(),
        duration_ms: data.duration_ms,
        rag_used: data.rag_used,
        memory_used: data.memory_used,
        tool_executed: data.tool_executed || null,
      }

      setMessages(prev => [...prev, assistantMsg])
    } catch (err) {
      setError(err.message)
      // Remove the user message on error so they can retry
      setMessages(prev => prev.filter(m => m.id !== userMsg.id))
    } finally {
      setIsLoading(false)
    }
  }, [isLoading, sessionId, chatSettings])

  const clearChat = useCallback(async () => {
    if (sessionId) {
      try { await chatApi.clearHistory(sessionId) } catch {}
    }
    setMessages([])
    setSessionId(null)
    localStorage.removeItem(STORAGE_KEY)
    setError(null)
  }, [sessionId])

  const updateSettings = useCallback((updates) => {
    setChatSettings(prev => ({ ...prev, ...updates }))
  }, [])

  return {
    messages,
    sessionId,
    isLoading,
    error,
    chatSettings,
    sendMessage,
    clearChat,
    updateSettings,
  }
}
