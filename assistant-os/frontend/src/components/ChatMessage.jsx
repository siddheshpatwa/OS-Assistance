/**
 * ChatMessage.jsx — Futuristic message bubble with tool execution cards
 */
import React from 'react'
import { Bot, User, Clock, Database, Brain, Terminal, CheckCircle2, XCircle } from 'lucide-react'

function ToolCard({ toolExecuted }) {
  if (!toolExecuted) return null
  const success = toolExecuted.success !== false

  return (
    <div className={`tool-card ${success ? '' : 'tool-card-fail'} animate-fade-in`}>
      <div className="flex items-center gap-2">
        <Terminal size={11} className={success ? 'text-cyan-400' : 'text-red-400'} />
        <span className="font-semibold font-mono uppercase tracking-wider" style={{ fontSize: 10 }}>
          Tool Executed
        </span>
        {success
          ? <CheckCircle2 size={11} className="text-emerald-400 ml-auto" />
          : <XCircle size={11} className="text-red-400 ml-auto" />
        }
      </div>
      <div className="mt-1 font-mono" style={{ fontSize: 11, opacity: 0.8 }}>
        {toolExecuted.app && <span>app: <span className="text-cyan-300">{toolExecuted.app}</span></span>}
        {toolExecuted.command && <span> → {toolExecuted.command}</span>}
        {toolExecuted.message && <div className="mt-0.5 opacity-70">{toolExecuted.message}</div>}
      </div>
    </div>
  )
}

function renderMarkdown(text) {
  return text
    .replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) =>
      `<pre><code class="language-${lang}">${escapeHtml(code.trim())}</code></pre>`)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/^[-*] (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>)/gs, '<ul>$1</ul>')
    .replace(/\n\n/g, '</p><p>')
    .replace(/^(?!<[houpl])/gm, '')
    .replace(/\n/g, ' ')
}

function escapeHtml(text) {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

export default function ChatMessage({ message }) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex gap-3 animate-fade-in ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
      {/* Avatar */}
      <div
        className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 mt-0.5"
        style={isUser ? {
          background: 'rgba(139, 92, 246, 0.15)',
          border: '1px solid rgba(139, 92, 246, 0.3)',
        } : {
          background: 'rgba(0, 212, 255, 0.1)',
          border: '1px solid rgba(0, 212, 255, 0.25)',
          boxShadow: '0 0 12px rgba(0, 212, 255, 0.15)',
        }}
      >
        {isUser
          ? <User size={14} className="text-purple-400" />
          : <Bot size={14} className="text-cyan-400" />
        }
      </div>

      {/* Bubble */}
      <div className={`flex flex-col gap-1 max-w-[78%] ${isUser ? 'items-end' : 'items-start'}`}>
        {/* Name */}
        <span className="text-xs font-medium px-1" style={{ color: isUser ? '#a78bfa' : '#00d4ff', opacity: 0.7 }}>
          {isUser ? 'You' : 'Jarvis'}
        </span>

        {/* Message content */}
        <div
          className="rounded-2xl px-4 py-3 text-sm leading-relaxed"
          style={isUser ? {
            background: 'rgba(139, 92, 246, 0.12)',
            border: '1px solid rgba(139, 92, 246, 0.2)',
            borderBottomRightRadius: 6,
            color: '#e8e0ff',
          } : {
            background: 'rgba(0, 212, 255, 0.04)',
            border: '1px solid rgba(0, 212, 255, 0.12)',
            borderBottomLeftRadius: 6,
          }}
        >
          {isUser ? (
            <span className="text-gray-200">{message.content}</span>
          ) : (
            <div
              className="prose-dark"
              dangerouslySetInnerHTML={{ __html: renderMarkdown(message.content) }}
            />
          )}

          {/* Tool execution card */}
          {!isUser && message.tool_executed && (
            <ToolCard toolExecuted={message.tool_executed} />
          )}
        </div>

        {/* Metadata badges */}
        {!isUser && (message.duration_ms || message.rag_used || message.memory_used) && (
          <div className="flex items-center gap-2 px-1">
            {message.duration_ms && (
              <span className="flex items-center gap-1 text-gray-600" style={{ fontSize: 10 }}>
                <Clock size={9} />
                {message.duration_ms > 1000
                  ? `${(message.duration_ms / 1000).toFixed(1)}s`
                  : `${Math.round(message.duration_ms)}ms`}
              </span>
            )}
            {message.rag_used && (
              <span className="flex items-center gap-1 badge"
                style={{ background: 'rgba(99,102,241,0.1)', color: '#818cf8', fontSize: 10 }}>
                <Database size={8} />RAG
              </span>
            )}
            {message.memory_used && (
              <span className="flex items-center gap-1 badge"
                style={{ background: 'rgba(168,85,247,0.1)', color: '#c084fc', fontSize: 10 }}>
                <Brain size={8} />Memory
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
