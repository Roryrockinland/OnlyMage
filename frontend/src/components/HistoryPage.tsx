import React, { useEffect, useState } from 'react'
import { Database, Download, RotateCcw, Trash2, Upload } from 'lucide-react'
import { api } from '../api'
import { getMirroredHistoryLocal, mirrorHistoryLocal } from '../db'
import { formatBytes, type Recipe, type RunResult } from '../types'

interface Props {
  lang: 'id' | 'en'
  onReloadRecipe: (recipe: Recipe, inputRelPath?: string) => void
  onRefreshStats: () => void
  notify: (msg: string, type?: 'ok' | 'err') => void
}

export const HistoryPage: React.FC<Props> = ({ lang, onReloadRecipe, onRefreshStats, notify }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [items, setItems] = useState<RunResult[]>([])
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const [sourceLabel, setSourceLabel] = useState<'sqlite' | 'indexeddb'>('sqlite')

  const load = async (q = search) => {
    try {
      const res = await api.history(q)
      setItems(res.items)
      setSourceLabel('sqlite')
      mirrorHistoryLocal(res.items)
    } catch {
      const local = await getMirroredHistoryLocal()
      setItems(local)
      setSourceLabel('indexeddb')
    }
  }

  useEffect(() => {
    load('')
  }, [])

  const handleDelete = async (ids: string[]) => {
    if (!ids.length || !window.confirm(t(`Hapus ${ids.length} entri history?`, `Delete ${ids.length} history entry(s)?`))) return
    try {
      await api.deleteHistory(ids)
      setSelected([])
      load(search)
      onRefreshStats()
      notify(t(`${ids.length} history dihapus.`, `${ids.length} history entry(s) deleted.`))
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const handleImport = async (file: File | null) => {
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch('/api/history/import', { method: 'POST', body: fd })
    if (res.ok) {
      const data = await res.json()
      notify(t(`Backup di-import: ${data.runs_added} history, ${data.presets_added} preset.`, `Backup imported: ${data.runs_added} history, ${data.presets_added} preset(s).`))
      load('')
      onRefreshStats()
    } else {
      notify(t('Gagal import backup JSON', 'Failed to import JSON backup'), 'err')
    }
  }

  return (
    <div className="space-y-4">
      <div className="om-card p-3 flex flex-wrap items-center gap-2 text-xs">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[var(--accent-soft)] om-accent-text font-bold">
          <Database className="w-3.5 h-3.5" />
          {sourceLabel === 'sqlite' ? 'SQLite WAL + IndexedDB Mirror' : 'Offline Mode (IndexedDB)'}
        </span>
        <input
          type="text"
          className="om-select flex-1 min-w-[160px]"
          placeholder={t('Cari nama file / langkah...', 'Search file name / step...')}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && load(search)}
        />
        <button onClick={() => load(search)} className="px-3 py-2 rounded-xl border border-[var(--border)] font-semibold">{t('Cari', 'Search')}</button>
        <a href="/api/history/export?fmt=csv" className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1 font-semibold">
          <Download className="w-3.5 h-3.5" /> CSV
        </a>
        <a href="/api/history/export?fmt=json" className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1 font-semibold">
          <Download className="w-3.5 h-3.5" /> Backup JSON
        </a>
        <label className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1 font-semibold cursor-pointer">
          <Upload className="w-3.5 h-3.5" /> Import
          <input type="file" accept="application/json" className="hidden" onChange={(e) => handleImport(e.target.files?.[0] || null)} />
        </label>
        {selected.length > 0 && (
          <button onClick={() => handleDelete(selected)} className="px-3 py-2 rounded-xl bg-rose-600 text-white font-bold flex items-center gap-1">
            <Trash2 className="w-3.5 h-3.5" /> {t('Hapus', 'Delete')} ({selected.length})
          </button>
        )}
      </div>

      <div className="om-card overflow-hidden">
        {items.length === 0 ? (
          <div className="p-10 text-center text-xs opacity-65">{t('Belum ada riwayat proses. Mulai olah gambar di tab Studio!', 'No processing history yet. Start editing in Studio!')}</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-[var(--surface)] border-b border-[var(--border)] text-left opacity-70">
                <tr>
                  <th className="p-3 w-8"></th>
                  <th className="p-3">Before / After</th>
                  <th className="p-3">{t('File & Langkah', 'File & Steps')}</th>
                  <th className="p-3">QA</th>
                  <th className="p-3">{t('Ukuran', 'Size')}</th>
                  <th className="p-3">Status</th>
                  <th className="p-3 text-right">{t('Aksi', 'Actions')}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((r) => {
                  const id = r.id || r.run_id || ''
                  const isSel = selected.includes(id)
                  const dt = r.created_at ? new Date(r.created_at * 1000).toLocaleString('id-ID') : '-'
                  return (
                    <tr key={id} className="border-b border-[var(--border)] last:border-0 hover:bg-[var(--surface)]">
                      <td className="p-3">
                        <input
                          type="checkbox"
                          className="om-checkbox"
                          checked={isSel}
                          onChange={() => setSelected((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))}
                        />
                      </td>
                      <td className="p-3">
                        <div className="flex items-center gap-1.5">
                          <img src={r.thumb_before} alt="before" className="w-10 h-10 rounded-lg object-cover border border-[var(--border)]" />
                          <img src={r.thumb_after} alt="after" className="w-10 h-10 rounded-lg object-cover checker-bg border border-[var(--border)]" />
                        </div>
                      </td>
                      <td className="p-3">
                        <div className="font-bold">{r.input_name}</div>
                        <div className="text-[11px] opacity-60">{dt} • {r.duration_ms} ms</div>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {(r.steps_applied || []).slice(0, 5).map((s, i) => (
                            <span key={i} className="px-1.5 py-0.5 rounded bg-[var(--accent-soft)] om-accent-text text-[10px] font-mono">{s}</span>
                          ))}
                        </div>
                      </td>
                      <td className="p-3 font-mono font-bold om-accent-text">{r.qa_score ?? r.qa?.score ?? 0}</td>
                      <td className="p-3 font-mono opacity-75">{formatBytes(r.size_before)} → {formatBytes(r.size_after)}</td>
                      <td className="p-3">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          r.file_status === 'deleted' ? 'bg-rose-500/15 text-rose-500' : r.file_status === 'trashed' ? 'bg-amber-500/15 text-amber-500' : 'bg-[var(--accent-soft)] om-accent-text'
                        }`}>
                          {r.file_status || 'available'}
                        </span>
                      </td>
                      <td className="p-3">
                        <div className="flex justify-end gap-1.5">
                          <button
                            onClick={() => onReloadRecipe(r.recipe, r.input_rel_path)}
                            className="px-2 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)]"
                            title="Ulangi Recipe ini"
                          >
                            <RotateCcw className="w-3.5 h-3.5" />
                          </button>
                          {r.outputs?.[0] && r.file_status !== 'deleted' && (
                            <a href={api.rawUrl('output', r.outputs[0].rel_path, true)} className="px-2 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)]" title="Download">
                              <Download className="w-3.5 h-3.5" />
                            </a>
                          )}
                          <button onClick={() => handleDelete([id])} className="px-2 py-1 rounded-lg border border-rose-500/30 text-rose-500 hover:bg-rose-500/10" title="Hapus History">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
