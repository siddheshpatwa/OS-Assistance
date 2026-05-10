/**
 * panels/ToolsPanel.jsx
 * ======================
 * Run tools: shell commands, app launcher, URL opener, system info.
 */

import React, { useState, useEffect } from 'react'
import { Wrench, Terminal, AppWindow, Globe, Cpu, Play, Loader2, CheckCircle, XCircle } from 'lucide-react'
import { toolsApi } from '../api/client'

function ResultBox({ result }) {
  if (!result) return null
  const ok = result.success
  return (
    <div className={`mt-2 rounded-lg p-3 text-xs font-mono border
      ${ok ? 'bg-green-500/5 border-green-500/20 text-green-300' : 'bg-red-500/5 border-red-500/20 text-red-300'}`}>
      <div className="flex items-center gap-1.5 mb-1 font-sans font-medium">
        {ok ? <CheckCircle size={12} /> : <XCircle size={12} />}
        {ok ? 'Success' : 'Failed'}
        {result.result?.duration_ms && <span className="text-gray-500 font-normal ml-auto">{result.result.duration_ms}ms</span>}
      </div>
      <pre className="whitespace-pre-wrap break-all text-gray-300">
        {result.message || result.result?.stdout || result.result?.stderr || JSON.stringify(result.result, null, 2)}
      </pre>
    </div>
  )
}

function ShellTool() {
  const [cmd, setCmd] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  const run = async (e) => {
    e.preventDefault()
    if (!cmd.trim()) return
    setLoading(true)
    try { setResult(await toolsApi.run('shell', { command: cmd })) }
    catch (err) { setResult({ success: false, message: err.message }) }
    finally { setLoading(false) }
  }

  return (
    <div className="card p-4">
      <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-3">
        <Terminal size={14} className="text-green-400" /> Shell Command
      </h3>
      <form onSubmit={run} className="flex gap-2">
        <input value={cmd} onChange={e => setCmd(e.target.value)}
          placeholder="echo Hello World" className="input-base flex-1 text-sm font-mono" />
        <button type="submit" disabled={loading || !cmd.trim()} className="btn-primary px-3">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
        </button>
      </form>
      <ResultBox result={result} />
    </div>
  )
}

function AppLauncherTool() {
  const [app, setApp] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [apps, setApps] = useState({})

  useEffect(() => {
    toolsApi.listApps().then(d => setApps(d.apps || {})).catch(() => {})
  }, [])

  const run = async (appName) => {
    const target = appName || app
    if (!target.trim()) return
    setLoading(true)
    try { setResult(await toolsApi.run('open_app', { app: target })) }
    catch (err) { setResult({ success: false, message: err.message }) }
    finally { setLoading(false) }
  }

  const quickApps = ['vscode', 'terminal', 'chrome', 'firefox', 'explorer', 'calculator']

  return (
    <div className="card p-4">
      <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-3">
        <AppWindow size={14} className="text-blue-400" /> Launch App
      </h3>
      <div className="flex gap-2 mb-3">
        <input value={app} onChange={e => setApp(e.target.value)}
          placeholder="App name (e.g. vscode)" className="input-base flex-1 text-sm" />
        <button onClick={() => run()} disabled={loading || !app.trim()} className="btn-primary px-3">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
        </button>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {quickApps.map(a => (
          <button key={a} onClick={() => run(a)}
            className="text-xs px-2.5 py-1 bg-surface-600 hover:bg-surface-500 text-gray-300 rounded-lg transition-colors">
            {a}
          </button>
        ))}
      </div>
      <ResultBox result={result} />
    </div>
  )
}

function UrlTool() {
  const [url, setUrl] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  const run = async (e) => {
    e.preventDefault()
    if (!url.trim()) return
    setLoading(true)
    try { setResult(await toolsApi.run('open_url', { url })) }
    catch (err) { setResult({ success: false, message: err.message }) }
    finally { setLoading(false) }
  }

  return (
    <div className="card p-4">
      <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-3">
        <Globe size={14} className="text-purple-400" /> Open URL
      </h3>
      <form onSubmit={run} className="flex gap-2">
        <input value={url} onChange={e => setUrl(e.target.value)}
          placeholder="https://github.com" className="input-base flex-1 text-sm" />
        <button type="submit" disabled={loading || !url.trim()} className="btn-primary px-3">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
        </button>
      </form>
      <ResultBox result={result} />
    </div>
  )
}

function SystemInfoTool() {
  const [info, setInfo] = useState(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try { setInfo(await toolsApi.systemInfo()) }
    catch {}
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const Bar = ({ label, value }) => (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-gray-400">{label}</span>
        <span className="text-white font-mono">{value}%</span>
      </div>
      <div className="h-1.5 bg-surface-600 rounded-full overflow-hidden">
        <div className="h-full bg-accent rounded-full transition-all" style={{ width: `${value}%` }} />
      </div>
    </div>
  )

  return (
    <div className="card p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <Cpu size={14} className="text-orange-400" /> System Info
        </h3>
        <button onClick={load} disabled={loading} className="btn-ghost p-1 rounded text-xs">
          {loading ? <Loader2 size={12} className="animate-spin" /> : 'Refresh'}
        </button>
      </div>
      {info ? (
        <div className="space-y-3">
          <p className="text-xs text-gray-500">{info.platform} · Python {info.python_version}</p>
          <Bar label="CPU" value={info.cpu_percent || 0} />
          <Bar label={`RAM (${info.memory_used_gb}/${info.memory_total_gb} GB)`} value={info.memory_percent || 0} />
          <Bar label={`Disk (${info.disk_used_gb}/${info.disk_total_gb} GB)`} value={info.disk_percent || 0} />
        </div>
      ) : (
        <p className="text-xs text-gray-600">Loading system info...</p>
      )}
    </div>
  )
}

export default function ToolsPanel() {
  return (
    <div className="flex flex-col h-full overflow-y-auto">
      <div className="px-4 py-3 border-b border-surface-600 bg-surface-800">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Wrench size={16} className="text-accent" /> Tools & Automation
        </h2>
      </div>
      <div className="p-4 space-y-4">
        <SystemInfoTool />
        <ShellTool />
        <AppLauncherTool />
        <UrlTool />
      </div>
    </div>
  )
}
