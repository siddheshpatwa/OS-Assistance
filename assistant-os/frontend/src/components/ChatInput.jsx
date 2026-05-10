/**
 * ChatInput.jsx — Futuristic input with animated voice orb
 */
import React, { useState, useRef, useEffect } from 'react'
import { Send, Mic, MicOff, Loader2, Settings2, Zap } from 'lucide-react'
import { useVoice } from '../hooks/useVoice'

function VoiceOrb({ isRecording, isTranscribing, onClick, disabled }) {
  return (
    <div className="relative flex items-center justify-center">
      {/* Ripple rings when recording */}
      {isRecording && (
        <>
          <div
            className="absolute rounded-full voice-orb-ring"
            style={{ width: 36, height: 36, background: 'rgba(0, 212, 255, 0.15)', border: '1px solid rgba(0, 212, 255, 0.3)' }}
          />
          <div
            className="absolute rounded-full voice-orb-ring"
            style={{ width: 36, height: 36, background: 'rgba(0, 212, 255, 0.1)', border: '1px solid rgba(0, 212, 255, 0.2)', animationDelay: '0.6s' }}
          />
        </>
      )}

      {/* Main orb button */}
      <button
        onClick={onClick}
        disabled={disabled}
        title={isRecording ? 'Stop recording' : 'Voice input'}
        className={`relative z-10 w-9 h-9 rounded-xl flex items-center justify-center transition-all duration-300 ${isRecording ? 'voice-orb-active' : ''}`}
        style={isRecording ? {
          background: 'rgba(0, 212, 255, 0.2)',
          border: '1px solid rgba(0, 212, 255, 0.6)',
          boxShadow: '0 0 20px rgba(0, 212, 255, 0.5)',
        } : isTranscribing ? {
          background: 'rgba(255, 170, 0, 0.1)',
          border: '1px solid rgba(255, 170, 0, 0.4)',
        } : {
          background: 'rgba(255,255,255,0.03)',
          border: '1px solid rgba(255,255,255,0.08)',
        }}
      >
        {isTranscribing
          ? <Loader2 size={15} className="animate-spin text-yellow-400" />
          : isRecording
          ? <MicOff size={15} className="text-cyan-400" />
          : <Mic size={15} className="text-gray-500" />
        }
      </button>
    </div>
  )
}

export default function ChatInput({ onSend, isLoading, onSettingsToggle }) {
  const [text, setText] = useState('')
  const textareaRef = useRef(null)

  const { isRecording, isTranscribing, toggleRecording } = useVoice((transcribed) => {
    setText(transcribed)
    textareaRef.current?.focus()
  })

  useEffect(() => {
    const ta = textareaRef.current
    if (!ta) return
    ta.style.height = 'auto'
    ta.style.height = Math.min(ta.scrollHeight, 160) + 'px'
  }, [text])

  const handleSend = () => {
    if (!text.trim() || isLoading) return
    onSend(text.trim())
    setText('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const canSend = text.trim() && !isLoading

  return (
    <div
      className="border-t p-4"
      style={{
        background: 'rgba(3, 8, 16, 0.95)',
        borderColor: 'rgba(0, 212, 255, 0.08)',
        backdropFilter: 'blur(20px)',
      }}
    >
      <div className="max-w-3xl mx-auto">
        {/* Recording status bar */}
        {isRecording && (
          <div className="mb-2 flex items-center gap-2 px-3 py-1.5 rounded-lg animate-fade-in"
            style={{ background: 'rgba(0, 212, 255, 0.06)', border: '1px solid rgba(0, 212, 255, 0.15)' }}>
            <span className="w-2 h-2 bg-cyan-400 rounded-full animate-pulse"
              style={{ boxShadow: '0 0 6px rgba(0, 212, 255, 0.8)' }} />
            <span className="text-xs text-cyan-400 font-medium">Listening... speak now</span>
          </div>
        )}

        {/* Input container */}
        <div
          className="flex items-end gap-2 rounded-2xl px-3 py-2 transition-all duration-300"
          style={isRecording ? {
            background: 'rgba(0, 212, 255, 0.05)',
            border: '1px solid rgba(0, 212, 255, 0.35)',
            boxShadow: '0 0 20px rgba(0, 212, 255, 0.08)',
          } : {
            background: 'rgba(6, 12, 22, 0.8)',
            border: '1px solid rgba(0, 212, 255, 0.12)',
          }}
        >
          {/* Textarea */}
          <textarea
            ref={textareaRef}
            value={text}
            onChange={e => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              isRecording ? '' :
              isTranscribing ? 'Processing audio...' :
              'Message Jarvis — or try "open google", "open vscode"...'
            }
            disabled={isLoading || isRecording || isTranscribing}
            rows={1}
            className="flex-1 bg-transparent text-gray-200 placeholder-gray-700 text-sm
                       resize-none outline-none py-2 min-h-[36px] max-h-[160px]"
          />

          {/* Actions */}
          <div className="flex items-center gap-1.5 pb-1.5">
            {/* Settings */}
            <button
              onClick={onSettingsToggle}
              className="btn-ghost w-8 h-8 rounded-lg flex items-center justify-center"
              title="Settings"
            >
              <Settings2 size={14} />
            </button>

            {/* Voice orb */}
            <VoiceOrb
              isRecording={isRecording}
              isTranscribing={isTranscribing}
              onClick={toggleRecording}
              disabled={isLoading}
            />

            {/* Send */}
            <button
              onClick={handleSend}
              disabled={!canSend}
              className="w-9 h-9 rounded-xl flex items-center justify-center transition-all duration-200 disabled:opacity-30 disabled:cursor-not-allowed"
              style={canSend ? {
                background: 'rgba(0, 212, 255, 0.15)',
                border: '1px solid rgba(0, 212, 255, 0.4)',
                boxShadow: '0 0 14px rgba(0, 212, 255, 0.2)',
              } : {
                background: 'rgba(255,255,255,0.03)',
                border: '1px solid rgba(255,255,255,0.06)',
              }}
            >
              {isLoading
                ? <Loader2 size={14} className="animate-spin text-cyan-400" />
                : <Send size={14} className={canSend ? 'text-cyan-400' : 'text-gray-600'} />
              }
            </button>
          </div>
        </div>

        {/* Hint */}
        <div className="flex items-center justify-center gap-1.5 mt-2">
          <Zap size={9} className="text-gray-700" />
          <p className="text-center text-gray-700" style={{ fontSize: 10 }}>
            Fully local · private · try <span className="text-gray-600 font-mono">"open google"</span> or <span className="text-gray-600 font-mono">"open vscode"</span>
          </p>
        </div>
      </div>
    </div>
  )
}
