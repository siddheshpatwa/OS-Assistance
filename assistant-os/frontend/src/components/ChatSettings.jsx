/**
 * ChatSettings.jsx — Settings panel with futuristic styling
 */
import React from 'react'
import { X, Database, Brain, Thermometer } from 'lucide-react'

function Toggle({ active, onToggle }) {
  return (
    <button
      onClick={onToggle}
      className="relative w-10 h-5 rounded-full transition-all duration-300"
      style={active ? {
        background: 'rgba(0, 212, 255, 0.3)',
        border: '1px solid rgba(0, 212, 255, 0.5)',
        boxShadow: '0 0 10px rgba(0, 212, 255, 0.2)',
      } : {
        background: 'rgba(255,255,255,0.06)',
        border: '1px solid rgba(255,255,255,0.1)',
      }}
    >
      <span
        className="absolute top-0.5 w-4 h-4 rounded-full shadow transition-transform duration-300"
        style={{
          transform: active ? 'translateX(20px)' : 'translateX(1px)',
          background: active ? '#00d4ff' : '#4a5568',
          boxShadow: active ? '0 0 6px rgba(0, 212, 255, 0.6)' : 'none',
        }}
      />
    </button>
  )
}

export default function ChatSettings({ settings, onChange, onClose }) {
  return (
    <div
      className="rounded-xl p-4 shadow-xl z-10 animate-fade-in"
      style={{
        background: 'rgba(3, 8, 16, 0.95)',
        border: '1px solid rgba(0, 212, 255, 0.15)',
        backdropFilter: 'blur(20px)',
        boxShadow: '0 0 40px rgba(0, 0, 0, 0.8), 0 0 20px rgba(0, 212, 255, 0.05)',
      }}
    >
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-xs font-bold tracking-widest uppercase" style={{ color: '#00d4ff', fontFamily: 'Orbitron, sans-serif' }}>
          Settings
        </h3>
        <button onClick={onClose} className="btn-ghost p-1 rounded-lg">
          <X size={13} />
        </button>
      </div>

      <div className="space-y-4">
        {/* RAG */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Database size={13} className="text-indigo-400" />
            <div>
              <p className="text-xs font-medium text-gray-300">Knowledge Retrieval</p>
              <p className="text-xs text-gray-600">Search your uploaded docs</p>
            </div>
          </div>
          <Toggle active={settings.useRag} onToggle={() => onChange({ useRag: !settings.useRag })} />
        </div>

        {/* Memory */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Brain size={13} className="text-purple-400" />
            <div>
              <p className="text-xs font-medium text-gray-300">Long-term Memory</p>
              <p className="text-xs text-gray-600">Use saved facts & preferences</p>
            </div>
          </div>
          <Toggle active={settings.useMemory} onToggle={() => onChange({ useMemory: !settings.useMemory })} />
        </div>

        {/* Temperature */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2.5">
              <Thermometer size={13} className="text-orange-400" />
              <p className="text-xs font-medium text-gray-300">Temperature</p>
            </div>
            <span className="text-xs font-mono" style={{ color: '#00d4ff' }}>
              {settings.temperature ?? '0.7'}
            </span>
          </div>
          <input
            type="range" min="0" max="1.5" step="0.1"
            value={settings.temperature ?? 0.7}
            onChange={e => onChange({ temperature: parseFloat(e.target.value) })}
            className="w-full"
            style={{ accentColor: '#00d4ff' }}
          />
          <div className="flex justify-between text-xs text-gray-700 mt-1">
            <span>Focused</span>
            <span>Creative</span>
          </div>
        </div>
      </div>
    </div>
  )
}
