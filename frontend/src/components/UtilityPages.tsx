import React, { useEffect, useState } from 'react'
import {
  Activity,
  Bookmark,
  Check,
  Copy,
  Cpu,
  Download,
  Loader2,
  Play,
  ShieldAlert,
  Terminal,
  Trash2,
} from 'lucide-react'
import { api } from '../api'
import { clearAllIndexedDB } from '../db'
import { formatBytes, type FileEntry, type Recipe } from '../types'

/* ============ BATCH & GANG-SHEET PAGE ============ */
export const BatchPage: React.FC<{
  lang: 'id' | 'en'
  recipe: Recipe
  notify: (msg: string, type?: 'ok' | 'err') => void
  onRefreshStats: () => void
}> = ({ lang, recipe, notify, onRefreshStats }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [files, setFiles] = useState<FileEntry[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [gangSheet, setGangSheet] = useState(false)
  const [paper, setPaper] = useState('A3')
  const [layoutTpl, setLayoutTpl] = useState('ktp_a4')
  const [busy, setBusy] = useState(false)
  const [summary, setSummary] = useState<any>(null)

  const runLayout = async () => {
    if (!selected.length) {
      notify(t('Pilih minimal 1 gambar dulu.', 'Select at least 1 image first.'), 'err')
      return
    }
    try {
      setBusy(true)
      const out = await api.multipageLayout(selected, layoutTpl, recipe.finishing.dpi || 300, recipe.pre_fix.doc_scan, recipe.pre_fix.doc_preset)
      setSummary({ processed: out.count, layout_outputs: out.outputs })
      onRefreshStats()
      notify(t(`Layout ${layoutTpl} selesai dibuat!`, `Layout ${layoutTpl} created!`))
    } catch (e: any) {
      notify(e.message, 'err')
    } finally {
      setBusy(false)
    }
  }

  const load = async () => {
    const res = await api.listFiles('input', '_umum')
    setFiles(res.items.filter((i) => !i.is_dir))
  }

  useEffect(() => {
    load()
  }, [])

  const runBatch = async () => {
    if (!selected.length) {
      notify(t('Pilih minimal 1 gambar di antrean.', 'Select at least 1 image in queue.'), 'err')
      return
    }
    try {
      setBusy(true)
      const out = await api.batch(selected, recipe, gangSheet, paper)
      setSummary(out)
      onRefreshStats()
      notify(t(`Batch selesai: ${out.processed} file diproses!`, `Batch complete: ${out.processed} file(s) processed!`))
    } catch (e: any) {
      notify(e.message, 'err')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="om-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-bold text-sm">{t('Batch Processing & Gang-Sheet Auto-Packer', 'Batch Processing & Gang-Sheet Auto-Packer')}</h2>
          <p className="text-xs opacity-70">{t('Olah banyak file sekaligus memakai kombinasi Dropdown + Checkbox Studio saat ini.', 'Process multiple files at once using your current Studio Dropdown + Checkbox recipe.')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <label className="flex items-center gap-2 px-3 py-2 rounded-xl border border-[var(--border)] cursor-pointer">
            <input type="checkbox" className="om-checkbox" checked={gangSheet} onChange={(e) => setGangSheet(e.target.checked)} />
            <span>{t('Susun Gang-Sheet', 'Pack Gang-Sheet')}</span>
          </label>
          <select className="om-select" value={paper} onChange={(e) => setPaper(e.target.value)} disabled={!gangSheet}>
            <option value="A4">{t('A4 Cetak', 'A4 Print')}</option>
            <option value="A3">{t('A3 Cetak', 'A3 Print')}</option>
            <option value="DTF">DTF Roll (58×100)</option>
          </select>
          <button onClick={runBatch} disabled={busy || !selected.length} className="om-btn-primary px-4 py-2 rounded-xl flex items-center gap-1.5">
            {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
            {t('Jalankan Batch', 'Run Batch')} ({selected.length})
          </button>
          <select className="om-select" value={layoutTpl} onChange={(e) => setLayoutTpl(e.target.value)}>
            <option value="ktp_a4">{t('Tata KTP (A4)', 'ID Card Layout (A4)')}</option>
            <option value="pas_foto_3x4_4r">{t('Pas Foto 3×4 (4R)', 'ID Photo 3×4 (4R)')}</option>
            <option value="pas_foto_4x6_4r">{t('Pas Foto 4×6 (4R)', 'ID Photo 4×6 (4R)')}</option>
            <option value="grid_4">{t('Grid 4 (A4)', '4-Grid (A4)')}</option>
            <option value="grid_6">{t('Grid 6 (A4)', '6-Grid (A4)')}</option>
            <option value="multipage_pdf">{t('Gabung Multi-Page PDF', 'Merge Multi-Page PDF')}</option>
          </select>
          <button onClick={runLayout} disabled={busy || !selected.length} className="px-3.5 py-2 rounded-xl border border-[var(--accent)] om-accent-text font-bold">
            {t('Susun Halaman', 'Build Sheet')}
          </button>
        </div>
      </div>

      <div className="om-card p-4">
        <div className="flex items-center justify-between mb-3 text-xs">
          <span className="font-bold">{t('Daftar File di workspace/input/_umum', 'Files in workspace/input/_umum')}</span>
          <button onClick={() => setSelected(selected.length === files.length ? [] : files.map((f) => f.rel_path))} className="om-accent-text font-bold">
            {selected.length === files.length && files.length > 0 ? t('Batal Pilih Semua', 'Clear All') : t('Pilih Semua', 'Select All')}
          </button>
        </div>
        {files.length === 0 ? (
          <div className="text-xs opacity-65 py-6 text-center">{t('Belum ada file di input/_umum. Upload lewat Studio atau File Manager.', 'No files in input/_umum yet. Upload from Studio or File Manager.')}</div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2.5">
            {files.map((f) => {
              const sel = selected.includes(f.rel_path)
              return (
                <button
                  key={f.rel_path}
                  onClick={() => setSelected((p) => (sel ? p.filter((x) => x !== f.rel_path) : [...p, f.rel_path]))}
                  className={`p-2 rounded-xl border text-left transition ${sel ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border)]'}`}
                >
                  <img src={api.rawUrl('input', f.rel_path)} alt={f.name} className="h-20 w-full object-contain checker-bg rounded-lg mb-1.5" />
                  <div className="text-[11px] font-semibold truncate">{f.name}</div>
                  <div className="text-[10px] opacity-60 font-mono">{formatBytes(f.size_bytes)}</div>
                </button>
              )
            })}
          </div>
        )}
      </div>

      {summary && (
        <div className="om-card p-4 space-y-2 text-xs">
          <div className="font-bold om-accent-text">✓ {t(`Berhasil memproses ${summary.processed} gambar!`, `Successfully processed ${summary.processed} image(s)!`)}</div>
          {summary.gang_sheet?.outputs?.map((o: any) => (
            <a key={o.rel_path} href={api.rawUrl('output', o.rel_path, true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 mr-2 rounded-lg border border-[var(--accent)] om-accent-text font-mono">
              <Download className="w-3.5 h-3.5" /> Gang-Sheet {o.format.toUpperCase()} ({formatBytes(o.size_bytes)})
            </a>
          ))}
          {summary.layout_outputs?.map((o: any) => (
            <a key={o.rel_path} href={api.rawUrl('output', o.rel_path, true)} className="inline-flex items-center gap-1.5 px-3 py-1.5 mr-2 rounded-lg border border-[var(--accent)] om-accent-text font-mono">
              <Download className="w-3.5 h-3.5" /> Layout {o.format.toUpperCase()} ({formatBytes(o.size_bytes)})
            </a>
          ))}
        </div>
      )}
    </div>
  )
}

/* ============ PRESETS PAGE ============ */
export const PresetsPage: React.FC<{
  lang: 'id' | 'en'
  onUsePreset: (partial: Partial<Recipe>) => void
  notify: (msg: string, type?: 'ok' | 'err') => void
}> = ({ lang, onUsePreset, notify }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [items, setItems] = useState<any[]>([])

  const load = async () => {
    const res = await api.presets()
    setItems(res.items)
  }

  useEffect(() => {
    load()
  }, [])

  const remove = async (id: string) => {
    await api.deletePreset(id)
    notify(t('Preset dihapus.', 'Preset deleted.'))
    load()
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {items.map((p) => (
        <div key={p.id} className="om-card p-4 flex flex-col justify-between gap-3">
          <div>
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-sm flex items-center gap-1.5">
                <Bookmark className="w-4 h-4 om-accent-text" /> {p.name}
              </span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[var(--surface)] border border-[var(--border)]">
                {p.is_builtin ? t('Bawaan', 'Built-in') : t('Kustom', 'Custom')}
              </span>
            </div>
            <p className="text-xs opacity-70 mt-1.5">{p.description || t('Preset Recipe tersimpan.', 'Saved recipe preset.')}</p>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => onUsePreset(p.recipe)} className="om-btn-primary flex-1 py-2 rounded-xl text-xs">
              {t('Pakai di Studio', 'Use in Studio')}
            </button>
            {!p.is_builtin && (
              <button onClick={() => remove(p.id)} className="p-2 rounded-xl border border-rose-500/30 text-rose-500 hover:bg-rose-500/10">
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}

/* ============ MODELS MANAGER PAGE ============ */
export const ModelsPage: React.FC<{
  lang: 'id' | 'en'
  notify: (msg: string, type?: 'ok' | 'err') => void
}> = ({ lang, notify }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [catalog, setCatalog] = useState<any[]>([])
  const [custom, setCustom] = useState<any[]>([])
  const [downloading, setDownloading] = useState<string | null>(null)

  const load = async () => {
    const res = await api.models()
    setCatalog(res.catalog)
    setCustom(res.custom)
  }

  useEffect(() => {
    load()
  }, [])

  const dl = async (id: string) => {
    try {
      setDownloading(id)
      await api.downloadModel(id)
      notify(t(`Model ${id} siap dipakai secara lokal!`, `Model ${id} is ready locally!`))
      load()
    } catch (e: any) {
      notify(e.message, 'err')
    } finally {
      setDownloading(null)
    }
  }

  const rm = async (id: string) => {
    await api.deleteModel(id)
    notify(t(`Model ${id} dihapus.`, `Model ${id} deleted.`))
    load()
  }

  return (
    <div className="space-y-4">
      <div className="om-card p-4 text-xs opacity-80">
        {t(
          'Semua model disimpan lokal di folder models/ (tidak dikirim ke Git). Anda juga bisa menaruh file .onnx sendiri di models/custom/.',
          'All models are stored locally inside models/ (excluded from Git). You can also drop custom .onnx models into models/custom/.'
        )}
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {catalog.map((m) => (
          <div key={m.id} className="om-card p-4 space-y-2.5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="font-bold text-sm">{m.name}</div>
                <div className="text-[11px] font-mono opacity-65">{m.size_mb} MB • Input {m.input_size}px</div>
              </div>
              <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${m.commercial_safe ? 'bg-[var(--accent-soft)] om-accent-text' : 'bg-amber-500/15 text-amber-500'}`}>
                {m.license}
              </span>
            </div>
            <p className="text-xs opacity-75">{m.description}</p>
            <div className="flex items-center gap-2 pt-1">
              {m.installed ? (
                <>
                  <span className="inline-flex items-center gap-1 text-xs font-bold om-accent-text">
                    <Check className="w-3.5 h-3.5" /> {t('Terpasang', 'Installed')} ({m.local_size_mb} MB)
                  </span>
                  <button onClick={() => rm(m.id)} className="ml-auto px-3 py-1.5 rounded-lg border border-rose-500/30 text-rose-500 text-xs font-semibold">
                    {t('Hapus', 'Delete')}
                  </button>
                </>
              ) : (
                <button
                  onClick={() => dl(m.id)}
                  disabled={downloading !== null}
                  className="om-btn-primary px-4 py-2 rounded-xl text-xs flex items-center gap-1.5"
                >
                  {downloading === m.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
                  {downloading === m.id ? t('Mengunduh...', 'Downloading...') : t('Download Model', 'Download Model')}
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
      {custom.length > 0 && (
        <div className="om-card p-4 text-xs">
          <div className="font-bold mb-2">{t('Model Custom Drop-In (models/custom/)', 'Custom Drop-In Models (models/custom/)')}</div>
          {custom.map((c) => (
            <div key={c.id} className="font-mono py-1">{c.filename} ({c.size_mb} MB)</div>
          ))}
        </div>
      )}
    </div>
  )
}

/* ============ MCP & AI SETUP PAGE ============ */
export const McpPage: React.FC<{
  lang: 'id' | 'en'
  notify: (msg: string, type?: 'ok' | 'err') => void
}> = ({ lang, notify }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const mcpJson = JSON.stringify(
    {
      mcpServers: {
        onlymage: {
          command: 'uvx',
          args: ['onlymage-mcp'],
        },
      },
    },
    null,
    2
  )
  const [projectRoot, setProjectRoot] = useState<string>('')
  useEffect(() => {
    api.doctor().then((d: any) => {
      if (d?.project_root) setProjectRoot(String(d.project_root))
    }).catch(() => {})
  }, [])
  const isWin = projectRoot.includes('\\')
  const pyExe = projectRoot
    ? isWin
      ? `${projectRoot}\\.venv\\Scripts\\python.exe`
      : `${projectRoot}/.venv/bin/python`
    : '<PATH_KE_ONLYMAGE>/.venv/Scripts/python.exe'
  const backendCwd = projectRoot
    ? isWin
      ? `${projectRoot}\\backend`
      : `${projectRoot}/backend`
    : '<PATH_KE_ONLYMAGE>/backend'
  const localJson = JSON.stringify(
    {
      mcpServers: {
        onlymage: {
          command: pyExe,
          args: ['-m', 'app.mcp_server'],
          cwd: backendCwd,
        },
      },
    },
    null,
    2
  )
  const aiPrompt =
    lang === 'id'
      ? `Tolong baca file AI_INSTALL.md di project OnlyMage ini, cek OS & GPU komputer saya, install semua penunjang dari requirements.txt secara otomatis, daftarkan server MCP OnlyMage ke client AI saya, dan jalankan test doctor.`
      : `Please read AI_INSTALL.md in this OnlyMage project, detect my OS & GPU, automatically install all dependencies from requirements.txt, register the OnlyMage MCP server in my AI client, and run the doctor self-test.`

  const copy = (text: string, label: string) => {
    navigator.clipboard.writeText(text)
    notify(t(`${label} disalin ke Clipboard!`, `${label} copied to clipboard!`))
  }

  return (
    <div className="space-y-4 max-w-4xl">
      <div className="om-card p-5 space-y-2">
        <h2 className="font-bold text-base flex items-center gap-2">
          <Terminal className="w-5 h-5 om-accent-text" /> {t('Sambungkan OnlyMage ke AI (MCP Server)', 'Connect OnlyMage to AI (MCP Server)')}
        </h2>
        <p className="text-xs opacity-75">
          {t(
            'Tanpa API key di dalam aplikasi! Saat MCP OnlyMage dipasang ke Antigravity, Claude Desktop, Claude Code, atau Cursor, AI Anda langsung dapat memanggil seluruh engine lokal OnlyMage.',
            'No API key needed inside the app! Once OnlyMage MCP is connected to Antigravity, Claude Desktop, Claude Code, or Cursor, your AI can run every local OnlyMage engine directly.'
          )}
        </p>
      </div>

      <div className="om-card p-4 space-y-2">
        <div className="flex items-center justify-between">
          <div className="font-bold text-xs">{t('1. Copy Prompt Instalasi Otomatis untuk AI Anda', '1. Copy Auto-Install Prompt for Your AI')}</div>
          <button onClick={() => copy(aiPrompt, t('Prompt AI', 'AI Prompt'))} className="px-3 py-1 rounded-lg border border-[var(--accent)] om-accent-text text-xs font-bold flex items-center gap-1">
            <Copy className="w-3 h-3" /> {t('Salin Prompt', 'Copy Prompt')}
          </button>
        </div>
        <pre className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs whitespace-pre-wrap font-mono">{aiPrompt}</pre>
      </div>

      <div className="om-card p-4 space-y-2">
        <div className="flex items-center justify-between">
          <div className="font-bold text-xs">{t('2. Config MCP Lokal (Langsung Pakai di PC Ini)', '2. Local MCP Config (Ready on This PC)')}</div>
          <button onClick={() => copy(localJson, t('Config MCP Lokal', 'Local MCP Config'))} className="px-3 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] text-xs font-semibold flex items-center gap-1">
            <Copy className="w-3 h-3" /> Copy
          </button>
        </div>
        <pre className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs overflow-x-auto font-mono">{localJson}</pre>
      </div>

      <div className="om-card p-4 space-y-2">
        <div className="flex items-center justify-between">
          <div className="font-bold text-xs">{t('3. Config MCP via `uvx` (Setelah Publish PyPI / GitHub)', '3. MCP Config via `uvx` (After PyPI / GitHub Publish)')}</div>
          <button onClick={() => copy(mcpJson, t('Config uvx', 'uvx Config'))} className="px-3 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] text-xs font-semibold flex items-center gap-1">
            <Copy className="w-3 h-3" /> Copy
          </button>
        </div>
        <pre className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs overflow-x-auto font-mono">{mcpJson}</pre>
      </div>
    </div>
  )
}

/* ============ DOCTOR & PRIVACY PAGE ============ */
export const DoctorPage: React.FC<{
  lang: 'id' | 'en'
  notify: (msg: string, type?: 'ok' | 'err') => void
  onRefreshStats: () => void
}> = ({ lang, notify, onRefreshStats }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [info, setInfo] = useState<any>(null)
  const [autoState, setAutoState] = useState<{
    enabled: boolean
    supported: boolean
    mechanism: string
    open_browser_on_startup: boolean
  } | null>(null)
  const [autoBusy, setAutoBusy] = useState(false)
  const [unloadBusy, setUnloadBusy] = useState(false)

  useEffect(() => {
    api.doctor().then((d: any) => {
      setInfo(d)
      if (d?.autostart) setAutoState(d.autostart)
    }).catch(() => {})
  }, [])

  const toggleAutostart = async (nextEnabled: boolean, openBrowser = true) => {
    try {
      setAutoBusy(true)
      const res = await api.setAutostart(nextEnabled, openBrowser, 8000)
      setAutoState(res)
      notify(
        res.enabled
          ? t('Auto-startup diaktifkan! OnlyMage siap otomatis saat Windows login (mode idle hemat RAM).', 'Auto-startup enabled! OnlyMage starts automatically on login (low-RAM idle).')
          : t('Auto-startup dinonaktifkan.', 'Auto-startup disabled.')
      )
    } catch (e: any) {
      notify(e.message || 'Gagal mengatur auto-startup', 'err')
    } finally {
      setAutoBusy(false)
    }
  }

  const handleUnloadModels = async () => {
    try {
      setUnloadBusy(true)
      await api.unloadModels()
      notify(t('RAM model & worker idle berhasil dikosongkan!', 'Model RAM & idle workers cleared!'))
    } catch (e: any) {
      notify(e.message || 'Gagal mengosongkan RAM', 'err')
    } finally {
      setUnloadBusy(false)
    }
  }

  const panicClean = async () => {
    if (!window.confirm(t('Bersihkan SEMUA cache temp, isi Trash, seluruh History SQLite, DAN IndexedDB browser?', 'Wipe ALL temp cache, Trash items, SQLite history, AND browser IndexedDB?'))) return
    await api.panicClean()
    await clearAllIndexedDB()
    onRefreshStats()
    notify(t('Panic Clean selesai — semua cache, trash & history dibersihkan.', 'Panic Clean finished — all temp cache, trash & history cleared.'))
  }

  return (
    <div className="space-y-4 max-w-4xl">
      <div className="om-card p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-bold text-base flex items-center gap-2">
            <Activity className="w-5 h-5 om-accent-text" /> {t('OnlyMage Doctor (Diagnostik Sistem)', 'OnlyMage Doctor (System Diagnostics)')}
          </h2>
          <button
            onClick={handleUnloadModels}
            disabled={unloadBusy}
            className="px-3 py-1.5 rounded-xl border border-[var(--accent)] om-accent-text text-xs font-bold hover:bg-[var(--accent-soft)] disabled:opacity-50"
          >
            {unloadBusy ? t('Membersihkan...', 'Freeing...') : t('Kosongkan RAM Model', 'Free Model RAM')}
          </button>
        </div>
        {!info ? (
          <div className="text-xs opacity-65">{t('Memeriksa hardware & library...', 'Checking hardware & libraries...')}</div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
              <div className="font-bold flex items-center gap-1.5 mb-1"><Cpu className="w-3.5 h-3.5 om-accent-text" /> Hardware</div>
              <div>OS: <b>{info.os}</b> ({info.arch})</div>
              <div>Python: <b>{info.python}</b> • CPU: <b>{info.cpu_count} cores</b></div>
              <div>RAM: <b>{info.ram_total_gb ?? '?'} GB</b> ({t('tersedia', 'free')}: <b>{info.ram_available_gb ?? '?'} GB</b>)</div>
              <div>{t('Profil Otomatis', 'Auto Profile')}: <b className="om-accent-text">{info.profile?.tier ?? 'Balanced'}</b> (cap <b>{info.ram_budget_mb ?? '?'} MB</b>/worker)</div>
              <div>{t('Batas Aman', 'Safe Caps')}: <b>{info.safe_onnx_threads ?? '?'} threads</b> • <b>{info.safe_max_side ?? '?'} px</b></div>
              <div>GPU: <b>{info.gpu?.available ? `${info.gpu.name} (${info.gpu.memory})` : 'CPU Mode'}</b></div>
              <div>{t('Provider ONNX', 'ONNX Provider')}: <b className="om-accent-text">{info.recommended_provider}</b></div>
              <div>{t('Disk Kosong', 'Free Disk')}: <b>{info.disk_free_gb} GB</b></div>
            </div>
            <div className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
              <div className="font-bold mb-1">{t('Ollama AI Lokal & Binaries', 'Local Ollama AI & Binaries')}</div>
              <div>Ollama: <b>{info.ollama?.available ? `${t('Aktif', 'Active')} (${info.ollama.models?.length || 0} models)` : t('Opsional (tidak aktif)', 'Optional (inactive)')}</b></div>
              <div>Real-ESRGAN Vulkan: <b>{info.binaries?.realesrgan_vulkan ? t('Terpasang ✓', 'Installed ✓') : 'Fallback Lanczos'}</b></div>
              <div>Potrace: <b>{info.binaries?.potrace ? t('Terpasang ✓', 'Installed ✓') : 'Fallback OpenCV'}</b></div>
              <div>Web UI (<code>frontend/dist</code>): <b>{info.frontend_built ? t('Siap ✓', 'Ready ✓') : t('Belum dibangun', 'Not built')}</b></div>
              <div>{t('Model AI Terpasang', 'Installed AI Models')}: <b>{info.installed_models?.length || 0}</b></div>
              {(!info.installed_models || info.installed_models.length === 0) && (
                <div className="mt-1.5 p-2 rounded-lg bg-amber-500/15 text-amber-600 dark:text-amber-300 font-semibold">
                  {t(
                    'Belum ada model AI ONNX! Buka tab "Model & Tools" lalu download IS-Net atau U²-Netp agar hapus background bersih total.',
                    'No ONNX AI model installed yet! Open "Models & Tools" and download IS-Net or U²-Netp for clean cutouts.'
                  )}
                </div>
              )}
            </div>
            <div className="sm:col-span-2 p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
              <div className="font-bold mb-2">{t('Library Inti', 'Core Libraries')}</div>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(info.libraries || {}).map(([k, ok]) => (
                  <span key={k} className={`px-2 py-0.5 rounded-full font-mono text-[10px] font-bold ${ok ? 'bg-[var(--accent-soft)] om-accent-text' : 'bg-rose-500/15 text-rose-500'}`}>
                    {k}: {ok ? '✓' : '×'}
                  </span>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Auto-Startup Card */}
      <div className="om-card p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-bold text-sm">
              {t('Auto-Startup (Otomatis Saat PC Login)', 'Auto-Startup (Run Automatically on Login)')}
            </div>
            <p className="text-xs opacity-70 mt-0.5">
              {t(
                'Jalankan server OnlyMage secara diam-diam (tanpa jendela CMD hitam, prioritas rendah anti-hang) saat komputer menyala. Tidak perlu hak Administrator.',
                'Start OnlyMage silently in the background (no black CMD window, low CPU priority) when you log in. No Administrator rights required.'
              )}
            </p>
          </div>
          {autoState && (
            <span className={`text-[11px] font-mono font-bold px-2.5 py-1 rounded-full ${autoState.enabled ? 'bg-[var(--accent-soft)] om-accent-text border border-[var(--accent)]' : 'bg-[var(--surface)] border border-[var(--border)] opacity-75'}`}>
              {autoState.enabled ? t('AKTIF', 'ON') : t('NONAKTIF', 'OFF')}
            </span>
          )}
        </div>
        {autoState && (
          <div className="flex flex-wrap items-center gap-3 text-xs pt-1">
            <label className="flex items-center gap-2 px-3 py-2 rounded-xl border border-[var(--border)] cursor-pointer">
              <input
                type="checkbox"
                className="om-checkbox"
                checked={autoState.enabled}
                disabled={autoBusy || !autoState.supported}
                onChange={(e) => toggleAutostart(e.target.checked, autoState.open_browser_on_startup)}
              />
              <span className="font-semibold">{t('Aktifkan Auto-Startup', 'Enable Auto-Startup')}</span>
            </label>
            <label className="flex items-center gap-2 px-3 py-2 rounded-xl border border-[var(--border)] cursor-pointer">
              <input
                type="checkbox"
                className="om-checkbox"
                checked={autoState.open_browser_on_startup}
                disabled={autoBusy || !autoState.enabled}
                onChange={(e) => toggleAutostart(true, e.target.checked)}
              />
              <span>{t('Buka browser otomatis saat login', 'Auto-open browser on login')}</span>
            </label>
            <span className="text-[11px] opacity-60 font-mono">{autoState.mechanism}</span>
          </div>
        )}
      </div>

      <div className="om-card p-5 border-rose-500/30 space-y-3">
        <div className="font-bold text-sm flex items-center gap-2 text-rose-500">
          <ShieldAlert className="w-4 h-4" /> {t('Panic Clean (Privasi Dokumen Rahasia)', 'Panic Clean (Sensitive Document Privacy)')}
        </div>
        <p className="text-xs opacity-75">
          {t(
            'Gunakan tombol ini setelah selesai mengolah dokumen sensitif (KTP, tanda tangan, NDA klien). Membersihkan cache temp/, isi trash/, seluruh log SQLite, dan cache IndexedDB browser sekaligus (tidak menghapus input/, output/, atau history browser Anda).',
            'Use this after processing sensitive documents (ID cards, signatures, NDA files). Clears temp/ cache, trash/ items, SQLite history logs, and OnlyMage IndexedDB cache (does NOT touch input/, output/, or browser history).'
          )}
        </p>
        <button onClick={panicClean} className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold">
          {t('Jalankan Panic Clean Sekarang', 'Run Panic Clean Now')}
        </button>
      </div>
    </div>
  )
}
