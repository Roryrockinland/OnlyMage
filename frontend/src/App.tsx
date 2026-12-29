import React, { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Bookmark,
  BookOpen,
  Cpu,
  FolderOpen,
  History,
  Layers,
  Moon,
  Sun,
  Terminal,
  Trash2,
  Wand2,
} from 'lucide-react'
import { api } from './api'
import { clearDraftLocal, loadDraftLocal, requestPersistentStorage, saveDraftLocal } from './db'
import { FileManagerPage } from './components/FileManagerPage'
import { HelpPage } from './components/HelpPage'
import { HistoryPage } from './components/HistoryPage'
import { OnlyMageLogo } from './components/OnlyMageLogo'
import { StudioPage } from './components/StudioPage'
import { BatchPage, DoctorPage, McpPage, ModelsPage, PresetsPage } from './components/UtilityPages'
import { DEFAULT_RECIPE, formatBytes, type BrandingInfo, type Recipe, type RunResult } from './types'

type Page = 'studio' | 'files-in' | 'files-out' | 'batch' | 'history' | 'presets' | 'models' | 'mcp' | 'doctor' | 'help'

const DEFAULT_BRAND: BrandingInfo = {
  appName: 'OnlyMage',
  taglineId: 'Studio Lokal AI Remove Background, Anti-Checkerboard, Make HD & Vector SVG',
  taglineEn: 'Local-First AI Background Remover, Anti-Checkerboard, Make HD & Vector SVG Studio',
  version: '1.0.0',
  studio: 'RORYROCKINLAND',
  author: 'Rory Prayana',
  instagramHandle: '@roryrockinland',
  instagramUrl: 'https://instagram.com/roryrockinland',
  email: 'roryjnr181@gmail.com',
  license: 'MIT',
  repository: 'https://github.com/roryrockinland/OnlyMage',
}

