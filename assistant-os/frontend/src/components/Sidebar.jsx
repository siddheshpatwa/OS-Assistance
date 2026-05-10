/**
 * Sidebar.jsx — Futuristic navigation panel
 */
import React from 'react'
import {
  Bot, FileText, Brain, Wrench, Bug, ChevronRight
} from 'lucide-react'

const NAV_ITEMS = [
  { id: 'chat',      icon: Bot,      label: 'Chat',      desc: 'Talk to Jarvis' },
  { id: 'documents', icon: FileText,  label: 'Documents', desc: 'Knowledge base' },
  { id: 'memory',    icon: Brain,     label: 'Memory',    desc: 'Stored context' },
  { id: 'tools',     icon: Wrench,    label: 'Tools',     desc: 'Automation' },
  { id: 'debug',     icon: Bug,       label: 'Debug',     desc: 'Observability' },
]

export default function Sidebar({ activeTab, onTabChange }) {
  return (
    <aside
      className="w-56 flex-shrink-0 flex flex-col border-r"
      style={{
        background: 'rgba(3, 8, 16, 0.95)',
        borderColor: 'rgba(0, 212, 255, 0.08)',
        backdropFilter: 'blur(20px)',
      }}
    >
      {/* Logo */}
      <div className="px-4 pt-6 pb-5">
        <div className="flex items-center gap-2.5">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
            style={{
              background: 'rgba(0, 212, 255, 0.1)',
              border: '1px solid rgba(0, 212, 255, 0.3)',
              boxShadow: '0 0 16px rgba(0, 212, 255, 0.2)',
            }}
          >
            <Bot size={16} className="text-cyan-500" />
          </div>
          <div>
            <div
              className="text-sm font-bold tracking-wider uppercase text-glow"
              style={{ fontFamily: 'Orbitron, sans-serif', color: '#00d4ff', letterSpacing: '0.1em' }}
            >
              Jarvis
            </div>
            <div className="text-xs text-gray-600 -mt-0.5">AI Assistant OS</div>
          </div>
        </div>

        {/* Separator */}
        <div
          className="mt-4 h-px"
          style={{ background: 'linear-gradient(90deg, rgba(0,212,255,0.2), transparent)' }}
        />
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map(({ id, icon: Icon, label, desc }) => {
          const isActive = activeTab === id
          return (
            <button
              key={id}
              onClick={() => onTabChange(id)}
              className={`nav-item w-full text-left group ${isActive ? 'active' : ''}`}
            >
              <div
                className="w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 transition-all duration-200"
                style={isActive ? {
                  background: 'rgba(0, 212, 255, 0.15)',
                  boxShadow: '0 0 10px rgba(0, 212, 255, 0.2)',
                } : {
                  background: 'rgba(255,255,255,0.03)',
                }}
              >
                <Icon size={14} className={isActive ? 'text-cyan-500' : 'text-gray-500 group-hover:text-cyan-500'} />
              </div>
              <div className="flex-1 min-w-0">
                <div className={`text-xs font-semibold ${isActive ? 'text-cyan-400' : 'text-gray-400 group-hover:text-cyan-400'}`}>
                  {label}
                </div>
                <div className="text-xs text-gray-600 truncate">{desc}</div>
              </div>
              {isActive && <ChevronRight size={12} className="text-cyan-500 opacity-60" />}
            </button>
          )
        })}
      </nav>

      {/* Footer */}
      <div className="p-4">
        <div
          className="rounded-lg p-2.5 text-center"
          style={{ background: 'rgba(0,212,255,0.03)', border: '1px solid rgba(0,212,255,0.08)' }}
        >
          <div className="text-xs text-gray-600">Fully Local · Private</div>
          <div className="text-xs text-gray-700 mt-0.5">No data leaves your PC</div>
        </div>
      </div>
    </aside>
  )
}
