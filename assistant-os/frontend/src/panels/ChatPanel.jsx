/**
 * ChatPanel.jsx — Futuristic main chat interface
 */
import React, { useRef, useEffect, useState } from 'react'
import { Trash2, Bot, Zap, Globe, Terminal } from 'lucide-react'
import ChatMessage from '../components/ChatMessage'
import ChatInput from '../components/ChatInput'
import ChatSettings from '../components/ChatSettings'
import { useChat } from '../hooks/useChat'

const SUGGESTIONS = [
  { icon: Globe,    text: 'Open Google',        desc: 'Launch browser' },
  { icon: Terminal, text: 'Open VS Code',        desc: 'Start editor' },
  { icon: Bot,      text: 'What can you do?',    desc: 'Capabilities' },
  { icon: Zap,      text: 'Open YouTube',        desc: 'Launch browser' },
]

function TypingIndicator() {
  return (
    <div className="flex gap-3 animate-fade-in">
      <div
        className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{
          background: 'rgba(0, 212, 255, 0.1)',
          border: '1px solid rgba(0, 212, 255, 0.25)',
          boxShadow: '0 0 12px rgba(0, 212, 255, 0.15)',
        }}
      >
        <Bot size={14} className="text-cyan-400" />
      </div>
      <div
        className="rounded-2xl rounded-tl-md px-4 py-3"
        style={{
          background: 'rgba(0, 212, 255, 0.04)',
          border: '1px solid rgba(0, 212, 255, 0.12)',
        }}
      >
        <div className="flex gap-1.5 items-center h-4">
          <span className="typing-dot" />
          <span className="typing-dot" />
          <span className="typing-dot" />
        </div>
      </div>
    </div>
  )
}

function EmptyState({ onSuggestion }) {
  return (
    <div className="flex flex-col items-center justify-center h-full gap-8 px-4 text-center">
      {/* Central orb */}
      <div className="relative">
        {/* Outer rings */}
        <div
          className="absolute inset-0 rounded-full animate-pulse-slow"
          style={{
            margin: -20,
            background: 'radial-gradient(circle, rgba(0,212,255,0.06) 0%, transparent 70%)',
          }}
        />
        <div
          className="w-20 h-20 rounded-2xl flex items-center justify-center"
          style={{
            background: 'rgba(0, 212, 255, 0.08)',
            border: '1px solid rgba(0, 212, 255, 0.25)',
            boxShadow: '0 0 40px rgba(0, 212, 255, 0.15)',
          }}
        >
          <Bot size={32} className="text-cyan-400" style={{ filter: 'drop-shadow(0 0 8px rgba(0, 212, 255, 0.6))' }} />
        </div>
      </div>

      {/* Text */}
      <div>
        <h2
          className="text-2xl font-bold mb-2 text-glow"
          style={{ fontFamily: 'Orbitron, sans-serif', color: '#00d4ff', letterSpacing: '0.05em' }}
        >
          JARVIS
        </h2>
        <p className="text-gray-500 text-sm max-w-xs leading-relaxed">
          Your local AI assistant. Chat, control your PC, search documents, and automate tasks — all offline.
        </p>
      </div>

      {/* Suggestion chips */}
      <div className="grid grid-cols-2 gap-2 w-full max-w-sm">
        {SUGGESTIONS.map(({ icon: Icon, text, desc }) => (
          <button
            key={text}
            onClick={() => onSuggestion(text)}
            className="flex items-center gap-2.5 text-left rounded-xl px-3 py-2.5 transition-all duration-200 group"
            style={{
              background: 'rgba(0, 212, 255, 0.04)',
              border: '1px solid rgba(0, 212, 255, 0.1)',
            }}
            onMouseEnter={e => {
              e.currentTarget.style.background = 'rgba(0, 212, 255, 0.08)'
              e.currentTarget.style.borderColor = 'rgba(0, 212, 255, 0.25)'
              e.currentTarget.style.boxShadow = '0 0 12px rgba(0, 212, 255, 0.08)'
            }}
            onMouseLeave={e => {
              e.currentTarget.style.background = 'rgba(0, 212, 255, 0.04)'
              e.currentTarget.style.borderColor = 'rgba(0, 212, 255, 0.1)'
              e.currentTarget.style.boxShadow = 'none'
            }}
          >
            <div
              className="w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0"
              style={{ background: 'rgba(0, 212, 255, 0.08)' }}
            >
              <Icon size={13} className="text-cyan-500" />
            </div>
            <div>
              <div className="text-xs font-medium text-gray-300">{text}</div>
              <div className="text-xs text-gray-600">{desc}</div>
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}

export default function ChatPanel() {
  const { messages, isLoading, error, chatSettings, sendMessage, clearChat, updateSettings } = useChat()
  const [showSettings, setShowSettings] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div
        className="flex items-center justify-between px-5 py-3 border-b"
        style={{
          background: 'rgba(3, 8, 16, 0.8)',
          borderColor: 'rgba(0, 212, 255, 0.08)',
          backdropFilter: 'blur(20px)',
        }}
      >
        <div className="flex items-center gap-3">
          <div
            className="w-2 h-2 rounded-full"
            style={{ background: '#00d4ff', boxShadow: '0 0 8px rgba(0, 212, 255, 0.8)' }}
          />
          <h2
            className="text-sm font-bold tracking-widest uppercase"
            style={{ fontFamily: 'Orbitron, sans-serif', color: '#00d4ff', fontSize: 11 }}
          >
            Chat Interface
          </h2>
          {chatSettings.useRag && (
            <span className="badge" style={{ background: 'rgba(99,102,241,0.1)', color: '#818cf8', fontSize: 10 }}>
              RAG
            </span>
          )}
          {chatSettings.useMemory && (
            <span className="badge" style={{ background: 'rgba(168,85,247,0.1)', color: '#c084fc', fontSize: 10 }}>
              MEMORY
            </span>
          )}
        </div>
        <button
          onClick={clearChat}
          className="btn-ghost p-1.5 rounded-lg"
          title="Clear conversation"
        >
          <Trash2 size={13} />
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-5 py-5 space-y-5">
        {messages.length === 0 ? (
          <EmptyState onSuggestion={sendMessage} />
        ) : (
          messages.map(msg => <ChatMessage key={msg.id} message={msg} />)
        )}
        {isLoading && <TypingIndicator />}
        {error && (
          <div className="flex justify-center">
            <span
              className="text-xs px-3 py-1.5 rounded-full"
              style={{ background: 'rgba(239,68,68,0.1)', color: '#f87171', border: '1px solid rgba(239,68,68,0.2)' }}
            >
              ⚠ {error}
            </span>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="relative">
        {showSettings && (
          <div className="absolute bottom-full left-0 right-0 px-4 pb-2">
            <div className="max-w-3xl mx-auto">
              <ChatSettings
                settings={chatSettings}
                onChange={updateSettings}
                onClose={() => setShowSettings(false)}
              />
            </div>
          </div>
        )}
        <ChatInput
          onSend={sendMessage}
          isLoading={isLoading}
          onSettingsToggle={() => setShowSettings(s => !s)}
        />
      </div>
    </div>
  )
}
