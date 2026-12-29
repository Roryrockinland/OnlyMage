import React, { useEffect, useRef, useState } from 'react'
import {
  Archive,
  CheckSquare,
  Download,
  Folder,
  FolderOpen,
  FolderPlus,
  Grid,
  List,
  Play,
  RotateCcw,
  Trash2,
  Upload,
  Wand2,
} from 'lucide-react'
import { api } from '../api'
import { formatBytes, type FileEntry, type Recipe } from '../types'

interface Props {
  lang: 'id' | 'en'
  initialScope?: 'input' | 'output' | 'trash'
  recipe: Recipe
  onOpenInStudio: (scope: 'input' | 'output', rel_path: string, name: string) => void
  onRefreshStats: () => void
  notify: (msg: string, type?: 'ok' | 'err') => void
}

export const FileManagerPage: React.FC<Props> = ({
  lang,
  initialScope = 'input',
  recipe,
  onOpenInStudio,
  onRefreshStats,
  notify,
}) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [scope, setScope] = useState<'input' | 'output' | 'trash'>(initialScope)
  const [path, setPath] = useState('')
  const [items, setItems] = useState<FileEntry[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [view, setView] = useState<'list' | 'grid'>('list')
  const [search, setSearch] = useState('')
  const [newFolderName, setNewFolderName] = useState('')
  const [showFolderInput, setShowFolderInput] = useState(false)
  const [deleteModal, setDeleteModal] = useState<{ paths: string[] } | null>(null)
  const [loading, setLoading] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const load = async (s = scope, p = path) => {
    try {
      setLoading(true)
      const data = await api.listFiles(s, p)
      setItems(data.items)
      setSelected([])
    } catch (e: any) {
      notify(e.message, 'err')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setScope(initialScope)
    setPath('')
    load(initialScope, '')
  }, [initialScope])

  useEffect(() => {
    load(scope, path)
  }, [scope, path])

  const filtered = items.filter((i) => i.name.toLowerCase().includes(search.toLowerCase()))

  const toggleSelect = (rel: string) => {
    setSelected((prev) => (prev.includes(rel) ? prev.filter((x) => x !== rel) : [...prev, rel]))
  }

  const toggleAll = () => {
    if (selected.length === filtered.length) setSelected([])
    else setSelected(filtered.map((i) => i.rel_path))
  }

  const handleUpload = async (files: FileList | null) => {
    if (!files || !files.length) return
    try {
      const folder = scope === 'input' && path ? path : '_umum'
      await api.upload(Array.from(files), folder)
      notify(t(`${files.length} file berhasil di-upload ke input/${folder}`, `${files.length} file(s) uploaded to input/${folder}`))
      setScope('input')
      setPath(folder)
      load('input', folder)
      onRefreshStats()
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const handleCreateFolder = async () => {
    if (!newFolderName.trim()) return
    const target = path ? `${path}/${newFolderName.trim()}` : newFolderName.trim()
    try {
      await api.createFolder(scope === 'trash' ? 'input' : scope, target)
      setNewFolderName('')
      setShowFolderInput(false)
      load(scope, path)
      notify(t(`Folder ${newFolderName} dibuat.`, `Folder ${newFolderName} created.`))
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const confirmDelete = async (mode: 'trash' | 'permanent') => {
    if (!deleteModal) return
    try {
      const res = await api.deleteFiles(scope, deleteModal.paths, mode)
      notify(mode === 'trash' ? t(`${res.deleted} item dipindah ke Trash.`, `${res.deleted} item(s) moved to Trash.`) : t(`${res.deleted} item dihapus permanen.`, `${res.deleted} item(s) permanently deleted.`))
      setDeleteModal(null)
      load(scope, path)
      onRefreshStats()
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const handleRestore = async (paths: string[]) => {
    try {
      const res = await api.restoreFiles(paths)
      notify(t(`${res.restored} item berhasil dikembalikan!`, `${res.restored} item(s) restored!`))
      load('trash', '')
      onRefreshStats()
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const handleReveal = async (rel: string) => {
    try {
      await api.revealFile(scope, rel)
      notify(t('Dibuka di File Explorer!', 'Opened in File Explorer!'))
    } catch (e: any) {
      notify(e.message || t('Gagal membuka folder', 'Failed to open folder'), 'err')
    }
  }

  const handleEmptyTrash = async () => {
    if (!window.confirm(t('Kosongkan semua isi Trash secara permanen?', 'Permanently empty all items in Trash?'))) return
    const res = await api.emptyTrash()
    notify(t(`${res.deleted} item di Trash dihapus permanen.`, `${res.deleted} Trash item(s) permanently deleted.`))
    load('trash', '')
    onRefreshStats()
  }

  const handleBatchProcess = async () => {
    const filePaths = selected.filter((rel) => {
      const item = items.find((i) => i.rel_path === rel)
      return item && !item.is_dir
    })
    if (!filePaths.length) {
      notify(t('Pilih file gambar dulu (bukan folder).', 'Select image files first (not folders).'), 'err')
      return
    }
    try {
      const res = await api.batch(filePaths, recipe)
      notify(t(`Batch selesai: ${res.processed} file diproses!`, `Batch done: ${res.processed} file(s) processed!`))
      setScope('output')
      setPath('_batch')
      onRefreshStats()
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const handleZipDownload = async () => {
    if (!selected.length) return
    try {
      await api.downloadZip(scope === 'trash' ? 'output' : scope, selected, `onlymage_${scope}.zip`)
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  return (
    <div className="space-y-4">
      {/* Scope Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {[
            { id: 'input', label: t('Sebelum Edit (input/)', 'Before Edit (input/)') },
            { id: 'output', label: t('Sesudah Edit (output/)', 'After Edit (output/)') },
            { id: 'trash', label: t('Trash Sementara', 'Temp Trash') },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => {
                setScope(tab.id as any)
                setPath('')
              }}
              className={`px-4 py-2 rounded-xl text-xs font-bold border transition ${
                scope === tab.id ? 'border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text' : 'border-[var(--border)] bg-[var(--surface-elevated)] hover:border-[var(--accent)]/60'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          <button onClick={() => setView('list')} className={`p-2 rounded-lg border ${view === 'list' ? 'border-[var(--accent)] om-accent-text' : 'border-[var(--border)]'}`} title="List View">
            <List className="w-4 h-4" />
          </button>
          <button onClick={() => setView('grid')} className={`p-2 rounded-lg border ${view === 'grid' ? 'border-[var(--accent)] om-accent-text' : 'border-[var(--border)]'}`} title="Grid View">
            <Grid className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Toolbar */}
      <div className="om-card p-3 flex flex-wrap items-center gap-2 text-xs">
        <input ref={fileRef} type="file" multiple accept="image/*" className="hidden" onChange={(e) => handleUpload(e.target.files)} />
        {scope === 'input' && (
          <button onClick={() => fileRef.current?.click()} className="om-btn-primary px-3.5 py-2 rounded-xl flex items-center gap-1.5">
            <Upload className="w-3.5 h-3.5" /> + Upload
          </button>
        )}
        {scope !== 'trash' && (
          <button onClick={() => setShowFolderInput((s) => !s)} className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1.5 font-semibold">
            <FolderPlus className="w-3.5 h-3.5" /> {t('Folder Baru', 'New Folder')}
          </button>
        )}
        <input
          type="text"
          placeholder={t('Cari nama file/folder...', 'Search file/folder name...')}
          className="om-select flex-1 min-w-[160px]"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <button onClick={toggleAll} className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1.5 font-semibold">
          <CheckSquare className="w-3.5 h-3.5" /> {selected.length === filtered.length && filtered.length > 0 ? t('Batal Pilih', 'Clear') : t('Pilih Semua', 'Select All')}
        </button>

        {selected.length > 0 && scope === 'input' && (
          <button onClick={handleBatchProcess} className="px-3 py-2 rounded-xl border border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text flex items-center gap-1.5 font-bold">
            <Play className="w-3.5 h-3.5" /> {t('Proses', 'Process')} ({selected.length})
          </button>
        )}
        {selected.length > 0 && scope !== 'trash' && (
          <button onClick={handleZipDownload} className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1.5 font-semibold">
            <Archive className="w-3.5 h-3.5" /> ZIP ({selected.length})
          </button>
        )}
        {selected.length > 0 && scope === 'trash' && (
          <button onClick={() => handleRestore(selected)} className="px-3 py-2 rounded-xl border border-[var(--accent)] om-accent-text flex items-center gap-1.5 font-bold">
            <RotateCcw className="w-3.5 h-3.5" /> Restore ({selected.length})
          </button>
        )}
        {selected.length > 0 && (
          <button onClick={() => setDeleteModal({ paths: selected })} className="px-3 py-2 rounded-xl border border-rose-500/40 text-rose-500 hover:bg-rose-500/10 flex items-center gap-1.5 font-bold">
            <Trash2 className="w-3.5 h-3.5" /> {t('Hapus', 'Delete')} ({selected.length})
          </button>
        )}
        {scope === 'trash' && items.length > 0 && (
          <button onClick={handleEmptyTrash} className="px-3 py-2 rounded-xl bg-rose-600 text-white font-bold flex items-center gap-1.5">
            <Trash2 className="w-3.5 h-3.5" /> {t('Kosongkan Trash', 'Empty Trash')}
          </button>
        )}
      </div>

      {showFolderInput && (
        <div className="om-card p-3 flex items-center gap-2 text-xs">
          <input
            type="text"
            className="om-select flex-1"
            placeholder={t('Nama folder baru (contoh: klien-a)', 'New folder name (e.g. client-a)')}
            value={newFolderName}
            onChange={(e) => setNewFolderName(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleCreateFolder()}
          />
          <button onClick={handleCreateFolder} className="om-btn-primary px-4 py-2 rounded-xl">{t('Buat', 'Create')}</button>
        </div>
      )}

      {/* Breadcrumb */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
        <div className="flex items-center gap-1.5 opacity-75">
          <button className="hover:underline" onClick={() => setPath('')}>workspace/{scope}</button>
          {path
            .split('/')
            .filter(Boolean)
            .map((seg, i, arr) => (
              <React.Fragment key={i}>
                <span>/</span>
                <button className="hover:underline" onClick={() => setPath(arr.slice(0, i + 1).join('/'))}>{seg}</button>
              </React.Fragment>
            ))}
        </div>
        <button
          onClick={() => handleReveal(path)}
          className="px-2.5 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] hover:om-accent-text flex items-center gap-1.5 font-sans font-semibold text-[11px]"
          title={t('Buka folder ini di File Explorer', 'Open this folder in File Explorer')}
        >
          <FolderOpen className="w-3.5 h-3.5" /> {t('Buka di Explorer', 'Reveal in Explorer')}
        </button>
      </div>

      {/* Directory Listing */}
      <div className="om-card overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs opacity-60">{t('Memuat direktori...', 'Loading directory...')}</div>
        ) : filtered.length === 0 ? (
          <div className="p-10 text-center text-xs opacity-65">
            {t('Direktori kosong.', 'Directory is empty.')} {scope === 'input' && t('Klik "+ Upload" untuk menambah gambar.', 'Click "+ Upload" to add images.')}
          </div>
        ) : view === 'list' ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-[var(--surface)] border-b border-[var(--border)] text-left opacity-70">
                <tr>
                  <th className="p-3 w-8"></th>
                  <th className="p-3">{t('Nama File / Folder', 'File / Folder Name')}</th>
                  <th className="p-3">{t('Ukuran / Isi', 'Size / Items')}</th>
                  <th className="p-3">{t('Tipe', 'Type')}</th>
                  <th className="p-3 text-right">{t('Aksi', 'Actions')}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((item) => {
                  const isSel = selected.includes(item.rel_path)
                  const isImg = ['png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp'].includes(item.ext)
                  return (
                    <tr key={item.rel_path} className={`border-b border-[var(--border)] last:border-0 hover:bg-[var(--surface)] ${isSel ? 'bg-[var(--accent-soft)]' : ''}`}>
                      <td className="p-3">
                        <input type="checkbox" className="om-checkbox" checked={isSel} onChange={() => toggleSelect(item.rel_path)} />
                      </td>
                      <td className="p-3">
                        <div className="flex items-center gap-3">
                          {item.is_dir ? (
                            <Folder className="w-5 h-5 om-accent-text" />
                          ) : isImg && scope !== 'trash' ? (
                            <img src={api.rawUrl(scope, item.rel_path)} alt={item.name} className="w-9 h-9 rounded-lg object-cover checker-bg border border-[var(--border)]" />
                          ) : (
                            <div className="w-9 h-9 rounded-lg border border-[var(--border)] flex items-center justify-center font-mono text-[10px] uppercase">{item.ext || 'file'}</div>
                          )}
                          <button
                            onClick={() => {
                              if (item.is_dir && scope !== 'trash') setPath(item.rel_path)
                              else if (isImg && scope !== 'trash') onOpenInStudio(scope, item.rel_path, item.name)
                            }}
                            className="font-semibold hover:om-accent-text text-left"
                          >
                            {item.name}
                          </button>
                        </div>
                      </td>
                      <td className="p-3 font-mono opacity-75">{item.is_dir ? `${item.file_count ?? 0} file` : formatBytes(item.size_bytes)}</td>
                      <td className="p-3 uppercase font-mono opacity-65">{item.is_dir ? 'folder' : item.ext || '—'}</td>
                      <td className="p-3">
                        <div className="flex items-center justify-end gap-1.5">
                          {!item.is_dir && scope !== 'trash' && isImg && (
                            <button onClick={() => onOpenInStudio(scope, item.rel_path, item.name)} className="px-2 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)]" title="Buka di Studio">
                              <Wand2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                          {!item.is_dir && scope !== 'trash' && (
                            <a href={api.rawUrl(scope, item.rel_path, true)} className="px-2 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)]" title="Download">
                              <Download className="w-3.5 h-3.5" />
                            </a>
                          )}
                          {scope === 'trash' && (
                            <button onClick={() => handleRestore([item.rel_path])} className="px-2 py-1 rounded-lg border border-[var(--accent)] om-accent-text" title="Restore">
                              <RotateCcw className="w-3.5 h-3.5" />
                            </button>
                          )}
                          <button
                            onClick={() => handleReveal(item.rel_path)}
                            className="px-2 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] hover:om-accent-text"
                            title={item.is_dir ? 'Buka Folder di Explorer' : 'Reveal in Explorer'}
                          >
                            <FolderOpen className="w-3.5 h-3.5" />
                          </button>
                          <button onClick={() => setDeleteModal({ paths: [item.rel_path] })} className="px-2 py-1 rounded-lg border border-rose-500/30 text-rose-500 hover:bg-rose-500/10" title="Hapus">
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
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3 p-4">
            {filtered.map((item) => {
              const isSel = selected.includes(item.rel_path)
              const isImg = ['png', 'jpg', 'jpeg', 'webp', 'gif'].includes(item.ext)
              return (
                <div key={item.rel_path} className={`om-card p-2.5 space-y-2 ${isSel ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : ''}`}>
                  <div className="flex items-center justify-between">
                    <input type="checkbox" className="om-checkbox" checked={isSel} onChange={() => toggleSelect(item.rel_path)} />
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleReveal(item.rel_path)}
                        className="opacity-70 hover:opacity-100 hover:om-accent-text"
                        title={item.is_dir ? 'Buka Folder di Explorer' : 'Reveal in Explorer'}
                      >
                        <FolderOpen className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => setDeleteModal({ paths: [item.rel_path] })} className="text-rose-500 hover:opacity-80" title="Hapus">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <div
                    onClick={() => {
                      if (item.is_dir && scope !== 'trash') setPath(item.rel_path)
                      else if (isImg && scope !== 'trash') onOpenInStudio(scope, item.rel_path, item.name)
                    }}
                    className="h-28 rounded-lg checker-bg flex items-center justify-center overflow-hidden cursor-pointer border border-[var(--border)]"
                  >
                    {item.is_dir ? (
                      <Folder className="w-10 h-10 om-accent-text" />
                    ) : isImg && scope !== 'trash' ? (
                      <img src={api.rawUrl(scope, item.rel_path)} alt={item.name} className="max-h-full max-w-full object-contain" />
                    ) : (
                      <span className="font-mono text-xs uppercase font-bold opacity-60">{item.ext || 'FILE'}</span>
                    )}
                  </div>
                  <div className="text-xs font-semibold truncate">{item.name}</div>
                  <div className="text-[10px] font-mono opacity-65">{item.is_dir ? `${item.file_count} file` : formatBytes(item.size_bytes)}</div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Safe Delete Confirmation Modal */}
      {deleteModal && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="om-card p-5 max-w-md w-full space-y-4 shadow-2xl">
            <h3 className="font-extrabold text-base flex items-center gap-2 text-rose-500">
              <Trash2 className="w-5 h-5" /> {t('Konfirmasi Hapus', 'Confirm Delete')} ({deleteModal.paths.length} item)
            </h3>
            <p className="text-xs opacity-80">
              {t('Pilih tindakan penghapusan untuk file di folder', 'Choose delete action for files in')} <b>{scope}/</b>.{' '}
              {t('Default paling aman adalah', 'Safest default is')} <b>{t('Pindah ke Trash', 'Move to Trash')}</b> {t('agar masih bisa di-Restore.', 'so you can restore them later.')}
            </p>
            <div className="flex flex-wrap gap-2 justify-end">
              <button onClick={() => setDeleteModal(null)} className="px-4 py-2 rounded-xl border border-[var(--border)] text-xs font-semibold">
                {t('Batal', 'Cancel')}
              </button>
              {scope !== 'trash' && (
                <button onClick={() => confirmDelete('trash')} className="om-btn-primary px-4 py-2 rounded-xl text-xs">
                  {t('Pindah ke Trash (Aman)', 'Move to Trash (Safe)')}
                </button>
              )}
              <button onClick={() => confirmDelete('permanent')} className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold">
                {t('Hapus Permanen', 'Delete Permanently')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
