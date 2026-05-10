/**
 * panels/DebugPanel.jsx
 * ======================
 * Inspect the last request's internals: prompt, RAG chunks, tool calls, timing.
 */

import React, { useState, useEffect } from 'react'
import { Bug, RefreshCw, ChevronDown, ChevronRight, Server } from 'lucide-react'
import { debugApi } from '../api/client'

function Section({ title, badge, children, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="card overflow-hidden">
      <button onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-3 py-2.5 hover:bg-surface-700 transition-colors">
        <div className="flex items-center gap-2">
          {open ? <ChevronDown size={12} className="text-gray-500" /> : <ChevronRight size={12} className="text-gray-500" />}
          <span className="text-sm font-medium text-white">{title}</span>
          {badge !== undefined && (
            <span className="badge bg-surface-600 text-gray-400">{badge}</span>
          )}
        </div>
      </button>
      {open && <div className="border-t border-surface-600 p-3">{children}</div>}
    </div>
  )
}

function CodeView({ content }) {
  if (!content) return <p className="text-xs text-gray-600 italic">empty</p>
  return (
    <pre className="text-xs text-gray-300 font-mono whitespace-pre-wrap break-all bg-surface-900 rounded-lg p-3 max-h-64 overflow-y-auto">
      {typeof content === 'string' ? content : JSON.stringify(content, null, 2)}
    </pre>
  )
}

export default function DebugPanel() {
  const [context, setContext] = useState(null)
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)
  const [activeTab, setActiveTab] = useState('context')

  const loadContext = async () => {
    setLoading(true)
    try {
      const [ctx, st] = await Promise.all([debugApi.getContext(), debugApi.getStatus()])
      setContext(ctx)
      setStatus(st)
    } catch {}
    finally { setLoading(false) }
  }

  useEffect(() => { loadContext() }, [])

  return (
    <div className="flex flex-col h-full overflow-y-auto">
      <div className="px-4 py-3 border-b border-surface-600 bg-surface-800 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Bug size={16} className="text-accent" /> Debug & Observability
        </h2>
        <button onClick={loadContext} disabled={loading} className="btn-ghost p-1.5 rounded-lg">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
        </button>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-600 px-4">
        {['context', 'status'].map(t => (
          <button key={t} onClick={() => setActiveTab(t)}
            className={`px-4 py-2.5 text-sm font-medium capitalize transition-colors border-b-2 -mb-px
              ${activeTab === t ? 'border-accent text-accent' : 'border-transparent text-gray-500 hover:text-white'}`}>
            {t}
          </button>
        ))}
      </div>

      <div className="p-4 space-y-3">
        {activeTab === 'context' && context && (
          <>
            {/* Summary */}
            <div className="card p-3 grid grid-cols-2 gap-2 text-xs">
              <div><span className="text-gray-500">Request ID</span><p className="text-white font-mono">{context.request_id || '—'}</p></div>
              <div><span className="text-gray-500">Duration</span><p className="text-white font-mono">{context.duration_ms}ms</p></div>
              <div><span className="text-gray-500">RAG Chunks</span><p className="text-white">{context.rag_chunks?.length || 0}</p></div>
              <div><span className="text-gray-500">Tool Calls</span><p className="text-white">{context.tool_calls?.length || 0}</p></div>
            </div>

            <Section title="User Message" defaultOpen>
              <CodeView content={context.user_message} />
            </Section>

            <Section title="System Prompt" badge={`${context.system_prompt?.length || 0} chars`}>
              <CodeView content={context.system_prompt} />
            </Section>

            <Section title="Final Prompt (sent to LLM)" badge={`${context.final_prompt?.length || 0} chars`}>
              <CodeView content={context.final_prompt} />
            </Section>

            <Section title="RAG Chunks Retrieved" badge={context.rag_chunks?.length || 0}>
              {context.rag_chunks?.length > 0
                ? context.rag_chunks.map((c, i) => (
                  <div key={i} className="mb-3 last:mb-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="badge bg-indigo-500/15 text-indigo-400">Chunk {i + 1}</span>
                      <span className="text-xs text-gray-500">{c.metadata?.filename}</span>
                      <span className="text-xs text-green-400 ml-auto">{(c.score * 100).toFixed(0)}%</span>
                    </div>
                    <CodeView content={c.text} />
                  </div>
                ))
                : <p className="text-xs text-gray-600 italic">No chunks retrieved</p>
              }
            </Section>

            <Section title="Conversation History" badge={context.conversation_history?.length || 0}>
              <CodeView content={context.conversation_history} />
            </Section>

            <Section title="LLM Response">
              <CodeView content={context.llm_response} />
            </Section>

            {context.errors?.length > 0 && (
              <Section title="Errors" badge={context.errors.length} defaultOpen>
                <CodeView content={context.errors} />
              </Section>
            )}
          </>
        )}

        {activeTab === 'status' && status && (
          <>
            <div className="card p-4">
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3 flex items-center gap-2">
                <Server size={12} /> Components
              </h3>
              <div className="space-y-2">
                {Object.entries(status.components || {}).map(([name, info]) => (
                  <div key={name} className="flex items-center justify-between">
                    <span className="text-sm text-gray-300 capitalize">{name}</span>
                    <div className="flex items-center gap-2">
                      {typeof info === 'object' && info.model && (
                        <span className="text-xs text-gray-500 font-mono truncate max-w-32">{info.model}</span>
                      )}
                      <span className={`w-2 h-2 rounded-full ${
                        (typeof info === 'object' ? info.loaded !== false : true) ? 'bg-green-400' : 'bg-yellow-400'
                      }`} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="card p-4">
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Storage</h3>
              <div className="space-y-1.5">
                {Object.entries(status.storage || {}).map(([k, v]) => (
                  <div key={k} className="flex justify-between text-xs">
                    <span className="text-gray-500 capitalize">{k.replace(/_/g, ' ')}</span>
                    <span className="text-gray-300 font-mono truncate max-w-40">{String(v)}</span>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}

        {!context && !loading && (
          <p className="text-center text-gray-600 text-sm py-8">
            Send a chat message first, then refresh to see debug info.
          </p>
        )}
      </div>
    </div>
  )
}
