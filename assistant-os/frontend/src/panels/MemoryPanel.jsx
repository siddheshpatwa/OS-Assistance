/**
 * panels/MemoryPanel.jsx
 * =======================
 * View, add, and delete long-term memory entries and saved workflows.
 */

import React, { useState, useEffect } from 'react'
import { Brain, Plus, Trash2, Play, Loader2, ChevronDown, ChevronRight } from 'lucide-react'
import { memoryApi, workflowApi, toolsApi } from '../api/client'

const CATEGORIES = ['general', 'preference', 'fact', 'workflow']

function MemoryEntry({ entry, onDelete }) {
  const catColors = {
    preference: 'bg-purple-500/15 text-purple-400',
    fact: 'bg-blue-500/15 text-blue-400',
    workflow: 'bg-orange-500/15 text-orange-400',
    general: 'bg-gray-500/15 text-gray-400',
  }
  return (
    <div className="card p-3 flex items-start gap-3 group">
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <span className="text-sm text-white font-medium">{entry.key}</span>
          <span className={`badge ${catColors[entry.category] || catColors.general}`}>{entry.category}</span>
        </div>
        <p className="text-xs text-gray-400 break-words">{entry.value}</p>
      </div>
      <button
        onClick={() => onDelete(entry.key, entry.category)}
        className="opacity-0 group-hover:opacity-100 btn-ghost p-1 rounded text-red-400 transition-opacity flex-shrink-0"
      >
        <Trash2 size={12} />
      </button>
    </div>
  )
}

