/**
 * panels/DocumentsPanel.jsx
 * ==========================
 * Upload documents, view the knowledge base, search chunks.
 */

import React, { useState, useEffect, useRef } from 'react'
import { Upload, FileText, Trash2, Search, Loader2, CheckCircle, AlertCircle, File } from 'lucide-react'
import { docsApi } from '../api/client'

function UploadZone({ onUpload, isUploading }) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)

  const handleFiles = (files) => {
    Array.from(files).forEach(f => onUpload(f))
  }

  return (
    <div
      onDragOver={e => { e.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={e => { e.preventDefault(); setDragging(false); handleFiles(e.dataTransfer.files) }}
      onClick={() => inputRef.current?.click()}
      className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors
        ${dragging ? 'border-accent bg-accent/5' : 'border-surface-500 hover:border-accent/50 hover:bg-surface-700/50'}`}
    >
      <input ref={inputRef} type="file" multiple accept=".pdf,.txt,.csv,.md" className="hidden"
        onChange={e => handleFiles(e.target.files)} />
      {isUploading
        ? <Loader2 size={24} className="mx-auto text-accent animate-spin mb-2" />
        : <Upload size={24} className="mx-auto text-gray-500 mb-2" />
      }
      <p className="text-sm text-gray-400">
        {isUploading ? 'Uploading...' : 'Drop files here or click to upload'}
      </p>
      <p className="text-xs text-gray-600 mt-1">PDF · TXT · CSV · Markdown</p>
    </div>
  )
}

function DocumentCard({ doc, onDelete }) {
  const icons = { pdf: '📄', txt: '📝', csv: '📊', md: '📋' }
  return (
    <div className="card p-3 flex items-center gap-3 group">
      <span className="text-xl">{icons[doc.file_type] || '📁'}</span>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-white font-medium truncate">{doc.filename}</p>
        <p className="text-xs text-gray-500">
          {doc.chunk_count} chunks · {(doc.char_count / 1000).toFixed(1)}k chars
        </p>
      </div>
      <button
        onClick={() => onDelete(doc.doc_id)}
        className="opacity-0 group-hover:opacity-100 btn-ghost p-1.5 rounded text-red-400 hover:text-red-300 transition-opacity"
      >
        <Trash2 size={14} />
      </button>
    </div>
  )
}

export default function DocumentsPanel() {
  const [docs, setDocs] = useState([])
  const [isUploading, setIsUploading] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [isSearching, setIsSearching] = useState(false)
  const [toast, setToast] = useState(null)

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3000)
  }

  const loadDocs = async () => {
    try { setDocs(await docsApi.list()) } catch {}
  }

  useEffect(() => { loadDocs() }, [])

  const handleUpload = async (file) => {
    setIsUploading(true)
    try {
      const result = await docsApi.upload(file)
      if (result.status === 'already_exists') {
        showToast(`"${file.name}" already in knowledge base`, 'warning')
      } else {
        showToast(`"${file.name}" ingested — ${result.chunk_count} chunks`)
        loadDocs()
      }
    } catch (err) {
      showToast(`Upload failed: ${err.message}`, 'error')
    } finally {
      setIsUploading(false)
    }
  }

  const handleDelete = async (docId) => {
    try {
      await docsApi.delete(docId)
      showToast('Document removed')
      loadDocs()
    } catch (err) {
      showToast(`Delete failed: ${err.message}`, 'error')
    }
  }

  const handleSearch = async (e) => {
    e.preventDefault()
    if (!searchQuery.trim()) return
    setIsSearching(true)
    try {
      const data = await docsApi.search(searchQuery)
      setSearchResults(data.results || [])
    } catch (err) {
      showToast(`Search failed: ${err.message}`, 'error')
    } finally {
      setIsSearching(false)
    }
  }

  return (
    <div className="flex flex-col h-full overflow-y-auto">
      {/* Header */}
      <div className="px-4 py-3 border-b border-surface-600 bg-surface-800">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <FileText size={16} className="text-accent" /> Knowledge Base
        </h2>
        <p className="text-xs text-gray-500 mt-0.5">{docs.length} documents · {docs.reduce((s, d) => s + d.chunk_count, 0)} chunks</p>
      </div>

      <div className="p-4 space-y-4">
        {/* Upload */}
        <UploadZone onUpload={handleUpload} isUploading={isUploading} />

        {/* Documents list */}
        {docs.length > 0 && (
          <div>
            <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Documents</h3>
            <div className="space-y-2">
              {docs.map(doc => (
                <DocumentCard key={doc.doc_id} doc={doc} onDelete={handleDelete} />
              ))}
            </div>
          </div>
        )}

        {/* Search */}
        <div>
          <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Semantic Search</h3>
          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              placeholder="Search knowledge base..."
              className="input-base flex-1 text-sm"
            />
            <button type="submit" disabled={isSearching} className="btn-primary px-3">
              {isSearching ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
            </button>
          </form>

          {searchResults.length > 0 && (
            <div className="mt-3 space-y-2">
              {searchResults.map((r, i) => (
                <div key={i} className="card p-3">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs text-gray-500">{r.source}</span>
                    <span className="badge bg-green-500/15 text-green-400">
                      {(r.score * 100).toFixed(0)}% match
                    </span>
                  </div>
                  <p className="text-xs text-gray-300 leading-relaxed line-clamp-4">{r.text}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Toast */}
      {toast && (
        <div className={`fixed bottom-4 right-4 flex items-center gap-2 px-4 py-2.5 rounded-lg shadow-lg text-sm animate-slide-up
          ${toast.type === 'error' ? 'bg-red-500/20 text-red-300 border border-red-500/30'
          : toast.type === 'warning' ? 'bg-yellow-500/20 text-yellow-300 border border-yellow-500/30'
          : 'bg-green-500/20 text-green-300 border border-green-500/30'}`}>
          {toast.type === 'error' ? <AlertCircle size={14} /> : <CheckCircle size={14} />}
          {toast.msg}
        </div>
      )}
    </div>
  )
}
