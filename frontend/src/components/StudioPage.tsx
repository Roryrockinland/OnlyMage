import React, { useEffect, useRef, useState } from 'react'
import {
  Check,
  Copy,
  Download,
  Eye,
  Grid,
  ImagePlus,
  Layers,
  Loader2,
  Palette,
  Save,
  ShieldCheck,
  Sparkles,
  Upload,
  Wand2,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { api } from '../api'
import { DEFAULT_RECIPE, formatBytes, type Recipe, type RunResult } from '../types'
import { TouchupCanvas } from './TouchupCanvas'
import { VectorPlayground } from './VectorPlayground'

interface Props {
  lang: 'id' | 'en'
  recipe: Recipe
  setRecipe: React.Dispatch<React.SetStateAction<Recipe>>
  activeFile: { scope: 'input' | 'output'; rel_path: string; name: string } | null
  setActiveFile: (f: { scope: 'input' | 'output'; rel_path: string; name: string } | null) => void
  onRunComplete: (res: RunResult) => void
  notify: (msg: string, type?: 'ok' | 'err') => void
}

const PREVIEW_BGS = [
  { id: 'checker', labelId: 'Transparan', labelEn: 'Transparent', cls: 'checker-bg' },
  { id: 'white', labelId: 'Putih', labelEn: 'White', style: { background: '#FFFFFF' } },
  { id: 'black', labelId: 'Hitam', labelEn: 'Black', style: { background: '#09090F' } },
  { id: 'green', labelId: 'Hijau Neon', labelEn: 'Neon Green', style: { background: '#00E65A' } },
  { id: 'red', labelId: 'Merah', labelEn: 'Red', style: { background: '#EF4444' } },
]

const EXPORT_FORMATS = [
  { id: 'png', labelId: 'PNG Transparan', labelEn: 'Transparent PNG' },
  { id: 'svg', labelId: 'SVG Ber-Layer', labelEn: 'Layered SVG' },
  { id: 'pdf', labelId: 'PDF Vektor / Cetak', labelEn: 'Vector / Print PDF' },
  { id: 'psd', labelId: 'PSD Multi-Layer', labelEn: 'Multi-Layer PSD' },
  { id: 'webp', labelId: 'WebP', labelEn: 'WebP' },
  { id: 'jpg', labelId: 'JPG', labelEn: 'JPG' },
  { id: 'tiff', labelId: 'TIFF Cetak', labelEn: 'Print TIFF' },
  { id: 'ico', labelId: 'ICO Favicon', labelEn: 'ICO Favicon' },
  { id: 'dxf', labelId: 'DXF Laser/CNC', labelEn: 'DXF Laser/CNC' },
  { id: 'palette', labelId: 'Palet Warna', labelEn: 'Color Palette' },
  { id: 'gif', labelId: 'GIF Showcase', labelEn: 'GIF Showcase' },
]

export const StudioPage: React.FC<Props> = ({
  lang,
  recipe,
  setRecipe,
  activeFile,
  setActiveFile,
  onRunComplete,
  notify,
}) => {
  const fileRef = useRef<HTMLInputElement>(null)
  const [inspectInfo, setInspectInfo] = useState<Record<string, any> | null>(null)
  const [busy, setBusy] = useState(false)
  const [progressPct, setProgressPct] = useState(0)
  const [progressMsg, setProgressMsg] = useState('')
  const [elapsedSec, setElapsedSec] = useState(0)
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [memInfo, setMemInfo] = useState<{ status: 'safe' | 'tight' | 'critical'; ram_available_mb: number; vram_available: boolean; vram_budget_mb: number } | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const pollTimerRef = useRef<number | null>(null)
  const elapsedTimerRef = useRef<number | null>(null)
  const liveTimerRef = useRef<number | null>(null)
  const [result, setResult] = useState<RunResult | null>(null)
  const [splitPct, setSplitPct] = useState(50)
  const [zoom, setZoom] = useState(1)
  const [previewBg, setPreviewBg] = useState('checker')
  const [showHeatmap, setShowHeatmap] = useState(false)
  const [viewMode, setViewMode] = useState<'compare' | 'arena' | 'mockup' | 'touchup' | 'vector'>('compare')
  const [arenaCards, setArenaCards] = useState<{ label: string; thumb_after: string; preview_rel_path: string; qa_score: number; duration_ms: number; engine_used: string }[]>([])
  const [mockupBg, setMockupBg] = useState<'shirt-black' | 'shirt-white' | 'sticker' | 'navbar'>('shirt-black')
  const [presetName, setPresetName] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const [svgRecolorMap, setSvgRecolorMap] = useState<Record<string, string>>({})
  const [snapshots, setSnapshots] = useState<{ label: string; res: RunResult }[]>([])
  const [censorDrawStart, setCensorDrawStart] = useState<{ x: number; y: number } | null>(null)
  const [hasProModel, setHasProModel] = useState<boolean | null>(null)
  const [downloadingPro, setDownloadingPro] = useState<string | null>(null)
  const [touchupUrlOverride, setTouchupUrlOverride] = useState<string | null>(null)
  const stageImgRef = useRef<HTMLImageElement>(null)

  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)

  useEffect(() => {
    api
      .models()
      .then((res) => setHasProModel(Boolean(res.has_pro_model)))
      .catch(() => setHasProModel(null))
  }, [])

  useEffect(() => {
    if (!activeFile) return
    setTouchupUrlOverride(null)
    api
      .inspect(activeFile.rel_path, activeFile.scope)
      .then((info) => {
        setInspectInfo(info)
      })
      .catch(() => setInspectInfo(null))
  }, [activeFile])

  const handleUploadFiles = async (files: FileList | null) => {
    if (!files || !files.length) return
    try {
      setBusy(true)
      const up = await api.upload(Array.from(files), '_umum')
      if (up.uploaded.length > 0) {
        const first = up.uploaded[0]
        setActiveFile({ scope: 'input', rel_path: first.rel_path, name: first.filename })
        setResult(null)
        setArenaCards([])
        notify(`${up.uploaded.length} file di-upload ke workspace/input/_umum`)
      }
    } catch (e: any) {
      notify(e.message || 'Gagal upload', 'err')
    } finally {
      setBusy(false)
    }
  }

  const applyModePreset = (mode: string) => {
    const base = structuredClone(DEFAULT_RECIPE)
    base.mode = mode
    base.export.formats = recipe.export.formats
    if (mode === 'checkerboard') {
      base.background.anti_checkerboard = true
      base.background.ai_cutout = false
    } else if (mode === 'logo') {
      base.pre_fix.un_jpeg = true
      base.background.anti_checkerboard = true
      base.background.ai_cutout = false
      base.enhance.make_hd = true
      base.vectorize.enabled = true
      base.vectorize.preset = 'logo_flat'
      base.export.formats = ['png', 'svg', 'pdf', 'palette']
    } else if (mode === 'signature') {
      base.pre_fix.signature_mode = true
      base.background.anti_checkerboard = false
      base.background.ai_cutout = false
      base.vectorize.enabled = true
      base.vectorize.engine = 'potrace'
      base.vectorize.preset = 'bw_sketch'
      base.export.formats = ['png', 'svg']
    } else if (mode === 'dtf_no_white') {
      base.background.anti_checkerboard = false
      base.background.ai_cutout = true
      base.background.white_remove_mode = 'all'
      base.background.white_color = '#FFFFFF'
      base.background.white_tolerance = 32
      base.background.white_softness = 22
      base.background.edge_choke_px = 0.5
      base.background.unwhite = true
      base.background.defringe = true
      base.finishing.auto_trim = true
      base.finishing.dpi = 300
      base.export.formats = ['png', 'svg', 'psd']
    } else if (mode === 'sticker_dtf') {
      base.finishing.sticker_border = true
      base.finishing.sticker_cutline = true
      base.finishing.white_underbase = true
      base.export.formats = ['png', 'svg', 'pdf', 'psd']
    } else if (mode === 'product') {
      base.background.ai_cutout = true
      base.finishing.ratio = '1:1'
      base.finishing.shadow = 'contact'
    } else if (mode === 'spot_screen') {
      base.finishing.spot_separation = true
      base.finishing.halftone = true
      base.finishing.halftone_dpi = 300
    } else if (mode === 'neon_glow') {
      base.background.anti_checkerboard = false
      base.background.ai_cutout = false
      base.background.neon_glow = true
      base.finishing.auto_trim = false
      base.export.formats = ['png', 'psd']
    } else if (mode === 'doc_scan') {
      base.pre_fix.doc_scan = true
      base.pre_fix.doc_preset = 'color_scan'
      base.pre_fix.doc_paper = 'A4'
      base.background.anti_checkerboard = false
      base.background.ai_cutout = false
      base.finishing.auto_trim = false
      base.export.formats = ['png', 'pdf']
    } else if (mode === 'pas_foto') {
      base.background.anti_checkerboard = false
      base.background.ai_cutout = true
      base.background.defringe = true
      base.finishing.auto_trim = true
      base.finishing.bg_replace = '#DB1514'
      base.finishing.auto_layout = true
      base.finishing.layout_template = 'pas_foto_3x4_4r'
      base.export.formats = ['png', 'jpg', 'pdf', 'psd']
    }
    setRecipe(base)
  }

  const applySmartSuggestion = () => {
    const rec = inspectInfo?.recommended
    if (!rec) return
    const next = structuredClone(DEFAULT_RECIPE)
    next.mode = rec.mode || 'auto'
    next.background.anti_checkerboard = Boolean(rec.anti_checkerboard)
    next.background.ai_cutout = Boolean(rec.ai_cutout)
    next.background.neon_glow = Boolean(rec.neon_glow)
    next.background.white_remove_mode = (rec.white_remove_mode || 'off') as Recipe['background']['white_remove_mode']
    next.pre_fix.signature_mode = Boolean(rec.signature_mode)
    next.pre_fix.doc_scan = Boolean(rec.doc_scan)
    next.enhance.make_hd = Boolean(rec.make_hd)
    next.vectorize.enabled = Boolean(rec.vectorize)
    if (rec.vectorize_engine) next.vectorize.engine = rec.vectorize_engine
    if (rec.vectorize_preset) next.vectorize.preset = rec.vectorize_preset
    next.finishing.auto_trim = rec.auto_trim !== false
    if (rec.neon_glow) next.export.formats = ['png', 'psd']
    if (rec.doc_scan) next.export.formats = ['png', 'pdf']
    setRecipe(next)
    notify(`Saran otomatis diterapkan untuk kategori: ${inspectInfo?.detection?.category}`)
  }

  const onCensorPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!recipe.finishing.censor_enabled || !stageImgRef.current) return
    const rect = stageImgRef.current.getBoundingClientRect()
    const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
    const y = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height))
    setCensorDrawStart({ x, y })
  }

  const onCensorPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!censorDrawStart || !stageImgRef.current) return
    const rect = stageImgRef.current.getBoundingClientRect()
    const x2 = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
    const y2 = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height))
    const x = Math.min(censorDrawStart.x, x2)
    const y = Math.min(censorDrawStart.y, y2)
    const w = Math.abs(x2 - censorDrawStart.x)
    const h = Math.abs(y2 - censorDrawStart.y)
    setCensorDrawStart(null)
    if (w > 0.02 && h > 0.02) {
      setRecipe((p) => ({
        ...p,
        finishing: { ...p.finishing, censor_boxes: [...p.finishing.censor_boxes, { x, y, w, h }] },
      }))
      notify('Kotak sensor ditambahkan! Klik TERAPKAN untuk melihat hasil.')
    }
  }

  const closeJobSocket = () => {
    if (wsRef.current) {
      try {
        wsRef.current.close()
      } catch {
        // ignore
      }
      wsRef.current = null
    }
  }

  const handleCancelJob = async () => {
    if (!activeJobId) return
    try {
      await api.cancelJob(activeJobId)
      notify(t('Proses dibatalkan — RAM dilepas kembali.', 'Job cancelled — RAM released.'))
    } catch {
      // ignore
    } finally {
      closeJobSocket()
      setActiveJobId(null)
    }
  }

  const refreshMemoryHealth = () => {
    api
      .memoryPreflight()
      .then((pf) =>
        setMemInfo({
          status: pf.status,
          ram_available_mb: pf.ram_available_mb,
          vram_available: pf.vram_available,
          vram_budget_mb: pf.vram_budget_mb,
        })
      )
      .catch(() => {})
  }

  useEffect(() => {
    refreshMemoryHealth()
    return () => {
      if (pollTimerRef.current) window.clearInterval(pollTimerRef.current)
      if (elapsedTimerRef.current) window.clearInterval(elapsedTimerRef.current)
    }
  }, [])

  const stopJobTimers = () => {
    if (pollTimerRef.current) {
      window.clearInterval(pollTimerRef.current)
      pollTimerRef.current = null
    }
    if (elapsedTimerRef.current) {
      window.clearInterval(elapsedTimerRef.current)
      elapsedTimerRef.current = null
    }
  }

  const handleUnloadRam = async () => {
    try {
      await api.unloadModels()
      refreshMemoryHealth()
      notify(t('Cache model & RAM berhasil dibebaskan.', 'Model cache & RAM freed.'))
    } catch (e: any) {
      notify(e.message || 'Gagal membebaskan RAM', 'err')
    }
  }

  const handleApply = async (recipeOverride?: Recipe) => {
    if (busy) return
    if (!activeFile) {
      notify(t('Upload atau pilih gambar dulu.', 'Upload or pick an image first.'), 'err')
      return
    }
    if (liveTimerRef.current) {
      window.clearTimeout(liveTimerRef.current)
      liveTimerRef.current = null
    }
    const useRecipe = recipeOverride || recipe
    const jid = `job_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`
    let lastWsUpdate = Date.now()
    try {
      setBusy(true)
      setElapsedSec(0)
      setTouchupUrlOverride(null)
      setActiveJobId(jid)
      setProgressPct(4)
      setProgressMsg(t('Memeriksa RAM/GPU & menyiapkan worker aman...', 'Checking RAM/GPU & starting safe worker...'))
      closeJobSocket()
      stopJobTimers()

      const tStart = Date.now()
      elapsedTimerRef.current = window.setInterval(() => {
        setElapsedSec(Math.floor((Date.now() - tStart) / 1000))
      }, 500)

      try {
        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
        const ws = new WebSocket(`${proto}//${window.location.host}/ws/jobs/${jid}`)
        ws.onmessage = (ev) => {
          try {
            const data = JSON.parse(ev.data)
            lastWsUpdate = Date.now()
            if (typeof data.progress === 'number') setProgressPct(data.progress)
            if (data.message) setProgressMsg(String(data.message))
          } catch {
            // ignore
          }
        }
        wsRef.current = ws
      } catch {
        // WebSocket optional; fallback polling below keeps progress live.
      }

      // Automatic 1-second HTTP polling fallback if WebSocket drops or stalls
      pollTimerRef.current = window.setInterval(async () => {
        if (Date.now() - lastWsUpdate < 1400) return
        try {
          const st = await api.jobStatus(jid)
          if (st.status === 'running' || st.status === 'done') {
            if (typeof st.progress === 'number' && st.progress > 0) setProgressPct(st.progress)
            if (st.message) setProgressMsg(st.message)
          }
        } catch {
          // ignore transient poll errors
        }
      }, 1000)

      const res = await api.apply(activeFile.rel_path, useRecipe, activeFile.scope, '_umum', jid)
      setResult(res)
      setSnapshots((prev) => [{ label: `v${prev.length + 1}`, res }, ...prev].slice(0, 4))
      if (viewMode === 'arena' || viewMode === 'touchup') setViewMode('compare')
      setSvgRecolorMap({})
      onRunComplete(res)
      notify(t(`Selesai! Skor Auto-QA: ${res.qa.score}/100`, `Done! Auto-QA Score: ${res.qa.score}/100`))
    } catch (e: any) {
      notify(e.message || 'Gagal memproses', 'err')
    } finally {
      stopJobTimers()
      closeJobSocket()
      setActiveJobId(null)
      setBusy(false)
      setProgressPct(0)
      setProgressMsg('')
      setElapsedSec(0)
      refreshMemoryHealth()
    }
  }

  // Live instant re-apply when adjusting white/edge sliders after a mask is already cached (~100ms).
  const scheduleLiveApply = (nextRecipe: Recipe) => {
    setRecipe(nextRecipe)
    if (!activeFile || !result || busy) return
    if (liveTimerRef.current) window.clearTimeout(liveTimerRef.current)
    liveTimerRef.current = window.setTimeout(() => {
      handleApply(nextRecipe)
    }, 380)
  }

  const handleQuickWhiteMode = (mode: 'outer_and_gaps' | 'all') => {
    const next: Recipe = {
      ...recipe,
      background: {
        ...recipe.background,
        ai_cutout: true,
        white_remove_mode: mode,
        white_color: '#FFFFFF',
        white_tolerance: mode === 'all' ? 32 : 28,
        white_softness: 22,
        edge_choke_px: mode === 'all' ? Math.max(0.5, recipe.background.edge_choke_px) : recipe.background.edge_choke_px,
        unwhite: true,
        defringe: true,
      },
    }
    setRecipe(next)
    if (activeFile) handleApply(next)
  }

  const handleCleanHalo = () => {
    const next: Recipe = {
      ...recipe,
      background: {
        ...recipe.background,
        white_remove_mode: recipe.background.white_remove_mode === 'off' ? 'outer_and_gaps' : recipe.background.white_remove_mode,
        white_tolerance: Math.min(75, Math.max(30, recipe.background.white_tolerance + 6)),
        edge_choke_px: Math.min(2.0, Math.max(0.5, Number((recipe.background.edge_choke_px + 0.5).toFixed(1)))),
        alpha_floor: Math.min(60, Math.max(18, recipe.background.alpha_floor + 6)),
        unwhite: true,
        defringe: true,
      },
    }
    setRecipe(next)
    if (activeFile) handleApply(next)
  }

  const handleDownloadProModel = async (modelId: 'isnet-general-use' | 'birefnet-general-lite') => {
    setDownloadingPro(modelId)
    try {
      await api.downloadModel(modelId)
      setHasProModel(true)
      setRecipe((p) => ({ ...p, background: { ...p.background, model: 'auto' } }))
      notify(t(`Model AI Pro (${modelId}) terpasang! Hasil cutout kini 1024px ultra-tajam.`, `AI Pro model (${modelId}) installed! Cutouts now use 1024px.`))
    } catch (e: any) {
      notify(e.message || 'Gagal mengunduh model AI Pro', 'err')
    } finally {
      setDownloadingPro(null)
    }
  }

  const handleRunArena = async () => {
    if (!activeFile) return
    try {
      setBusy(true)
      setViewMode('arena')
      const out = await api.arena(activeFile.rel_path, ['anti_checkerboard', 'u2netp', 'birefnet-general-lite', 'ben2-base'], activeFile.scope)
      setArenaCards(out.cards)
      notify('Arena 2×2 selesai dibandingkan!')
    } catch (e: any) {
      notify(e.message || 'Arena gagal', 'err')
    } finally {
      setBusy(false)
    }
  }

  const handleDownloadSelected = async () => {
    if (!result) return
    const wanted = new Set(recipe.export.formats)
    const matched = result.outputs.filter((o) => wanted.has(o.format) || (wanted.has('svg') && o.format === 'cutline_svg') || (wanted.has('palette') && o.format.startsWith('palette_')))
    const targets = matched.length ? matched : result.outputs
    if (targets.length === 1) {
      const a = document.createElement('a')
      a.href = api.rawUrl('output', targets[0].rel_path, true)
      a.download = targets[0].filename
      a.click()
    } else {
      await api.downloadZip('output', targets.map((o) => o.rel_path), `${result.input_name.replace(/\.[^.]+$/, '')}_onlymage.zip`)
    }
  }

  const handleCopyPng = async () => {
    if (!result) return
    const png = result.outputs.find((o) => o.format === 'png')
    if (!png) return
    try {
      const res = await fetch(api.rawUrl('output', png.rel_path))
      const blob = await res.blob()
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })])
      notify(t('PNG transparan disalin ke Clipboard! Siap Ctrl+V.', 'Transparent PNG copied to clipboard! Ready to paste.'))
    } catch {
      notify(t('Browser menolak clipboard otomatis, silakan klik Download.', 'Clipboard blocked; please use Download.'), 'err')
    }
  }

  const handleSavePreset = async () => {
    if (!presetName.trim()) {
      notify('Isi nama preset dulu.', 'err')
      return
    }
    try {
      await api.savePreset(presetName.trim(), recipe)
      setPresetName('')
      notify('Preset kustom berhasil disimpan!')
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const handleRecolorApply = async () => {
    const svgOut = result?.outputs.find((o) => o.format === 'svg')
    if (!svgOut) return
    try {
      const res = await api.recolorSvg(svgOut.rel_path, svgRecolorMap)
      setResult((prev) =>
        prev
          ? {
              ...prev,
              outputs: [...prev.outputs, { format: 'svg', filename: res.filename, rel_path: res.rel_path, size_bytes: res.svg.length }],
            }
          : prev
      )
      notify(`SVG warna baru tersimpan: ${res.filename}`)
    } catch (e: any) {
      notify(e.message, 'err')
    }
  }

  const toggleFormat = (id: string) => {
    setRecipe((prev) => {
      const cur = new Set(prev.export.formats)
      if (cur.has(id)) {
        if (cur.size > 1) cur.delete(id)
      } else {
        cur.add(id)
      }
      return { ...prev, export: { ...prev.export, formats: Array.from(cur) } }
    })
  }

  const origUrl = activeFile ? api.rawUrl(activeFile.scope, activeFile.rel_path) : ''
  const afterPng = result?.outputs.find((o) => o.format === 'png')
  const afterUrl = touchupUrlOverride || (afterPng ? api.rawUrl('output', afterPng.rel_path) : '')
  const svgOut = result?.outputs.find((o) => o.format === 'svg')
  const activeBgObj = PREVIEW_BGS.find((b) => b.id === previewBg) || PREVIEW_BGS[0]
  const whiteHaloPct = Math.round(Number(result?.qa?.metrics?.white_edge_ratio || 0) * 100)

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
      {/* LEFT: Dropdown + Checkbox Controls */}
      <div className="xl:col-span-4 space-y-4">
        <div className="om-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-bold text-sm flex items-center gap-2">
              <Wand2 className="w-4 h-4 om-accent-text" />
              {t('1. Dropdown Pengaturan', '1. Dropdown Controls')}
            </h2>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-[var(--border)] opacity-75">
              {t('100% Lokal', '100% Local')}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-2.5 text-xs">
            <label className="space-y-1">
              <span className="opacity-75 font-semibold">{t('Mode Cepat', 'Quick Mode')}</span>
              <select className="om-select w-full" value={recipe.mode} onChange={(e) => applyModePreset(e.target.value)}>
                <option value="auto">{t('Otomatis Pintar (1 Klik)', 'Smart Auto (1-Click)')}</option>
                <option value="dtf_no_white">{t('Logo / Sablon DTF (Hapus Semua Putih)', 'Logo / DTF Print (Remove All White)')}</option>
                <option value="checkerboard">{t('Hapus Kotak-Kotak Palsu (Anti-Checkerboard)', 'Remove Fake Checkerboard')}</option>
                <option value="logo">{t('Logo HD → Vector SVG', 'HD Logo → Vector SVG')}</option>
                <option value="signature">{t('Scan Tanda Tangan / Stempel Kertas', 'Scan Paper Signature / Stamp')}</option>
                <option value="sticker_dtf">{t('Stiker DTF + Cutline + PSD', 'DTF Sticker + Cutline + PSD')}</option>
                <option value="product">{t('Foto Produk Marketplace (1:1 + Shadow)', 'Marketplace Product (1:1 + Shadow)')}</option>
                <option value="spot_screen">{t('Sablon Manual (Halftone + Spot Color)', 'Screen Print (Halftone + Spot Color)')}</option>
                <option value="neon_glow">{t('Neon / Glow Extract (Simpan Aura Cahaya)', 'Neon / Glow Extract (Keep Aura)')}</option>
                <option value="doc_scan">{t('Scan Dokumen (CamScanner Lokal)', 'Document Scan (Local CamScanner)')}</option>
                <option value="pas_foto">{t('Pas Foto Studio (Merah/Biru/Putih + 4R)', 'ID Photo Studio (Red/Blue/White + 4R)')}</option>
              </select>
            </label>

            <div className="grid grid-cols-2 gap-2.5">
              <label className="space-y-1">
                <span className="opacity-75 font-semibold">{t('Model Cutout', 'Cutout Model')}</span>
                <select
                  className="om-select w-full"
                  value={recipe.background.model}
                  onChange={(e) => setRecipe((p) => ({ ...p, background: { ...p.background, model: e.target.value } }))}
                >
                  <option value="auto">{t('Auto (Terbaik Terpasang)', 'Auto (Best Installed)')}</option>
                  <option value="birefnet-general-lite">BiRefNet Lite (MIT)</option>
                  <option value="ben2-base">{t('BEN2 Rambut/Bulu (MIT)', 'BEN2 Hair/Fur (MIT)')}</option>
                  <option value="isnet-general-use">IS-Net General</option>
                  <option value="u2netp">{t('U²-Netp (Ringan)', 'U²-Netp (Light)')}</option>
                  <option value="bria-rmbg-2.0">{t('RMBG 2.0 (NC Opsional)', 'RMBG 2.0 (Optional NC)')}</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="opacity-75 font-semibold">Make HD Scale</span>
                <select
                  className="om-select w-full"
                  value={recipe.enhance.scale}
                  onChange={(e) => setRecipe((p) => ({ ...p, enhance: { ...p.enhance, scale: Number(e.target.value) } }))}
                >
                  <option value={2}>{t('2× HD Tajam', '2× Crisp HD')}</option>
                  <option value={4}>4× Ultra HD</option>
                </select>
              </label>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <label className="space-y-1">
                <span className="opacity-75 font-semibold">{t('Engine Vectorize', 'Vectorize Engine')}</span>
                <select
                  className="om-select w-full"
                  value={recipe.vectorize.engine}
                  onChange={(e) => setRecipe((p) => ({ ...p, vectorize: { ...p.vectorize, engine: e.target.value } }))}
                >
                  <option value="vtracer">{t('VTracer (Warna Bézier)', 'VTracer (Color Bézier)')}</option>
                  <option value="potrace">{t('Potrace (Mono Tajam)', 'Potrace (Sharp Mono)')}</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="opacity-75 font-semibold">{t('Preset Vector', 'Vector Preset')}</span>
                <select
                  className="om-select w-full"
                  value={recipe.vectorize.preset}
                  onChange={(e) => setRecipe((p) => ({ ...p, vectorize: { ...p.vectorize, preset: e.target.value } }))}
                >
                  <option value="logo_flat">Logo / Flat</option>
                  <option value="illustration">{t('Ilustrasi Warna', 'Color Illustration')}</option>
                  <option value="bw_sketch">{t('Hitam-Putih / Sketsa', 'B&W / Sketch')}</option>
                  <option value="high_detail">{t('Poster Detail Tinggi', 'High-Detail Poster')}</option>
                </select>
              </label>

              <label className="space-y-1 col-span-2">
                <span className="opacity-75 font-semibold">{t('Susunan Layer SVG (Anti-Celah)', 'SVG Layer Mode (Anti-Gap)')}</span>
                <select
                  className="om-select w-full"
                  value={recipe.vectorize.hierarchical || 'stacked'}
                  onChange={(e) => setRecipe((p) => ({ ...p, vectorize: { ...p.vectorize, hierarchical: e.target.value as 'stacked' | 'cutout' } }))}
                >
                  <option value="stacked">{t('Stacked — Anti-Celah (Rekomendasi Logo/Cetak)', 'Stacked — No Hairline Gaps (Best for Logos)')}</option>
                  <option value="cutout">{t('Cutout — Layer Terpisah (Plotter/Vinyl)', 'Cutout — Non-Overlapping (Plotter/Vinyl)')}</option>
                </select>
              </label>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <label className="space-y-1">
                <span className="opacity-75 font-semibold">{t('Rasio Kanvas', 'Canvas Ratio')}</span>
                <select
                  className="om-select w-full"
                  value={recipe.finishing.ratio}
                  onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, ratio: e.target.value } }))}
                >
                  <option value="original">{t('Asli', 'Original')}</option>
                  <option value="1:1">1:1 Marketplace</option>
                  <option value="4:5">4:5 Instagram</option>
                  <option value="16:9">16:9 Banner/YT</option>
                  <option value="A4">{t('A4 Cetak', 'A4 Print')}</option>
                  <option value="A3">{t('A3 Cetak', 'A3 Print')}</option>
                  <option value="DTF">DTF Roll</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="opacity-75 font-semibold">{t('DPI Cetak', 'Print DPI')}</span>
                <select
                  className="om-select w-full"
                  value={recipe.finishing.dpi}
                  onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, dpi: Number(e.target.value) } }))}
                >
                  <option value={72}>72 DPI (Web)</option>
                  <option value={150}>150 DPI (Draft)</option>
                  <option value={300}>{t('300 DPI (Standar Cetak)', '300 DPI (Print Standard)')}</option>
                  <option value={600}>{t('600 DPI (Ultra Cetak)', '600 DPI (Ultra Print)')}</option>
                </select>
              </label>
            </div>
          </div>
        </div>

        {/* Checklist Pipeline */}
        <div className="om-card p-4 space-y-3 text-xs">
          <h2 className="font-bold text-sm flex items-center gap-2">
            <Layers className="w-4 h-4 om-accent-text" />
            {t('2. Centang Fungsi (Multi-Select)', '2. Check Functions to Apply')}
          </h2>

          <div className="space-y-1.5">
            <div className="text-[11px] font-bold uppercase tracking-wider opacity-55">{t('Pre-Fix, Scan & Cutout', 'Pre-Fix, Scan & Cutout')}</div>
            {[
              { key: 'deskew', label: t('Luruskan Foto Miring (Deskew)', 'Straighten Perspective (Deskew)'), checked: recipe.pre_fix.deskew, onChange: (v: boolean) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, deskew: v } })) },
              { key: 'doc_scan', label: t('Mode Scan Dokumen (CamScanner Lokal)', 'Document Scan Mode (Local CamScanner)'), checked: recipe.pre_fix.doc_scan, onChange: (v: boolean) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, doc_scan: v } })) },
              { key: 'corner_clean', label: t('Bersihkan Ikon Sudut (Inpaint)', 'Clean Corner Icon (Inpaint)'), checked: recipe.pre_fix.corner_clean, onChange: (v: boolean) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, corner_clean: v } })) },
              { key: 'un_jpeg', label: t('Bersihkan Kompresi WA (Un-JPEG)', 'Clean Compression / Noise (Un-JPEG)'), checked: recipe.pre_fix.un_jpeg, onChange: (v: boolean) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, un_jpeg: v } })) },
              { key: 'moire', label: t('Bersihkan Garis Moiré Layar', 'Remove Screen Moiré Stripes'), checked: recipe.pre_fix.moire_clean, onChange: (v: boolean) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, moire_clean: v } })) },
              { key: 'sig', label: t('Scan Tanda Tangan / Stempel Kertas', 'Extract Paper Signature / Stamp'), checked: recipe.pre_fix.signature_mode, onChange: (v: boolean) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, signature_mode: v } })) },
              { key: 'neon_glow', label: t('Mode Neon / Glow Extract (Simpan Splash)', 'Neon / Glow Extract (Keep Aura)'), checked: recipe.background.neon_glow, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, neon_glow: v } })) },
              { key: 'ck', label: t('Hapus Kotak-Kotak Palsu (Anti-Checkerboard)', 'Remove Fake Checkerboard'), checked: recipe.background.anti_checkerboard, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, anti_checkerboard: v } })) },
              { key: 'holes', label: t('Bersihkan Lubang Huruf O/A/B (Hole Hunter)', 'Clean Enclosed Holes O/A/B (Hole Hunter)'), checked: recipe.background.remove_holes, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, remove_holes: v } })) },
              { key: 'ai', label: t('Remove Background (AI Cutout)', 'Remove Background (AI Cutout)'), checked: recipe.background.ai_cutout, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, ai_cutout: v } })) },
              { key: 'defringe', label: t('Defringe / Anti-Halo Tepi', 'Defringe / Edge Anti-Halo'), checked: recipe.background.defringe, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, defringe: v } })) },
              { key: 'tta', label: t('Presisi Tinggi Cutout (Flip-TTA, 0 RAM Ekstra)', 'High-Precision Cutout (Flip-TTA, 0 Extra RAM)'), checked: !!recipe.background.tta_flip, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, tta_flip: v } })) },
              { key: 'chroma', label: t('Hapus Chroma Key (Layar Hijau/Multi-Warna)', 'Chroma Key (Green Screen / Multi-Color)'), checked: recipe.background.chroma_key, onChange: (v: boolean) => setRecipe((p) => ({ ...p, background: { ...p.background, chroma_key: v } })) },
            ].map((item) => (
              <label key={item.key} className="flex items-center gap-2.5 py-0.5 cursor-pointer hover:opacity-100 opacity-90">
                <input type="checkbox" className="om-checkbox" checked={item.checked} onChange={(e) => item.onChange(e.target.checked)} />
                <span>{item.label}</span>
              </label>
            ))}

            {/* Contextual controls ONLY shown when checked! */}
            {recipe.pre_fix.doc_scan && (
              <div className="p-2.5 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40 space-y-2">
                <div className="grid grid-cols-2 gap-2">
                  <select className="om-select text-[11px] py-1" value={recipe.pre_fix.doc_preset} onChange={(e) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, doc_preset: e.target.value } }))}>
                    <option value="color_scan">{t('Color Scan (KTP/Stempel)', 'Color Scan (ID/Stamps)')}</option>
                    <option value="grayscale">{t('Grayscale Arsip', 'Grayscale Archive')}</option>
                    <option value="bw_crisp">B&W Ultra-Crisp</option>
                    <option value="flatten_only">{t('Original Lurus Saja', 'Flatten Only')}</option>
                  </select>
                  <select className="om-select text-[11px] py-1" value={recipe.pre_fix.doc_paper} onChange={(e) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, doc_paper: e.target.value } }))}>
                    <option value="original">{t('Kertas Asli', 'Original Size')}</option>
                    <option value="A4">Fit A4</option>
                    <option value="F4">Fit F4 / Folio</option>
                    <option value="Letter">Fit Letter</option>
                    <option value="KTP">Fit ID/KTP (85.6×54mm)</option>
                  </select>
                </div>
                <label className="block text-[10px]">
                  {t('Kontras Scan', 'Scan Contrast')}: <b>{recipe.pre_fix.doc_contrast.toFixed(2)}</b>
                  <input type="range" min={0.9} max={2.0} step={0.05} className="w-full accent-[var(--accent)]" value={recipe.pre_fix.doc_contrast} onChange={(e) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, doc_contrast: Number(e.target.value) } }))} />
                </label>
              </div>
            )}

            {recipe.pre_fix.corner_clean && (
              <div className="p-2 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40">
                <select className="om-select w-full text-[11px] py-1" value={recipe.pre_fix.corner_target} onChange={(e) => setRecipe((p) => ({ ...p, pre_fix: { ...p.pre_fix, corner_target: e.target.value } }))}>
                  <option value="bottom-left">{t('Sudut Kiri Bawah', 'Bottom Left Corner')}</option>
                  <option value="bottom-right">{t('Sudut Kanan Bawah', 'Bottom Right Corner')}</option>
                  <option value="top-left">{t('Sudut Kiri Atas', 'Top Left Corner')}</option>
                  <option value="top-right">{t('Sudut Kanan Atas', 'Top Right Corner')}</option>
                </select>
              </div>
            )}

            {recipe.background.neon_glow && (
              <div className="p-2.5 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40 space-y-1.5 text-[10px]">
                <label className="block">{t('Cutoff Gelap', 'Dark Cutoff')}: <b>{recipe.background.neon_cutoff}</b>
                  <input type="range" min={0} max={80} className="w-full accent-[var(--accent)]" value={recipe.background.neon_cutoff} onChange={(e) => setRecipe((p) => ({ ...p, background: { ...p.background, neon_cutoff: Number(e.target.value) } }))} />
                </label>
                <label className="block">{t('Lebar Aura Glow', 'Glow Aura Spread')}: <b>{recipe.background.neon_gamma.toFixed(2)}</b>
                  <input type="range" min={0.4} max={1.6} step={0.05} className="w-full accent-[var(--accent)]" value={recipe.background.neon_gamma} onChange={(e) => setRecipe((p) => ({ ...p, background: { ...p.background, neon_gamma: Number(e.target.value) } }))} />
                </label>
                <label className="block">{t('Boost Cahaya Neon', 'Neon Light Boost')}: <b>{recipe.background.neon_boost.toFixed(2)}×</b>
                  <input type="range" min={0.8} max={2.2} step={0.05} className="w-full accent-[var(--accent)]" value={recipe.background.neon_boost} onChange={(e) => setRecipe((p) => ({ ...p, background: { ...p.background, neon_boost: Number(e.target.value) } }))} />
                </label>
              </div>
            )}

            {/* Studio White Removal (Color-to-Alpha) + Live Edge Clean Controls */}
            <div className="p-2.5 mt-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-2 text-[10px]">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-[11px] opacity-90">{t('Hapus Putih / Solid BG (Anti-Halo)', 'Remove White / Solid BG (Anti-Halo)')}</span>
                {recipe.background.white_remove_mode !== 'off' && (
                  <button
                    onClick={() => scheduleLiveApply({ ...recipe, background: { ...recipe.background, white_color: '#FFFFFF' } })}
                    className="px-1.5 py-0.5 rounded border border-[var(--border)] bg-white text-slate-900 font-bold text-[9px]"
                    title="Set #FFFFFF"
                  >
                    #FFF
                  </button>
                )}
              </div>
              <select
                className="om-select w-full text-[11px] py-1"
                value={recipe.background.white_remove_mode}
                onChange={(e) =>
                  scheduleLiveApply({
                    ...recipe,
                    background: {
                      ...recipe.background,
                      white_remove_mode: e.target.value as Recipe['background']['white_remove_mode'],
                    },
                  })
                }
              >
                <option value="off">{t('Nonaktif (Mode Foto Biasa)', 'Off (Standard Photo)')}</option>
                <option value="outer_and_gaps">{t('Hapus Putih Luar & Celah Teks (Aman Desain)', 'Outer White & Text Gaps (Safe)')}</option>
                <option value="all">{t('Hapus Semua Putih (Logo / Sablon DTF)', 'Remove All White (Logo / DTF)')}</option>
              </select>

              {recipe.background.white_remove_mode !== 'off' && (
                <div className="space-y-1.5 pt-1">
                  <label className="flex items-center justify-between gap-2">
                    <span>{t('Warna Target', 'Target Color')}</span>
                    <input
                      type="color"
                      value={recipe.background.white_color || '#FFFFFF'}
                      onChange={(e) => scheduleLiveApply({ ...recipe, background: { ...recipe.background, white_color: e.target.value.toUpperCase() } })}
                      className="w-8 h-5 rounded border border-[var(--border)] bg-transparent cursor-pointer"
                    />
                  </label>
                  <label className="block">
                    {t('Toleransi Putih', 'White Tolerance')}: <b>{recipe.background.white_tolerance}</b>
                    <input
                      type="range"
                      min={6}
                      max={85}
                      step={1}
                      className="w-full accent-[var(--accent)]"
                      value={recipe.background.white_tolerance}
                      onChange={(e) => scheduleLiveApply({ ...recipe, background: { ...recipe.background, white_tolerance: Number(e.target.value) } })}
                    />
                  </label>
                  <label className="block">
                    {t('Kehalusan Tepi (Softness)', 'Edge Softness')}: <b>{recipe.background.white_softness}</b>
                    <input
                      type="range"
                      min={6}
                      max={60}
                      step={1}
                      className="w-full accent-[var(--accent)]"
                      value={recipe.background.white_softness}
                      onChange={(e) => scheduleLiveApply({ ...recipe, background: { ...recipe.background, white_softness: Number(e.target.value) } })}
                    />
                  </label>
                </div>
              )}

              {(recipe.background.ai_cutout || recipe.background.white_remove_mode !== 'off') && (
                <div className="space-y-1.5 pt-1.5 border-t border-[var(--border)]/60">
                  <label className="block">
                    {t('Bersihkan Kabut Tepi (Alpha Floor)', 'Clear Faint Fog (Alpha Floor)')}: <b>{recipe.background.alpha_floor}</b>
                    <input
                      type="range"
                      min={0}
                      max={80}
                      step={2}
                      className="w-full accent-[var(--accent)]"
                      value={recipe.background.alpha_floor}
                      onChange={(e) => scheduleLiveApply({ ...recipe, background: { ...recipe.background, alpha_floor: Number(e.target.value) } })}
                    />
                  </label>
                  <label className="block">
                    {t('Kikis Garis Putih (Edge Choke)', 'Trim White Rim (Edge Choke)')}: <b>{recipe.background.edge_choke_px.toFixed(1)} px</b>
                    <input
                      type="range"
                      min={0}
                      max={2.5}
                      step={0.5}
                      className="w-full accent-[var(--accent)]"
                      value={recipe.background.edge_choke_px}
                      onChange={(e) => scheduleLiveApply({ ...recipe, background: { ...recipe.background, edge_choke_px: Number(e.target.value) } })}
                    />
                  </label>
                  <label className="flex items-center gap-2 pt-0.5 cursor-pointer">
                    <input
                      type="checkbox"
                      className="om-checkbox"
                      checked={recipe.background.unwhite}
                      onChange={(e) => scheduleLiveApply({ ...recipe, background: { ...recipe.background, unwhite: e.target.checked } })}
                    />
                    <span>{t('Color-to-Alpha Unwhite (Anti-Halo Putih)', 'Color-to-Alpha Unwhite (Anti-White Halo)')}</span>
                  </label>
                </div>
              )}
            </div>

            {recipe.background.chroma_key && (
              <div className="p-2.5 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40 space-y-1.5 text-[10px]">
                <label className="flex items-center justify-between gap-2">
                  <span>{t('Warna Chroma Key', 'Chroma Key Color')}</span>
                  <input
                    type="color"
                    value={recipe.background.chroma_colors[0] || '#00FF00'}
                    onChange={(e) => setRecipe((p) => ({ ...p, background: { ...p.background, chroma_colors: [e.target.value.toUpperCase()] } }))}
                    className="w-8 h-5 rounded border border-[var(--border)] bg-transparent cursor-pointer"
                  />
                </label>
                <label className="block">
                  {t('Toleransi Chroma', 'Chroma Tolerance')}: <b>{recipe.background.chroma_tolerance}</b>
                  <input
                    type="range"
                    min={10}
                    max={110}
                    className="w-full accent-[var(--accent)]"
                    value={recipe.background.chroma_tolerance}
                    onChange={(e) => setRecipe((p) => ({ ...p, background: { ...p.background, chroma_tolerance: Number(e.target.value) } }))}
                  />
                </label>
              </div>
            )}
          </div>

          <div className="space-y-1.5 pt-2 border-t border-[var(--border)]">
            <div className="text-[11px] font-bold uppercase tracking-wider opacity-55">Make HD & Vectorize</div>
            {[
              { key: 'hd', label: t('Make HD (Upscale & Tajamkan)', 'Make HD (Upscale & Sharpen)'), checked: recipe.enhance.make_hd, onChange: (v: boolean) => setRecipe((p) => ({ ...p, enhance: { ...p.enhance, make_hd: v } })) },
              { key: 'split', label: t('Auto-Split Banyak Objek (1 lembar → N file)', 'Auto-Split Multi Objects (1 sheet → N files)'), checked: recipe.enhance.auto_split, onChange: (v: boolean) => setRecipe((p) => ({ ...p, enhance: { ...p.enhance, auto_split: v } })) },
              { key: 'vec', label: t('Vectorize ke SVG Tanpa Pecah', 'Vectorize to Crisp SVG'), checked: recipe.vectorize.enabled, onChange: (v: boolean) => setRecipe((p) => ({ ...p, vectorize: { ...p.vectorize, enabled: v } })) },
              { key: 'sharp', label: t('Sharp Typography (Anti-Meleot Logo)', 'Sharp Typography (Crisp Logo Edges)'), checked: recipe.vectorize.sharp_typography, onChange: (v: boolean) => setRecipe((p) => ({ ...p, vectorize: { ...p.vectorize, sharp_typography: v } })) },
              { key: 'lineart', label: t('Mode Line-Art / Vinyl / Laser Engrave', 'Line-Art / Vinyl / Laser Engrave Mode'), checked: recipe.vectorize.line_art, onChange: (v: boolean) => setRecipe((p) => ({ ...p, vectorize: { ...p.vectorize, line_art: v } })) },
            ].map((item) => (
              <label key={item.key} className="flex items-center gap-2.5 py-0.5 cursor-pointer hover:opacity-100 opacity-90">
                <input type="checkbox" className="om-checkbox" checked={item.checked} onChange={(e) => item.onChange(e.target.checked)} />
                <span>{item.label}</span>
              </label>
            ))}
          </div>

          <div className="space-y-1.5 pt-2 border-t border-[var(--border)]">
            <div className="text-[11px] font-bold uppercase tracking-wider opacity-55">{t('Finishing, Pas Foto & Keamanan', 'Finishing, ID Photo & Privacy')}</div>
            {[
              { key: 'trim', label: t('Auto-Crop / Trim Transparan', 'Auto-Crop / Trim Transparency'), checked: recipe.finishing.auto_trim, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, auto_trim: v } })) },
              { key: 'bg_replace', label: t('Ganti Warna Background / Pas Foto', 'Change Background Color / ID Photo'), checked: Boolean(recipe.finishing.bg_replace), onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, bg_replace: v ? '#DB1514' : '' } })) },
              { key: 'auto_layout', label: t('Tata Ulang / Auto-Layout (KTP / 4R / Grid)', 'Auto-Layout Sheet (ID / 4R / Grid)'), checked: recipe.finishing.auto_layout, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, auto_layout: v } })) },
              { key: 'sticker', label: t('Border Stiker + Layer CUTLINE SVG', 'Sticker Border + CUTLINE SVG Layer'), checked: recipe.finishing.sticker_border, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, sticker_border: v } })) },
              { key: 'underbase', label: t('White Underbase + Choke (DTF)', 'White Underbase + Choke (DTF)'), checked: recipe.finishing.white_underbase, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, white_underbase: v } })) },
              { key: 'halftone', label: t('Efek Halftone / Raster Sablon (Pilih DPI)', 'Halftone / Screen Raster (Choose DPI)'), checked: recipe.finishing.halftone, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, halftone: v } })) },
              { key: 'spot', label: t('Pisah Warna Sablon Manual (Spot Color)', 'Spot Color Screen Separation'), checked: recipe.finishing.spot_separation, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, spot_separation: v } })) },
              { key: 'shadow', label: t('Contact Shadow Realistis', 'Realistic Contact Shadow'), checked: recipe.finishing.shadow === 'contact', onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, shadow: v ? 'contact' : '' } })) },
              { key: 'secwm', label: t('Watermark Keamanan KTP / SIM', 'Security ID Watermark'), checked: Boolean(recipe.finishing.security_watermark), onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, security_watermark: v ? t('HANYA UNTUK VERIFIKASI', 'FOR VERIFICATION ONLY') : '' } })) },
              { key: 'censor', label: t('Sensor Data Sensitif (Censor Box — Default OFF)', 'Sensitive Data Censor Box (Default OFF)'), checked: recipe.finishing.censor_enabled, onChange: (v: boolean) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, censor_enabled: v } })) },
            ].map((item) => (
              <label key={item.key} className="flex items-center gap-2.5 py-0.5 cursor-pointer hover:opacity-100 opacity-90">
                <input type="checkbox" className="om-checkbox" checked={item.checked} onChange={(e) => item.onChange(e.target.checked)} />
                <span>{item.label}</span>
              </label>
            ))}

            {/* Pas Foto Background Color Presets */}
            {Boolean(recipe.finishing.bg_replace) && (
              <div className="p-2.5 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40 space-y-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  {[
                    { name: t('Merah', 'Red'), hex: '#DB1514' },
                    { name: t('Biru', 'Blue'), hex: '#0B5ED7' },
                    { name: t('Putih', 'White'), hex: '#FFFFFF' },
                    { name: t('Abu', 'Gray'), hex: '#E2E8F0' },
                  ].map((c) => (
                    <button
                      key={c.hex}
                      onClick={() => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, bg_replace: c.hex } }))}
                      className={`px-2 py-1 rounded-lg border text-[10px] font-bold flex items-center gap-1 ${recipe.finishing.bg_replace === c.hex ? 'border-[var(--accent)]' : 'border-[var(--border)]'}`}
                    >
                      <span className="w-3 h-3 rounded-sm border border-slate-400/50" style={{ background: c.hex }} />
                      {c.name}
                    </button>
                  ))}
                  <input
                    type="color"
                    value={recipe.finishing.bg_replace || '#DB1514'}
                    onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, bg_replace: e.target.value } }))}
                    className="w-7 h-6 cursor-pointer rounded bg-transparent"
                  />
                </div>
                <label className="flex items-center gap-2 text-[10px]">
                  <input type="checkbox" className="om-checkbox" checked={recipe.finishing.bg_gradient} onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, bg_gradient: e.target.checked } }))} />
                  <span>{t('Gunakan Gradient Studio Halus', 'Use Soft Studio Gradient')}</span>
                </label>
              </div>
            )}

            {/* Auto-Layout Template Dropdown */}
            {recipe.finishing.auto_layout && (
              <div className="p-2 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40">
                <select className="om-select w-full text-[11px] py-1" value={recipe.finishing.layout_template} onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, layout_template: e.target.value } }))}>
                  <option value="pas_foto_3x4_4r">{t('Pas Foto 3×4 cm (Lembar 4R)', 'ID Photo 3×4 cm (4R Sheet)')}</option>
                  <option value="pas_foto_4x6_4r">{t('Pas Foto 4×6 cm (Lembar 4R)', 'ID Photo 4×6 cm (4R Sheet)')}</option>
                  <option value="pas_foto_2x3_4r">{t('Pas Foto 2×3 cm (Lembar 4R)', 'ID Photo 2×3 cm (4R Sheet)')}</option>
                  <option value="ktp_a4">{t('KTP / ID Card (A4 Ukuran Asli)', 'ID Card (A4 True Size)')}</option>
                  <option value="grid_4">{t('Grid 4 per Halaman A4', '4-Grid per A4 Page')}</option>
                  <option value="grid_6">{t('Grid 6 per Halaman A4', '6-Grid per A4 Page')}</option>
                </select>
              </div>
            )}

            {/* Raster / Halftone DPI Selector */}
            {recipe.finishing.halftone && (
              <div className="p-2.5 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40 space-y-2 text-[10px]">
                <label className="block font-semibold">
                  {t('DPI Raster / Halftone:', 'Raster / Halftone DPI:')}
                  <select className="om-select w-full text-[11px] py-1 mt-1" value={recipe.finishing.halftone_dpi} onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, halftone_dpi: Number(e.target.value) } }))}>
                    <option value={72}>{t('72 DPI (Retro / Titik Besar)', '72 DPI (Retro / Large Dots)')}</option>
                    <option value={150}>{t('150 DPI (Sedang / Poster)', '150 DPI (Medium / Poster)')}</option>
                    <option value={300}>{t('300 DPI (Standar Sablon/Cetak)', '300 DPI (Print Standard)')}</option>
                    <option value={600}>{t('600 DPI (Ultra Halus / Presisi)', '600 DPI (Ultra Fine / Precision)')}</option>
                  </select>
                </label>
                <label className="block">{t('Ukuran Titik Dasar', 'Base Dot Size')}: <b>{recipe.finishing.halftone_dot_size} px</b>
                  <input type="range" min={4} max={20} className="w-full accent-[var(--accent)]" value={recipe.finishing.halftone_dot_size} onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, halftone_dot_size: Number(e.target.value) } }))} />
                </label>
              </div>
            )}

            {/* Security Watermark Input */}
            {Boolean(recipe.finishing.security_watermark) && (
              <div className="p-2 mt-1 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40">
                <input
                  type="text"
                  className="om-select w-full text-[11px] py-1"
                  value={recipe.finishing.security_watermark}
                  onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, security_watermark: e.target.value } }))}
                  placeholder={t('Contoh: HANYA UNTUK VERIFIKASI KPR', 'Example: FOR VERIFICATION ONLY')}
                />
              </div>
            )}

            {/* Opt-In Censor Box Controls */}
            {recipe.finishing.censor_enabled && (
              <div className="p-2.5 mt-1 rounded-xl bg-[var(--surface)] border border-rose-500/40 space-y-1.5 text-[10px]">
                <div className="opacity-80">{t(`Tarik kotak langsung di atas gambar preview (${recipe.finishing.censor_boxes.length} kotak).`, `Drag directly over the preview image (${recipe.finishing.censor_boxes.length} box).`)}</div>
                <div className="flex gap-1.5">
                  <select className="om-select flex-1 text-[11px] py-1" value={recipe.finishing.censor_mode} onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, censor_mode: e.target.value } }))}>
                    <option value="blur">{t('Blur Halus', 'Soft Blur')}</option>
                    <option value="pixelate">{t('Pixelate / Mosaik', 'Pixelate / Mosaic')}</option>
                    <option value="black">{t('Kotak Hitam Solid', 'Solid Black Box')}</option>
                  </select>
                  <button
                    onClick={() => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, censor_boxes: [] } }))}
                    className="px-2 rounded-lg border border-rose-500/40 text-rose-500 font-bold"
                  >
                    Reset
                  </button>
                </div>
                <label className="block">{t('Kekuatan Sensor', 'Censor Strength')}: <b>{recipe.finishing.censor_strength}</b>
                  <input type="range" min={9} max={61} step={2} className="w-full accent-rose-500" value={recipe.finishing.censor_strength} onChange={(e) => setRecipe((p) => ({ ...p, finishing: { ...p.finishing, censor_strength: Number(e.target.value) } }))} />
                </label>
              </div>
            )}
          </div>

          {/* Primary Apply button + live progress, elapsed timer, Cancel & RAM/GPU Guard */}
          <div className="space-y-2 mt-2">
            <div className="flex gap-2">
              <button
                onClick={() => handleApply()}
                disabled={busy || !activeFile}
                className="om-btn-primary relative overflow-hidden flex-1 py-3 rounded-xl flex items-center justify-center gap-2 text-sm disabled:opacity-80"
              >
                {busy && (
                  <span
                    className="absolute left-0 bottom-0 h-1 bg-black/35 transition-all duration-300"
                    style={{ width: `${Math.max(6, Math.min(100, progressPct || 6))}%` }}
                  />
                )}
                {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                <span>
                  {busy
                    ? `${progressPct || 0}% • ${elapsedSec}d • ${t('Memproses...', 'Processing...')}`
                    : t('TERAPKAN (APPLY)', 'APPLY PIPELINE')}
                </span>
              </button>
              {busy && activeJobId && (
                <button
                  onClick={handleCancelJob}
                  className="px-4 py-3 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold shrink-0"
                >
                  {t('Batal', 'Stop')}
                </button>
              )}
            </div>
            {busy && (
              <div className="space-y-1 p-2 rounded-xl bg-[var(--surface)] border border-[var(--accent)]/40">
                <div className="flex items-center justify-between text-[11px] font-semibold">
                  <span className="truncate om-accent-text">{progressMsg || t('Menjalankan worker aman...', 'Running safe worker...')}</span>
                  <span className="font-mono opacity-80 shrink-0 ml-2">{progressPct || 0}% • {elapsedSec}d</span>
                </div>
                <div className="w-full h-2 rounded-full bg-[var(--surface-elevated)] overflow-hidden border border-[var(--border)]">
                  <div
                    className="h-full bg-[var(--accent)] transition-all duration-300"
                    style={{ width: `${Math.max(5, Math.min(100, progressPct || 5))}%` }}
                  />
                </div>
              </div>
            )}
            {memInfo && (
              <div className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[10px]">
                <span className="flex items-center gap-1.5 opacity-80">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      memInfo.status === 'critical' ? 'bg-rose-500' : memInfo.status === 'tight' ? 'bg-amber-400' : 'bg-emerald-400'
                    }`}
                  />
                  {t('Guard RAM/GPU', 'RAM/GPU Guard')}: {(memInfo.ram_available_mb / 1024).toFixed(1)} GB {t('bebas', 'free')}
                  {memInfo.vram_available && memInfo.vram_budget_mb > 0 ? ` • VRAM ≤ ${(memInfo.vram_budget_mb / 1024).toFixed(1)} GB` : ' • CPU Aman'}
                </span>
                <button
                  onClick={handleUnloadRam}
                  disabled={busy}
                  className="px-1.5 py-0.5 rounded border border-[var(--border)] hover:border-[var(--accent)] font-semibold disabled:opacity-40"
                >
                  {t('Bebaskan RAM', 'Free RAM')}
                </button>
              </div>
            )}
          </div>

          {/* Quick Save Preset */}
          <div className="flex gap-2 pt-2 border-t border-[var(--border)]">
            <input
              type="text"
              placeholder={t('Simpan sebagai preset...', 'Save as preset...')}
              className="om-select flex-1 text-xs"
              value={presetName}
              onChange={(e) => setPresetName(e.target.value)}
            />
            <button onClick={handleSavePreset} className="px-3 py-1.5 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] text-xs font-semibold flex items-center gap-1">
              <Save className="w-3.5 h-3.5" /> Save
            </button>
          </div>
        </div>
      </div>

      {/* RIGHT: Canvas, Upload, Compare, Arena, Mockup & Download */}
      <div className="xl:col-span-8 space-y-4">
        {/* Dropzone / Active File Bar */}
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragOver(false)
            handleUploadFiles(e.dataTransfer.files)
          }}
          className={`om-card p-4 border-dashed border-2 transition ${dragOver ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border)]'}`}
        >
          <input ref={fileRef} type="file" accept="image/*" multiple className="hidden" onChange={(e) => handleUploadFiles(e.target.files)} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl flex items-center justify-center bg-[var(--accent-soft)] om-accent-text">
                <ImagePlus className="w-5 h-5" />
              </div>
              <div>
                <div className="font-bold text-sm">{activeFile ? activeFile.name : t('Tarik & lepas gambar di sini', 'Drag & drop image here')}</div>
                <div className="text-xs opacity-65">
                  {inspectInfo
                    ? `${inspectInfo.image_info?.width}×${inspectInfo.image_info?.height}px • ${t('Kategori', 'Category')}: ${inspectInfo.detection?.category}${inspectInfo.detection?.fake_checkerboard?.detected ? t(' • ⚠️ Kotak-Kotak Palsu Terdeteksi!', ' • ⚠️ Fake Checkerboard Detected!') : ''}`
                    : t('Mendukung PNG, JPG, WebP, BMP, TIFF — 100% diproses di komputer Anda', 'Supports PNG, JPG, WebP, BMP, TIFF — 100% local processing')}
                </div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {inspectInfo && (
                <button onClick={applySmartSuggestion} className="px-3.5 py-2 rounded-xl border border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text text-xs font-bold flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" /> {t('Pakai Saran', 'Use Suggestion')} ({inspectInfo.detection?.category})
                </button>
              )}
              <button onClick={() => fileRef.current?.click()} className="px-3.5 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] text-xs font-semibold flex items-center gap-1.5">
                <Upload className="w-3.5 h-3.5" /> {t('Pilih File', 'Choose File')}
              </button>
              {activeFile && (
                <button onClick={handleRunArena} disabled={busy} className="px-3.5 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] text-xs font-semibold flex items-center gap-1.5">
                  <Grid className="w-3.5 h-3.5" /> Arena 2×2
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Smart 1-Click White Logo / Sticker Banner */}
        {inspectInfo?.detection?.white_logo_detected && (
          <div className="om-card p-3 border border-[var(--accent)]/50 bg-[var(--accent-soft)] flex flex-wrap items-center justify-between gap-2 text-xs">
            <div>
              <div className="font-bold flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 om-accent-text" />
                {t('Terdeteksi Logo / Stiker dengan Latar Putih', 'White-Backed Logo / Sticker Detected')}
              </div>
              <div className="opacity-75 text-[11px]">
                {t('AI biasa sering menyisakan bingkai putih. Pilih sekali klik agar bersih total:', 'Standard AI often keeps thick white borders. Pick 1-click clean mode:')}
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                onClick={() => handleQuickWhiteMode('outer_and_gaps')}
                disabled={busy}
                className="px-3 py-1.5 rounded-lg border border-[var(--accent)] bg-[var(--surface-elevated)] font-bold text-[11px] hover:opacity-90"
              >
                {t('Hapus Putih Luar & Teks', 'Outer White & Text')}
              </button>
              <button
                onClick={() => handleQuickWhiteMode('all')}
                disabled={busy}
                className="om-btn-primary px-3 py-1.5 rounded-lg text-[11px]"
              >
                {t('Hapus Semua Putih (DTF)', 'Remove All White (DTF)')}
              </button>
            </div>
          </div>
        )}

        {/* AI Pro 1024px Upgrade Banner (only shown when only Lite 320px models are installed) */}
        {hasProModel === false && (
          <div className="om-card p-3 border border-amber-500/40 bg-amber-500/10 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div>
              <div className="font-bold text-amber-300">
                {t('Mode AI Lite (320px) aktif — Tingkatkan ke AI Pro 1024px', 'Lite AI (320px) active — Upgrade to Pro AI 1024px')}
              </div>
              <div className="opacity-75 text-[11px]">
                {t('Untuk potongan foto, produk & rambut setajam remove.bg (download 1×, offline selamanya, tetap anti-hang).', 'For sharp photo, product & hair cutouts (1-time download, stays offline & anti-hang).')}
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                onClick={() => handleDownloadProModel('isnet-general-use')}
                disabled={Boolean(downloadingPro)}
                className="px-2.5 py-1.5 rounded-lg border border-amber-400/60 bg-[var(--surface-elevated)] font-semibold text-[11px] flex items-center gap-1"
              >
                {downloadingPro === 'isnet-general-use' ? <Loader2 className="w-3 h-3 animate-spin" /> : <Download className="w-3 h-3" />}
                IS-Net (178 MB)
              </button>
              <button
                onClick={() => handleDownloadProModel('birefnet-general-lite')}
                disabled={Boolean(downloadingPro)}
                className="px-2.5 py-1.5 rounded-lg border border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text font-semibold text-[11px] flex items-center gap-1"
              >
                {downloadingPro === 'birefnet-general-lite' ? <Loader2 className="w-3 h-3 animate-spin" /> : <Download className="w-3 h-3" />}
                BiRefNet Lite (214 MB)
              </button>
            </div>
          </div>
        )}

        {/* Viewer Controls */}
        <div className="om-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-[var(--border)] bg-[var(--surface)]">
            <div className="flex flex-wrap items-center gap-1.5">
              {[
                { id: 'compare', label: 'Before / After' },
                { id: 'touchup', label: t('Sentuh Akhir (Wand / Lasso / Smart)', 'Touch-Up (Wand / Lasso / Smart)'), disabled: !afterPng },
                { id: 'vector', label: t('Vector Playground', 'Vector Playground'), disabled: !activeFile },
                { id: 'arena', label: 'Arena 2×2' },
                { id: 'mockup', label: 'Live Mockup' },
              ].map((tab) => (
                <button
                  key={tab.id}
                  disabled={Boolean((tab as any).disabled)}
                  onClick={() => setViewMode(tab.id as any)}
                  className={`px-3 py-1 rounded-lg text-xs font-semibold transition disabled:opacity-35 ${
                    viewMode === tab.id ? 'bg-[var(--accent-soft)] om-accent-text border border-[var(--accent)]' : 'opacity-70 hover:opacity-100'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {snapshots.length > 1 && (
              <div className="flex items-center gap-1">
                {snapshots.map((s) => (
                  <button
                    key={s.label}
                    onClick={() => {
                      setTouchupUrlOverride(null)
                      setResult(s.res)
                    }}
                    className={`px-2 py-1 rounded-lg text-[10px] font-mono font-bold border ${result?.run_id === s.res.run_id ? 'border-[var(--accent)] om-accent-text bg-[var(--accent-soft)]' : 'border-[var(--border)] opacity-70'}`}
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2 text-xs">
              {result && whiteHaloPct >= 18 && (
                <button
                  onClick={handleCleanHalo}
                  disabled={busy}
                  className="px-2.5 py-1 rounded-lg border border-amber-400/60 bg-amber-500/15 text-amber-300 font-bold text-[11px] flex items-center gap-1"
                  title={t('Klik untuk mengikis sisa halo/tepi putih otomatis', 'Click to auto-clean remaining white edge halo')}
                >
                  <Sparkles className="w-3 h-3" /> {t(`Halo Putih ${whiteHaloPct}% • Bersihkan`, `White Halo ${whiteHaloPct}% • Clean`)}
                </button>
              )}
              <div className="flex items-center gap-1 border border-[var(--border)] rounded-lg px-1.5 py-1">
                {PREVIEW_BGS.map((b) => (
                  <button
                    key={b.id}
                    title={lang === 'id' ? b.labelId : b.labelEn}
                    onClick={() => setPreviewBg(b.id)}
                    className={`w-4 h-4 rounded-sm border ${b.cls || ''} ${previewBg === b.id ? 'ring-2 ring-[var(--accent)]' : 'border-slate-400/50'}`}
                    style={b.style}
                  />
                ))}
              </div>
              <button onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))))} className="p-1.5 rounded-lg border border-[var(--border)] hover:border-[var(--accent)]" title="Zoom Out">
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="font-mono w-11 text-center">{Math.round(zoom * 100)}%</span>
              <button onClick={() => setZoom((z) => Math.min(8, Number((z + 0.5).toFixed(2))))} className="p-1.5 rounded-lg border border-[var(--border)] hover:border-[var(--accent)]" title="Zoom In (hingga 800%)">
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              {result?.heatmap_url && (
                <button
                  onClick={() => setShowHeatmap((s) => !s)}
                  className={`px-2.5 py-1 rounded-lg border text-xs font-semibold flex items-center gap-1 ${showHeatmap ? 'border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text' : 'border-[var(--border)]'}`}
                >
                  <Eye className="w-3.5 h-3.5" /> Heatmap QA
                </button>
              )}
            </div>
          </div>

          {/* Stage */}
          <div className={`relative min-h-[380px] flex items-center justify-center overflow-auto p-4 ${activeBgObj.cls || ''}`} style={activeBgObj.style}>
            {busy && (
              <div className="absolute inset-0 z-30 flex items-center justify-center bg-slate-950/65 backdrop-blur-sm p-4">
                <div className="w-full max-w-sm rounded-2xl bg-[var(--surface-elevated)] border border-[var(--accent)]/60 p-5 shadow-2xl space-y-3 text-center">
                  <div className="flex items-center justify-center gap-2 om-accent-text font-bold text-sm">
                    <Loader2 className="w-5 h-5 animate-spin" />
                    <span>{t('Memproses Aman (Anti-Hang)', 'Safe Processing (Anti-Hang)')}</span>
                  </div>
                  <div className="text-xs opacity-85 min-h-[1.25rem]">
                    {progressMsg || t('Menyiapkan worker terisolasi...', 'Preparing isolated worker...')}
                  </div>
                  <div className="w-full h-2.5 rounded-full bg-[var(--surface)] overflow-hidden border border-[var(--border)]">
                    <div
                      className="h-full bg-[var(--accent)] transition-all duration-300"
                      style={{ width: `${Math.max(5, Math.min(100, progressPct || 5))}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-[11px] opacity-75 font-mono">
                    <span>{progressPct || 0}%</span>
                    <span>{t('Waktu', 'Elapsed')}: {elapsedSec}s</span>
                    <span>{t('RAM/GPU Guard', 'Memory Guard')}</span>
                  </div>
                  {activeJobId && (
                    <button
                      onClick={handleCancelJob}
                      className="px-4 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold"
                    >
                      {t('Batalkan Proses', 'Cancel Job')}
                    </button>
                  )}
                </div>
              </div>
            )}
            {!activeFile && (
              <div className="text-center max-w-sm p-6 rounded-2xl bg-[var(--surface-elevated)]/90 border border-[var(--border)]">
                <div className="text-base font-bold mb-1">{t('Siap Mengolah Gambar?', 'Ready to Process?')}</div>
                <p className="text-xs opacity-70 mb-4">
                  {t(
                    'Upload gambar di atas, pilih pengaturan lewat Dropdown & Checkbox, lalu klik TERAPKAN.',
                    'Upload an image above, pick options with Dropdown & Checkboxes, then click APPLY.'
                  )}
                </p>
                <button onClick={() => fileRef.current?.click()} className="om-btn-primary px-5 py-2.5 rounded-xl text-xs">
                  {t('Upload Gambar Pertama', 'Upload First Image')}
                </button>
              </div>
            )}

            {activeFile && viewMode === 'vector' && (
              <VectorPlayground
                lang={lang}
                sourceRelPath={afterPng ? afterPng.rel_path : activeFile.rel_path}
                sourceScope={afterPng ? 'output' : activeFile.scope}
                rasterUrl={afterUrl || origUrl}
                bgClass={activeBgObj.cls}
                bgStyle={activeBgObj.style}
                notify={notify}
              />
            )}

            {activeFile && viewMode === 'touchup' && afterPng && (
              <TouchupCanvas
                lang={lang}
                origUrl={origUrl}
                afterUrl={afterUrl}
                outputRelPath={afterPng.rel_path}
                bgClass={activeBgObj.cls}
                bgStyle={activeBgObj.style}
                onClose={() => setViewMode('compare')}
                onSaved={(freshUrl) => {
                  setTouchupUrlOverride(freshUrl)
                  setViewMode('compare')
                }}
                notify={notify}
              />
            )}

            {activeFile && viewMode === 'compare' && (
              <div
                onPointerDown={onCensorPointerDown}
                onPointerUp={onCensorPointerUp}
                className={`relative select-none ${recipe.finishing.censor_enabled ? 'cursor-crosshair' : ''}`}
                style={{ transform: `scale(${zoom})`, transformOrigin: 'center center' }}
              >
                <img ref={stageImgRef} src={origUrl} alt="Original" className="max-h-[420px] rounded-md block pointer-events-none" />
                {afterUrl && (
                  <>
                    <div
                      className="absolute inset-0 overflow-hidden"
                      style={{ clipPath: `inset(0 0 0 ${splitPct}%)` }}
                    >
                      <img src={afterUrl} alt="After" className={`max-h-[420px] w-full h-full object-contain block pointer-events-none ${activeBgObj.cls || ''}`} style={activeBgObj.style} />
                      {showHeatmap && result?.heatmap_url && (
                        <img src={result.heatmap_url} alt="QA Heatmap" className="absolute inset-0 w-full h-full object-contain pointer-events-none" />
                      )}
                    </div>
                    <div className="absolute top-0 bottom-0 w-0.5 bg-[var(--accent)] shadow-[0_0_12px_var(--accent-glow)] pointer-events-none" style={{ left: `${splitPct}%` }} />
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={splitPct}
                      onChange={(e) => setSplitPct(Number(e.target.value))}
                      className="absolute bottom-3 left-1/2 -translate-x-1/2 w-2/3 accent-[var(--accent)] cursor-ew-resize"
                    />
                  </>
                )}
                {recipe.finishing.censor_enabled &&
                  recipe.finishing.censor_boxes.map((b, idx) => (
                    <div
                      key={idx}
                      className="absolute border-2 border-rose-500 bg-rose-500/20 pointer-events-none"
                      style={{ left: `${b.x * 100}%`, top: `${b.y * 100}%`, width: `${b.w * 100}%`, height: `${b.h * 100}%` }}
                    />
                  ))}
              </div>
            )}

            {activeFile && viewMode === 'arena' && (
              <div className="grid grid-cols-2 gap-3 w-full max-w-2xl">
                {arenaCards.length === 0 ? (
                  <div className="col-span-2 text-center p-8 rounded-xl bg-[var(--surface-elevated)]/90 border border-[var(--border)] text-xs">
                    {t('Klik tombol ', 'Click ')}<b>Arena 2×2</b>{t(' di atas untuk membandingkan model cutout secara berdampingan.', ' above to compare cutout models side by side.')}
                  </div>
                ) : (
                  arenaCards.map((c) => (
                    <div key={c.label} className="om-card p-2.5">
                      <div className="checker-bg rounded-lg h-40 flex items-center justify-center overflow-hidden mb-2">
                        <img src={c.thumb_after} alt={c.label} className="max-h-full max-w-full object-contain" />
                      </div>
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold">{c.label}</span>
                        <span className="font-mono om-accent-text">QA {c.qa_score}</span>
                      </div>
                      <div className="text-[11px] opacity-65">{c.engine_used} • {c.duration_ms} ms</div>
                    </div>
                  ))
                )}
              </div>
            )}

            {activeFile && viewMode === 'mockup' && (
              <div className="w-full max-w-xl space-y-3">
                <div className="flex gap-2 justify-center">
                  {[
                    { id: 'shirt-black', label: t('Kaos Hitam', 'Black Shirt') },
                    { id: 'shirt-white', label: t('Kaos Putih', 'White Shirt') },
                    { id: 'sticker', label: t('Stiker Glossy', 'Glossy Sticker') },
                    { id: 'navbar', label: t('Navbar Logo', 'Logo Navbar') },
                  ].map((m) => (
                    <button
                      key={m.id}
                      onClick={() => setMockupBg(m.id as any)}
                      className={`px-3 py-1 rounded-lg text-xs font-semibold border ${mockupBg === m.id ? 'border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text' : 'border-[var(--border)] bg-[var(--surface-elevated)]'}`}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
                <div
                  className={`rounded-2xl h-64 flex items-center justify-center border border-[var(--border)] p-8 ${
                    mockupBg === 'shirt-black' ? 'bg-zinc-950' : mockupBg === 'shirt-white' ? 'bg-zinc-100' : mockupBg === 'sticker' ? 'bg-gradient-to-br from-slate-700 to-slate-900' : 'bg-slate-950'
                  }`}
                >
                  {afterUrl || origUrl ? (
                    <img
                      src={afterUrl || origUrl}
                      alt="Mockup"
                      className={
                        mockupBg === 'navbar'
                          ? 'h-12 object-contain'
                          : mockupBg === 'sticker'
                          ? 'max-h-44 drop-shadow-[0_12px_20px_rgba(0,0,0,0.55)]'
                          : 'max-h-48 object-contain'
                      }
                    />
                  ) : null}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* QA Score & Warnings */}
        {result && (
          <div className="om-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-xl flex items-center justify-center font-extrabold text-lg bg-[var(--accent-soft)] om-accent-text border border-[var(--accent)]">
                  {result.qa.score}
                </div>
                <div>
                  <div className="font-bold text-sm flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 om-accent-text" />
                    Auto-QA Grade {result.qa.grade} • {result.duration_ms} ms
                  </div>
                  <div className="text-xs opacity-70">
                    {result.steps_applied.join(' → ') || 'Selesai'}
                  </div>
                </div>
              </div>
              <div className="text-xs font-mono opacity-75">
                {formatBytes(result.size_before)} → {formatBytes(result.size_after)}
              </div>
            </div>
            {result.qa.warnings.length > 0 && (
              <ul className="text-xs space-y-1 p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300">
                {result.qa.warnings.map((w, i) => (
                  <li key={i}>• {w}</li>
                ))}
              </ul>
            )}

            {/* SVG Recolor quick editor if vector was generated */}
            {svgOut && svgOut.colors && svgOut.colors.length > 0 && (
              <div className="pt-2 border-t border-[var(--border)] flex flex-wrap items-center gap-3 text-xs">
                <span className="font-bold flex items-center gap-1.5">
                  <Palette className="w-3.5 h-3.5 om-accent-text" /> Recolor SVG:
                </span>
                {svgOut.colors.slice(0, 6).map((hx) => (
                  <label key={hx} className="inline-flex items-center gap-1 border border-[var(--border)] rounded-lg px-1.5 py-0.5">
                    <input
                      type="color"
                      value={svgRecolorMap[hx] || hx}
                      onChange={(e) => setSvgRecolorMap((m) => ({ ...m, [hx]: e.target.value }))}
                      className="w-5 h-5 cursor-pointer bg-transparent border-0"
                    />
                    <span className="font-mono text-[10px]">{svgRecolorMap[hx] || hx}</span>
                  </label>
                ))}
                <button onClick={handleRecolorApply} className="px-2.5 py-1 rounded-lg border border-[var(--accent)] om-accent-text font-semibold">
                  {t('Simpan SVG Baru', 'Save New SVG')}
                </button>
              </div>
            )}
          </div>
        )}

        {/* Download Checkbox Bar */}
        <div className="om-card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-bold text-sm flex items-center gap-2">
              <Download className="w-4 h-4 om-accent-text" />
              {t('3. Centang Format Download', '3. Check Download Formats')}
            </h3>
            <div className="flex items-center gap-2 text-[11px]">
              <label className="flex items-center gap-1.5 opacity-85">
                <span className="font-semibold">Target JPG:</span>
                <select
                  className="om-select py-1 text-[11px]"
                  value={recipe.export.target_kb}
                  onChange={(e) => setRecipe((p) => ({ ...p, export: { ...p.export, target_kb: Number(e.target.value) } }))}
                >
                  <option value={0}>{t('Kualitas Maks', 'Max Quality')}</option>
                  <option value={100}>&lt; 100 KB</option>
                  <option value={200}>{t('< 200 KB (CPNS)', '< 200 KB (ID Form)')}</option>
                  <option value={500}>&lt; 500 KB</option>
                  <option value={1024}>&lt; 1 MB</option>
                  <option value={2048}>&lt; 2 MB</option>
                </select>
              </label>
              <span className="opacity-65 hidden sm:inline">
                {recipe.export.formats.length > 1 ? t('Auto-ZIP', 'Auto-ZIP') : t('Tunggal', 'Single')}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2 text-xs">
            {EXPORT_FORMATS.map((fmt) => {
              const checked = recipe.export.formats.includes(fmt.id)
              return (
                <label
                  key={fmt.id}
                  className={`flex items-center gap-2 px-2.5 py-2 rounded-xl border cursor-pointer transition ${
                    checked ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border)] hover:border-[var(--accent)]/50'
                  }`}
                >
                  <input type="checkbox" className="om-checkbox" checked={checked} onChange={() => toggleFormat(fmt.id)} />
                  <span className="font-medium truncate">{lang === 'id' ? fmt.labelId : fmt.labelEn}</span>
                </label>
              )
            })}
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            <button onClick={handleDownloadSelected} disabled={!result} className="om-btn-primary px-5 py-2.5 rounded-xl text-xs flex items-center gap-2">
              <Download className="w-4 h-4" />
              {t('DOWNLOAD HASIL', 'DOWNLOAD RESULT')}
            </button>
            <button onClick={handleCopyPng} disabled={!result} className="px-4 py-2.5 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] text-xs font-semibold flex items-center gap-1.5 disabled:opacity-40">
              <Copy className="w-3.5 h-3.5" /> Copy PNG (Ctrl+V)
            </button>
            {result?.outputs.map((o) => (
              <a
                key={o.rel_path}
                href={api.rawUrl('output', o.rel_path, true)}
                className="px-3 py-2 rounded-xl border border-[var(--border)] hover:border-[var(--accent)] text-[11px] font-mono inline-flex items-center gap-1"
              >
                <Check className="w-3 h-3 om-accent-text" /> {o.format.toUpperCase()} ({formatBytes(o.size_bytes)})
              </a>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
