/**
 * App.jsx — Root layout with futuristic design
 */
import React, { useState, useEffect } from 'react'
import Sidebar from './components/Sidebar'
import ChatPanel from './panels/ChatPanel'
import DocumentsPanel from './panels/DocumentsPanel'
import MemoryPanel from './panels/MemoryPanel'
import ToolsPanel from './panels/ToolsPanel'
import DebugPanel from './panels/DebugPanel'
import { healthCheck } from './api/client'

const PANELS = {
  chat: ChatPanel,
  documents: DocumentsPanel,
  memory: MemoryPanel,
  tools: ToolsPanel,
  debug: DebugPanel,
}

export default function App() {
  const [activeTab, setActiveTab] = useState('chat')
  const [backendStatus, setBackendStatus] = useState('checking')

  useEffect(() => {
    healthCheck()
      .then(() => setBackendStatus('ok'))
      .catch(() => setBackendStatus('error'))
  }, [])

  const ActivePanel = PANELS[activeTab] || ChatPanel

  return (
    <div className="flex h-screen bg-surface-950 bg-grid overflow-hidden">
      {/* Ambient glow effects */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-0 left-1/4 w-96 h-96 bg-cyan-500/3 rounded-full blur-3xl" />
        <div className="absolute bottom-0 right-1/4 w-64 h-64 bg-cyan-500/2 rounded-full blur-3xl" />
      </div>

      <Sidebar activeTab={activeTab} onTabChange={setActiveTab} />

      <div className="flex-1 flex flex-col min-w-0 relative">
        {/* Backend offline banner */}
        {backendStatus === 'error' && (
          <div className="bg-red-500/10 border-b border-red-500/20 px-4 py-2 text-xs text-red-400 text-center flex items-center justify-center gap-2">
            <span className="w-1.5 h-1.5 bg-red-400 rounded-full animate-pulse" />
            Backend not reachable — start with{' '}
            <code className="font-mono bg-red-500/10 px-1.5 py-0.5 rounded border border-red-500/20">
              python main.py
            </code>
          </div>
        )}

        {/* Status dot (connected) */}
        {backendStatus === 'ok' && (
          <div className="absolute top-3 right-4 flex items-center gap-1.5 z-10">
            <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-pulse" style={{ boxShadow: '0 0 6px #10b981' }} />
            <span className="text-xs text-gray-600">online</span>
          </div>
        )}

        <div className="flex-1 overflow-hidden">
          <ActivePanel />
        </div>
      </div>
    </div>
  )
}