export function App() {
  const [page, setPage] = useState<Page>('studio')
  const [dark, setDark] = useState<boolean>(() => localStorage.getItem('onlymage_theme') === 'dark')
  const [lang, setLang] = useState<'id' | 'en'>(() => (localStorage.getItem('onlymage_lang') as 'id' | 'en') || 'id')
  const [branding, setBranding] = useState<BrandingInfo>(DEFAULT_BRAND)
  const [recipe, setRecipe] = useState<Recipe>(DEFAULT_RECIPE)
  const [activeFile, setActiveFile] = useState<{ scope: 'input' | 'output'; rel_path: string; name: string } | null>(null)
  const [stats, setStats] = useState<{ storage: Record<string, number>; history_count: number; interrupted_jobs: unknown[] }>({
    storage: {},
    history_count: 0,
    interrupted_jobs: [],
  })
  const [draftBanner, setDraftBanner] = useState<{ selectedRelPath: string; selectedScope: 'input' | 'output'; recipe: Recipe } | null>(null)
  const [toast, setToast] = useState<{ msg: string; type: 'ok' | 'err' } | null>(null)

  const notify = useCallback((msg: string, type: 'ok' | 'err' = 'ok') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3600)
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('onlymage_theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    localStorage.setItem('onlymage_lang', lang)
  }, [lang])

  const refreshStats = useCallback(() => {
    api.stats().then(setStats).catch(() => {})
  }, [])

  useEffect(() => {
    requestPersistentStorage()
    api.branding().then(setBranding).catch(() => {})
    refreshStats()
    loadDraftLocal().then((draft) => {
      if (draft && draft.selectedRelPath) {
        setDraftBanner({
          selectedRelPath: draft.selectedRelPath,
          selectedScope: draft.selectedScope,
          recipe: draft.recipe,
        })
      }
    })
  }, [refreshStats])

  // Auto-save active draft to IndexedDB (crash & power-loss protection!)
  useEffect(() => {
    const id = setTimeout(() => {
      if (activeFile) {
        saveDraftLocal(activeFile.rel_path, activeFile.scope, recipe)
      }
    }, 550)
    return () => clearTimeout(id)
  }, [activeFile, recipe])

  const handleClearTemp = async () => {
    try {
      const res = await api.clearTemp()
      refreshStats()
      notify(lang === 'id' ? `Cache dibersihkan: ${formatBytes(res.freed_bytes)} bebas.` : `Temp cache cleared: ${formatBytes(res.freed_bytes)} freed.`)
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const navItems: { id: Page; label: string; icon: React.ReactNode }[] = [
    { id: 'studio', label: 'Studio Editor', icon: <Wand2 className="w-4 h-4" /> },
    { id: 'files-in', label: lang === 'id' ? 'Sebelum Edit (input/)' : 'Before Edit (input/)', icon: <FolderOpen className="w-4 h-4" /> },
    { id: 'files-out', label: lang === 'id' ? 'Sesudah Edit (output/)' : 'After Edit (output/)', icon: <FolderOpen className="w-4 h-4" /> },
    { id: 'batch', label: 'Batch & Gang-Sheet', icon: <Layers className="w-4 h-4" /> },
    { id: 'history', label: lang === 'id' ? 'History Lengkap' : 'History Vault', icon: <History className="w-4 h-4" /> },
    { id: 'presets', label: lang === 'id' ? 'Preset Saya' : 'My Presets', icon: <Bookmark className="w-4 h-4" /> },
    { id: 'models', label: lang === 'id' ? 'Model & Tools' : 'Models & Tools', icon: <Cpu className="w-4 h-4" /> },
    { id: 'mcp', label: 'MCP & AI', icon: <Terminal className="w-4 h-4" /> },
    { id: 'doctor', label: lang === 'id' ? 'Doctor & Privasi' : 'Doctor & Privacy', icon: <Activity className="w-4 h-4" /> },
    { id: 'help', label: 'Help & Tutorial', icon: <BookOpen className="w-4 h-4" /> },
  ]

  const onRunComplete = (res: RunResult) => {
    refreshStats()
  }

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[var(--bg)] text-[var(--text)]">
      {/* Sidebar */}
      <aside className="w-full lg:w-64 shrink-0 border-b lg:border-b-0 lg:border-r border-[var(--border)] bg-[var(--surface)] flex flex-col">
        <div className="p-4 border-b border-[var(--border)] flex items-center justify-between">
          <OnlyMageLogo size={34} dark={dark} />
        </div>

        <nav className="p-3 flex lg:flex-col gap-1 overflow-x-auto lg:overflow-visible flex-1">
          {navItems.map((item) => {
            const active = page === item.id
            return (
              <button
                key={item.id}
                onClick={() => setPage(item.id)}
                className={`flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold whitespace-nowrap transition text-left ${
                  active
                    ? 'bg-[var(--accent-soft)] om-accent-text border border-[var(--accent)] shadow-[0_0_12px_var(--accent-glow)]'
                    : 'border border-transparent hover:bg-[var(--surface-elevated)] opacity-80 hover:opacity-100'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            )
          })}
        </nav>

        <div className="hidden lg:block p-3 border-t border-[var(--border)] space-y-2 text-[11px]">
          <div className="flex items-center justify-between opacity-75">
            <span>Storage</span>
            <span className="font-mono font-bold">{formatBytes(stats.storage.total_bytes || 0)}</span>
          </div>
          <div className="flex items-center justify-between opacity-75">
            <span>Mode</span>
            <span className="om-accent-text font-bold">{lang === 'id' ? '100% Lokal • MIT' : '100% Local • MIT'}</span>
          </div>
          <button
            onClick={handleClearTemp}
            className="w-full py-1.5 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] flex items-center justify-center gap-1.5 font-semibold"
          >
            <Trash2 className="w-3 h-3" /> {lang === 'id' ? 'Bersihkan Temp' : 'Clear Temp'}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="px-5 py-3 border-b border-[var(--border)] bg-[var(--surface-elevated)]/85 backdrop-blur flex flex-wrap items-center justify-between gap-3 sticky top-0 z-30">
          <div>
            <div className="text-sm font-extrabold tracking-tight">
              {navItems.find((n) => n.id === page)?.label}
            </div>
            <div className="text-[11px] opacity-60">
              {lang === 'id' ? branding.taglineId : branding.taglineEn}
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <button
              onClick={() => setLang((l) => (l === 'id' ? 'en' : 'id'))}
              className="px-3 py-1.5 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] font-mono font-bold"
            >
              {lang.toUpperCase()}
            </button>
            <button
              onClick={() => setDark((d) => !d)}
              className="px-3 py-1.5 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] font-bold flex items-center gap-1.5"
              title="Toggle Light (Putih + Hijau Neon) / Dark (Hitam + Ungu Neon)"
            >
              {dark ? <Sun className="w-3.5 h-3.5 om-accent-text" /> : <Moon className="w-3.5 h-3.5 om-accent-text" />}
              {dark ? 'Light' : 'Dark'}
            </button>
          </div>
        </header>

        {/* Dashboard Quick Stats */}
        <div className="px-5 pt-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          {[
            { label: lang === 'id' ? 'File Masuk (input/)' : 'Input Files (input/)', value: stats.storage.input_count || 0, go: 'files-in' as Page },
            { label: lang === 'id' ? 'File Hasil (output/)' : 'Output Files (output/)', value: stats.storage.output_count || 0, go: 'files-out' as Page },
            { label: lang === 'id' ? 'Total History' : 'Total History', value: stats.history_count || 0, go: 'history' as Page },
            { label: lang === 'id' ? 'Trash Sementara' : 'Temp Trash', value: stats.storage.trash_count || 0, go: 'files-out' as Page },
          ].map((s) => (
            <button key={s.label} onClick={() => setPage(s.go)} className="om-card p-3 text-left hover:border-[var(--accent)] transition">
              <div className="opacity-65 text-[11px]">{s.label}</div>
              <div className="text-lg font-extrabold font-mono om-accent-text">{s.value}</div>
            </button>
          ))}
        </div>

        {/* Crash Recovery Banner (IndexedDB Draft) */}
        {draftBanner && (
          <div className="mx-5 mt-3 p-3 rounded-xl border border-[var(--accent)] bg-[var(--accent-soft)] flex flex-wrap items-center justify-between gap-2 text-xs">
            <span>
              <b>{lang === 'id' ? 'Pemulihan Otomatis (IndexedDB):' : 'Auto Recovery (IndexedDB):'}</b>{' '}
              {lang === 'id'
                ? `Ditemukan draft kerja terakhir yang belum selesai (${draftBanner.selectedRelPath}).`
                : `Found an unfinished work draft (${draftBanner.selectedRelPath}).`}
            </span>
            <div className="flex gap-2">
              <button
                onClick={() => {
                  setActiveFile({
                    scope: draftBanner.selectedScope,
                    rel_path: draftBanner.selectedRelPath,
                    name: draftBanner.selectedRelPath.split('/').pop() || 'draft',
                  })
                  setRecipe(draftBanner.recipe)
                  setPage('studio')
                  setDraftBanner(null)
                }}
                className="om-btn-primary px-3 py-1 rounded-lg"
              >
                {lang === 'id' ? 'Lanjutkan' : 'Resume'}
              </button>
              <button
                onClick={() => {
                  clearDraftLocal()
                  setDraftBanner(null)
                }}
                className="px-3 py-1 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)]"
              >
                {lang === 'id' ? 'Buang' : 'Discard'}
              </button>
            </div>
          </div>
        )}

        {/* Active Page */}
        <main className="p-5 flex-1">
          {page === 'studio' && (
            <StudioPage
              lang={lang}
              recipe={recipe}
              setRecipe={setRecipe}
              activeFile={activeFile}
              setActiveFile={setActiveFile}
              onRunComplete={onRunComplete}
              notify={notify}
            />
          )}
          {page === 'files-in' && (
            <FileManagerPage
              lang={lang}
              initialScope="input"
              recipe={recipe}
              onOpenInStudio={(scope, rel_path, name) => {
                setActiveFile({ scope, rel_path, name })
                setPage('studio')
              }}
              onRefreshStats={refreshStats}
              notify={notify}
            />
          )}
          {page === 'files-out' && (
            <FileManagerPage
              lang={lang}
              initialScope="output"
              recipe={recipe}
              onOpenInStudio={(scope, rel_path, name) => {
                setActiveFile({ scope, rel_path, name })
                setPage('studio')
              }}
              onRefreshStats={refreshStats}
              notify={notify}
            />
          )}
          {page === 'batch' && <BatchPage lang={lang} recipe={recipe} notify={notify} onRefreshStats={refreshStats} />}
          {page === 'history' && (
            <HistoryPage
              lang={lang}
              onReloadRecipe={(rec, inputRel) => {
                setRecipe({ ...structuredClone(DEFAULT_RECIPE), ...rec })
                if (inputRel && !inputRel.includes(':')) {
                  setActiveFile({ scope: 'input', rel_path: inputRel, name: inputRel.split('/').pop() || 'image' })
                }
                setPage('studio')
                notify(lang === 'id' ? 'Recipe berhasil dimuat ulang ke Studio!' : 'Recipe reloaded into Studio!')
              }}
              onRefreshStats={refreshStats}
              notify={notify}
            />
          )}
          {page === 'presets' && (
            <PresetsPage
              lang={lang}
              onUsePreset={(partial) => {
                setRecipe((prev) => ({
                  ...prev,
                  ...partial,
                  pre_fix: { ...prev.pre_fix, ...(partial.pre_fix || {}) },
                  background: { ...prev.background, ...(partial.background || {}) },
                  enhance: { ...prev.enhance, ...(partial.enhance || {}) },
                  vectorize: { ...prev.vectorize, ...(partial.vectorize || {}) },
                  finishing: { ...prev.finishing, ...(partial.finishing || {}) },
                  export: { ...prev.export, ...(partial.export || {}) },
                }))
                setPage('studio')
                notify(lang === 'id' ? 'Preset diterapkan ke Studio!' : 'Preset applied to Studio!')
              }}
              notify={notify}
            />
          )}
          {page === 'models' && <ModelsPage lang={lang} notify={notify} />}
          {page === 'mcp' && <McpPage lang={lang} notify={notify} />}
          {page === 'doctor' && <DoctorPage lang={lang} notify={notify} onRefreshStats={refreshStats} />}
          {page === 'help' && <HelpPage lang={lang} branding={branding} dark={dark} />}
        </main>

        {/* Footer Credits */}
        <footer className="px-5 py-3 border-t border-[var(--border)] bg-[var(--surface)] flex flex-wrap items-center justify-between gap-2 text-[11px] opacity-75">
          <div>
            <b>{branding.appName}</b> v{branding.version} • {lang === 'id' ? 'Dirancang & dibuat oleh' : 'Designed & built by'} <b className="om-accent-text">{branding.studio}</b> ({branding.author})
            <span className="ml-2 font-bold text-rose-600 dark:text-rose-400">
              • {lang === 'id' ? 'DILARANG memalsukan dokumen! Segala risiko tanggung jawab pengguna.' : 'NO document forgery! All risks are the user’s responsibility.'}
            </span>
          </div>
          <div className="flex items-center gap-3 font-mono">
            <a href={branding.instagramUrl} target="_blank" rel="noreferrer" className="hover:om-accent-text">{branding.instagramHandle}</a>
            <span>•</span>
            <span>{lang === 'id' ? 'Lisensi' : 'License'} {branding.license}</span>
          </div>
        </footer>
      </div>

      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 px-4 py-2.5 rounded-xl text-xs font-bold shadow-xl border ${
            toast.type === 'err'
              ? 'bg-rose-600 text-white border-rose-400'
              : 'bg-[var(--surface-elevated)] border-[var(--accent)] om-accent-text shadow-[0_0_20px_var(--accent-glow)]'
          }`}
        >
          {toast.msg}
        </div>
      )}
    </div>
  )
}

export default App