function WorkflowCard({ workflow, onDelete, onRun, isRunning }) {
  const [expanded, setExpanded] = useState(false)
  return (
    <div className="card overflow-hidden">
      <div className="p-3 flex items-center gap-3">
        <button onClick={() => setExpanded(e => !e)} className="flex-1 flex items-center gap-2 text-left">
          {expanded ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
          <div>
            <p className="text-sm text-white font-medium">{workflow.name}</p>
            <p className="text-xs text-gray-500">{workflow.steps?.length || 0} steps · {workflow.description}</p>
          </div>
        </button>
        <div className="flex gap-1">
          <button
            onClick={() => onRun(workflow.name)}
            disabled={isRunning}
            className="btn-primary px-2 py-1 text-xs flex items-center gap-1"
          >
            {isRunning ? <Loader2 size={10} className="animate-spin" /> : <Play size={10} />}
            Run
          </button>
          <button onClick={() => onDelete(workflow.name)} className="btn-ghost p-1 rounded text-red-400">
            <Trash2 size={12} />
          </button>
        </div>
      </div>
      {expanded && workflow.steps?.length > 0 && (
        <div className="border-t border-surface-600 px-3 py-2 space-y-1">
          {workflow.steps.map((step, i) => (
            <div key={i} className="flex items-center gap-2 text-xs text-gray-400">
              <span className="w-4 h-4 rounded-full bg-surface-600 flex items-center justify-center text-gray-500 flex-shrink-0">{i + 1}</span>
              <span className="badge bg-surface-600 text-gray-400">{step.type}</span>
              <span className="truncate">{step.command || step.app || step.url || step.message || step.description || ''}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function MemoryPanel() {
  const [memories, setMemories] = useState([])
  const [workflows, setWorkflows] = useState([])
  const [activeTab, setActiveTab] = useState('memory')
  const [runningWorkflow, setRunningWorkflow] = useState(null)
  const [showAddForm, setShowAddForm] = useState(false)
  const [form, setForm] = useState({ key: '', value: '', category: 'general' })
  const [toast, setToast] = useState(null)

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3000)
  }

  const loadAll = async () => {
    try {
      const [mems, wfs] = await Promise.all([memoryApi.list(), workflowApi.list()])
      setMemories(mems)
      setWorkflows(wfs)
    } catch {}
  }

  useEffect(() => { loadAll() }, [])

  const handleAddMemory = async (e) => {
    e.preventDefault()
    if (!form.key || !form.value) return
    try {
      await memoryApi.save(form.key, form.value, form.category)
      setForm({ key: '', value: '', category: 'general' })
      setShowAddForm(false)
      showToast('Memory saved')
      loadAll()
    } catch (err) { showToast(err.message, 'error') }
  }

  const handleDeleteMemory = async (key, category) => {
    try {
      await memoryApi.delete(key, category)
      showToast('Memory deleted')
      loadAll()
    } catch (err) { showToast(err.message, 'error') }
  }

  const handleRunWorkflow = async (name) => {
    setRunningWorkflow(name)
    try {
      const result = await toolsApi.runWorkflow(name)
      showToast(`Workflow "${name}": ${result.steps_succeeded}/${result.steps_total} steps OK`)
    } catch (err) { showToast(err.message, 'error') }
    finally { setRunningWorkflow(null) }
  }

  const handleDeleteWorkflow = async (name) => {
    try {
      await workflowApi.delete(name)
      showToast('Workflow deleted')
      loadAll()
    } catch (err) { showToast(err.message, 'error') }
  }

  return (
    <div className="flex flex-col h-full overflow-y-auto">
      <div className="px-4 py-3 border-b border-surface-600 bg-surface-800">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Brain size={16} className="text-accent" /> Memory & Workflows
        </h2>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-600 px-4">
        {['memory', 'workflows'].map(t => (
          <button key={t} onClick={() => setActiveTab(t)}
            className={`px-4 py-2.5 text-sm font-medium capitalize transition-colors border-b-2 -mb-px
              ${activeTab === t ? 'border-accent text-accent' : 'border-transparent text-gray-500 hover:text-white'}`}>
            {t} {t === 'memory' ? `(${memories.length})` : `(${workflows.length})`}
          </button>
        ))}
      </div>

      <div className="p-4 space-y-3">
        {activeTab === 'memory' && (
          <>
            <button onClick={() => setShowAddForm(s => !s)}
              className="btn-primary w-full flex items-center justify-center gap-2 text-sm">
              <Plus size={14} /> Add Memory
            </button>

            {showAddForm && (
              <form onSubmit={handleAddMemory} className="card p-3 space-y-2 animate-slide-up">
                <input value={form.key} onChange={e => setForm(f => ({ ...f, key: e.target.value }))}
                  placeholder="Key (e.g. user_name)" className="input-base w-full text-sm" />
                <input value={form.value} onChange={e => setForm(f => ({ ...f, value: e.target.value }))}
                  placeholder="Value (e.g. Alice)" className="input-base w-full text-sm" />
                <select value={form.category} onChange={e => setForm(f => ({ ...f, category: e.target.value }))}
                  className="input-base w-full text-sm">
                  {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
                <div className="flex gap-2">
                  <button type="submit" className="btn-primary flex-1 text-sm">Save</button>
                  <button type="button" onClick={() => setShowAddForm(false)} className="btn-ghost flex-1 text-sm">Cancel</button>
                </div>
              </form>
            )}

            {memories.length === 0
              ? <p className="text-center text-gray-600 text-sm py-8">No memories yet. Add facts, preferences, or notes.</p>
              : memories.map(m => <MemoryEntry key={`${m.key}-${m.category}`} entry={m} onDelete={handleDeleteMemory} />)
            }
          </>
        )}

        {activeTab === 'workflows' && (
          <>
            {workflows.length === 0
              ? (
                <div className="text-center py-8">
                  <p className="text-gray-600 text-sm mb-2">No workflows saved yet.</p>
                  <p className="text-gray-700 text-xs">Use POST /workflows to save automation sequences.</p>
                </div>
              )
              : workflows.map(w => (
                <WorkflowCard key={w.name} workflow={w}
                  onDelete={handleDeleteWorkflow}
                  onRun={handleRunWorkflow}
                  isRunning={runningWorkflow === w.name} />
              ))
            }
          </>
        )}
      </div>

      {toast && (
        <div className={`fixed bottom-4 right-4 px-4 py-2.5 rounded-lg shadow-lg text-sm animate-slide-up
          ${toast.type === 'error' ? 'bg-red-500/20 text-red-300 border border-red-500/30'
          : 'bg-green-500/20 text-green-300 border border-green-500/30'}`}>
          {toast.msg}
        </div>
      )}
    </div>
  )
}
