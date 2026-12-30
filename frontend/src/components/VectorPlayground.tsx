import React, { useEffect, useRef, useState } from 'react'
import { Download, Eye, EyeOff, Loader2, RefreshCw, RotateCcw, Save, Sliders, Sparkles, ZoomIn, ZoomOut } from 'lucide-react'
import { api } from '../api'
import { formatBytes } from '../types'

interface Props {
  lang: 'id' | 'en'
  sourceRelPath: string
  sourceScope: 'input' | 'output'
  rasterUrl: string
  bgClass?: string
  bgStyle?: React.CSSProperties
  notify: (msg: string, type?: 'ok' | 'err') => void
}

interface VectorParams {
  engine: 'vtracer' | 'potrace'
  preset: 'geometric_logo' | 'logo_flat' | 'illustration' | 'high_detail' | 'bw_sketch'
  hierarchical: 'stacked' | 'cutout'
  curve_mode: 'spline' | 'polygon'
  n_colors: number
  color_precision: number
  layer_difference: number
  corner_threshold: number
  despeckle_px: number
  sharp_typography: boolean
  edge_snap: boolean
  geometric_snap: boolean
  supersample_2x: boolean
  group_by_color: boolean
  seam_seal: boolean
  tight_crop: boolean
  line_art: boolean
}

const PRESETS: Record<string, Partial<VectorParams>> = {
  geometric_logo: {
    engine: 'vtracer',
    preset: 'geometric_logo',
    hierarchical: 'stacked',
    curve_mode: 'spline',
    n_colors: 6,
    color_precision: 6,
    layer_difference: 28,
    corner_threshold: 45,
    despeckle_px: 8,
    sharp_typography: true,
    edge_snap: true,
    geometric_snap: true,
    supersample_2x: true,
    group_by_color: true,
    seam_seal: false,
    tight_crop: true,
    line_art: false,
  },
  logo_flat: {
    engine: 'vtracer',
    preset: 'logo_flat',
    hierarchical: 'stacked',
    curve_mode: 'spline',
    n_colors: 8,
    color_precision: 6,
    layer_difference: 24,
    corner_threshold: 55,
    despeckle_px: 8,
    sharp_typography: true,
    edge_snap: true,
    geometric_snap: true,
    supersample_2x: true,
    group_by_color: true,
    seam_seal: false,
    tight_crop: true,
    line_art: false,
  },
  illustration: {
    engine: 'vtracer',
    preset: 'illustration',
    hierarchical: 'stacked',
    curve_mode: 'spline',
    n_colors: 16,
    color_precision: 7,
    layer_difference: 16,
    corner_threshold: 60,
    despeckle_px: 6,
    sharp_typography: true,
    edge_snap: true,
    geometric_snap: true,
    supersample_2x: true,
    group_by_color: true,
    seam_seal: false,
    tight_crop: true,
    line_art: false,
  },
  high_detail: {
    engine: 'vtracer',
    preset: 'high_detail',
    hierarchical: 'stacked',
    curve_mode: 'spline',
    n_colors: 0,
    color_precision: 8,
    layer_difference: 10,
    corner_threshold: 60,
    despeckle_px: 4,
    sharp_typography: false,
    edge_snap: false,
    geometric_snap: false,
    supersample_2x: false,
    group_by_color: true,
    seam_seal: false,
    tight_crop: true,
    line_art: false,
  },
  bw_sketch: {
    engine: 'potrace',
    preset: 'bw_sketch',
    hierarchical: 'cutout',
    curve_mode: 'spline',
    n_colors: 2,
    color_precision: 4,
    layer_difference: 32,
    corner_threshold: 50,
    despeckle_px: 8,
    sharp_typography: true,
    edge_snap: true,
    geometric_snap: true,
    supersample_2x: false,
    group_by_color: true,
    seam_seal: false,
    tight_crop: true,
    line_art: false,
  },
}

/**
 * Live Vector Playground (inspired by twlite/vectorizer-playground):
 * - Real-time parameter tuning with debounced AbortController (never queues heavy jobs on potato PCs)
 * - LAB Edge Snap toggle (removes JPEG anti-aliased color halos before VTracer)
 * - Side-by-side / SVG-only / Raster-only viewer with Zoom & live path/node/KB metrics
 */
export const VectorPlayground: React.FC<Props> = ({
  lang,
  sourceRelPath,
  sourceScope,
  rasterUrl,
  bgClass = 'checker-bg',
  bgStyle,
  notify,
}) => {
  const [params, setParams] = useState<VectorParams>(PRESETS.geometric_logo as VectorParams)
  const [svgText, setSvgText] = useState<string>('')
  const [svgUrl, setSvgUrl] = useState<string>('')
  const [metrics, setMetrics] = useState<{
    path_count: number
    node_count: number
    size_bytes: number
    duration_ms: number
    backdrop_stripped?: boolean
    supersampled_2x?: boolean
    lines_flattened?: number
    corners_sharpened?: number
    axes_snapped?: number
    circles_fitted?: number
    color_groups?: number
  } | null>(null)
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [view, setView] = useState<'split' | 'svg' | 'raster'>('split')
  const [wireframe, setWireframe] = useState(false)
  const [zoom, setZoom] = useState(1)
  const [palette, setPalette] = useState<{ color: string; count: number }[]>([])
  const [hiddenColors, setHiddenColors] = useState<Record<string, boolean>>({})
  const [colorMap, setColorMap] = useState<Record<string, string>>({})

  const abortRef = useRef<AbortController | null>(null)
  const debounceRef = useRef<number | null>(null)

  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)

  const runPreview = (p: VectorParams) => {
    if (abortRef.current) abortRef.current.abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setLoading(true)

    api
      .vectorPreview(
        {
          rel_path: sourceRelPath,
          scope: sourceScope,
          engine: p.engine,
          preset: p.preset,
          hierarchical: p.hierarchical,
          curve_mode: p.curve_mode,
          n_colors: p.n_colors > 0 ? p.n_colors : null,
          color_precision: p.color_precision,
          layer_difference: p.layer_difference,
          corner_threshold: p.corner_threshold,
          despeckle_px: p.despeckle_px,
          sharp_typography: p.sharp_typography,
          edge_snap: p.edge_snap,
          geometric_snap: p.geometric_snap,
          supersample_2x: p.supersample_2x,
          group_by_color: p.group_by_color,
          seam_seal: p.seam_seal,
          tight_crop: p.tight_crop,
          line_art: p.line_art,
        },
        ctrl.signal
      )
      .then((res) => {
        if (ctrl.signal.aborted) return
        setSvgText(res.svg)
        setPalette(res.palette || [])
        setHiddenColors({})
        setColorMap({})
        setMetrics({
          path_count: res.path_count,
          node_count: res.node_count,
          size_bytes: res.size_bytes,
          duration_ms: res.duration_ms,
          backdrop_stripped: res.backdrop_stripped,
          supersampled_2x: res.supersampled_2x,
          lines_flattened: res.lines_flattened,
          corners_sharpened: res.corners_sharpened,
          axes_snapped: res.axes_snapped,
          circles_fitted: res.circles_fitted,
          color_groups: res.color_groups,
        })
      })
      .catch((err: any) => {
        if (err?.name === 'AbortError') return
        notify(err?.message || t('Gagal menjalankan Vector Playground.', 'Vector Playground failed.'), 'err')
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false)
      })
  }

  // Apply instant client-side palette hide/recolor without re-tracing on backend (0ms, 0 RAM spike)
  const getExportSvg = (): string => {
    if (!svgText) return ''
    const hasEdits = Object.values(hiddenColors).some(Boolean) || Object.keys(colorMap).length > 0
    if (!hasEdits) return svgText
    try {
      const parser = new DOMParser()
      const doc = parser.parseFromString(svgText, 'image/svg+xml')
      const paths = Array.from(doc.querySelectorAll('path'))
      for (const el of paths) {
        const fill = (el.getAttribute('fill') || '').trim().toLowerCase()
        if (fill && hiddenColors[fill]) {
          el.remove()
          continue
        }
        if (fill && colorMap[fill]) {
          el.setAttribute('fill', colorMap[fill])
          if (el.getAttribute('stroke') && el.getAttribute('stroke')?.toLowerCase() === fill) {
            el.setAttribute('stroke', colorMap[fill])
          }
        }
      }
      return new XMLSerializer().serializeToString(doc.documentElement)
    } catch {
      return svgText
    }
  }

  // Create safe ObjectURL for SVG preview (supports live Palette edits + Outline/Wireframe inspection mode)
  useEffect(() => {
    const edited = getExportSvg()
    if (!edited) {
      setSvgUrl('')
      return
    }
    const previewSvg = wireframe
      ? edited.replace(
          /(<svg[^>]*>)/i,
          '$1<style>path{fill:none !important;stroke:#00f5a0 !important;stroke-width:0.9 !important;vector-effect:non-scaling-stroke !important;}</style>'
        )
      : edited
    const blob = new Blob([previewSvg], { type: 'image/svg+xml;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    setSvgUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [svgText, hiddenColors, colorMap, wireframe])

  // Debounced auto-preview when parameters or source file change
  useEffect(() => {
    if (!sourceRelPath) return
    if (debounceRef.current) window.clearTimeout(debounceRef.current)
    debounceRef.current = window.setTimeout(() => {
      runPreview(params)
    }, 320)
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current)
    }
  }, [sourceRelPath, sourceScope, params])

  useEffect(() => {
    return () => {
      if (abortRef.current) abortRef.current.abort()
    }
  }, [])

  const applyPreset = (key: keyof typeof PRESETS) => {
    setParams((prev) => ({ ...prev, ...(PRESETS[key] as VectorParams) }))
  }

  const handleDownloadSvg = () => {
    const finalSvg = getExportSvg()
    if (!finalSvg) return
    const blob = new Blob([finalSvg], { type: 'image/svg+xml;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `onlymage_vector_${params.preset}.svg`
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleSaveOutput = async () => {
    const finalSvg = getExportSvg()
    if (!finalSvg) return
    setSaving(true)
    try {
      const res = await api.vectorSave(sourceRelPath, finalSvg, sourceScope)
      notify(t(`SVG tersimpan: ${res.filename} (${formatBytes(res.size_bytes)})`, `SVG saved: ${res.filename}`))
    } catch (e: any) {
      notify(e.message || 'Gagal menyimpan SVG', 'err')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="w-full space-y-3">
      {/* Top Controls & Presets */}
      <div className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-[var(--surface-elevated)] border border-[var(--accent)]/40 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-bold om-accent-text flex items-center gap-1 mr-1">
            <Sliders className="w-3.5 h-3.5" /> Playground:
          </span>
          {[
            { id: 'geometric_logo', label: t('Geometric CAD', 'Geometric CAD') },
            { id: 'logo_flat', label: t('Logo Flat Tajam', 'Crisp Flat Logo') },
            { id: 'illustration', label: t('Ilustrasi', 'Illustration') },
            { id: 'high_detail', label: t('Detail Tinggi', 'High Detail') },
            { id: 'bw_sketch', label: t('Mono / Plotter', 'Mono / Plotter') },
          ].map((p) => (
            <button
              key={p.id}
              onClick={() => applyPreset(p.id as keyof typeof PRESETS)}
              className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition ${
                params.preset === p.id ? 'border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text' : 'border-[var(--border)] opacity-80 hover:opacity-100'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <div className="flex rounded-lg border border-[var(--border)] overflow-hidden text-[11px]">
            {(['split', 'svg', 'raster'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setView(m)}
                className={`px-2 py-1 font-semibold ${view === m ? 'bg-[var(--accent-soft)] om-accent-text' : 'opacity-70'}`}
              >
                {m === 'split' ? t('Banding', 'Side-by-Side') : m === 'svg' ? 'SVG' : 'Raster'}
              </button>
            ))}
          </div>
          <button
            onClick={() => setWireframe((w) => !w)}
            className={`px-2 py-1 rounded-lg border text-[11px] font-semibold transition ${
              wireframe ? 'border-emerald-400 bg-emerald-500/20 text-emerald-300' : 'border-[var(--border)] opacity-75 hover:opacity-100'
            }`}
            title={t('Mode Outline / Wireframe (Inspeksi Kurva CAD)', 'Outline / Wireframe Mode (Inspect CAD Curves)')}
          >
            Wireframe
          </button>
          <div className="flex items-center gap-1 border border-[var(--border)] rounded-lg px-1 py-0.5">
            <button onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))))} className="p-0.5">
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <span className="font-mono text-[10px] w-9 text-center">{Math.round(zoom * 100)}%</span>
            <button onClick={() => setZoom((z) => Math.min(5, Number((z + 0.5).toFixed(2))))} className="p-0.5">
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
          </div>
          <button
            onClick={() => runPreview(params)}
            disabled={loading}
            className="px-2 py-1 rounded-lg border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1 text-[11px]"
            title="Refresh"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={handleDownloadSvg}
            disabled={!svgText || loading}
            className="px-2.5 py-1 rounded-lg border border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text font-semibold flex items-center gap-1 text-[11px] disabled:opacity-40"
          >
            <Download className="w-3.5 h-3.5" /> SVG
          </button>
          <button
            onClick={handleSaveOutput}
            disabled={!svgText || loading || saving}
            className="om-btn-primary px-3 py-1 rounded-lg text-[11px] flex items-center gap-1 disabled:opacity-40"
          >
            <Save className="w-3.5 h-3.5" /> {saving ? '...' : t('Simpan', 'Save')}
          </button>
        </div>
      </div>

      {/* Interactive Slider Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[11px]">
        <label className="space-y-1">
          <div className="flex justify-between">
            <span className="opacity-75">{t('Jumlah Warna (LAB)', 'LAB Colors')}</span>
            <b>{params.n_colors === 0 ? 'Auto' : params.n_colors}</b>
          </div>
          <input
            type="range"
            min={0}
            max={24}
            value={params.n_colors}
            onChange={(e) => setParams((p) => ({ ...p, n_colors: Number(e.target.value) }))}
            className="w-full accent-[var(--accent)]"
          />
        </label>

        <label className="space-y-1">
          <div className="flex justify-between">
            <span className="opacity-75">{t('Presisi Warna', 'Color Precision')}</span>
            <b>{params.color_precision}</b>
          </div>
          <input
            type="range"
            min={2}
            max={8}
            value={params.color_precision}
            onChange={(e) => setParams((p) => ({ ...p, color_precision: Number(e.target.value) }))}
            className="w-full accent-[var(--accent)]"
          />
        </label>

        <label className="space-y-1">
          <div className="flex justify-between">
            <span className="opacity-75">{t('Ketajaman Sudut', 'Corner Threshold')}</span>
            <b>{params.corner_threshold}°</b>
          </div>
          <input
            type="range"
            min={20}
            max={110}
            value={params.corner_threshold}
            onChange={(e) => setParams((p) => ({ ...p, corner_threshold: Number(e.target.value) }))}
            className="w-full accent-[var(--accent)]"
          />
        </label>

        <label className="space-y-1">
          <div className="flex justify-between">
            <span className="opacity-75">{t('Buang Bintik', 'Despeckle')}</span>
            <b>{params.despeckle_px}px</b>
          </div>
          <input
            type="range"
            min={0}
            max={32}
            value={params.despeckle_px}
            onChange={(e) => setParams((p) => ({ ...p, despeckle_px: Number(e.target.value) }))}
            className="w-full accent-[var(--accent)]"
          />
        </label>

        <label className="space-y-1">
          <div className="flex justify-between">
            <span className="opacity-75">{t('Beda Layer', 'Layer Diff')}</span>
            <b>{params.layer_difference}</b>
          </div>
          <input
            type="range"
            min={4}
            max={64}
            value={params.layer_difference}
            onChange={(e) => setParams((p) => ({ ...p, layer_difference: Number(e.target.value) }))}
            className="w-full accent-[var(--accent)]"
          />
        </label>

        <label className="space-y-1">
          <span className="opacity-75 block">{t('Layer SVG', 'Hierarchy')}</span>
          <select
            className="om-select w-full py-1 text-[11px]"
            value={params.hierarchical}
            onChange={(e) => setParams((p) => ({ ...p, hierarchical: e.target.value as 'stacked' | 'cutout' }))}
          >
            <option value="stacked">Stacked (Anti-Celah)</option>
            <option value="cutout">Cutout (Plotter)</option>
          </select>
        </label>

        <label className="space-y-1">
          <span className="opacity-75 block">{t('Mode Kurva', 'Curve Mode')}</span>
          <select
            className="om-select w-full py-1 text-[11px]"
            value={params.curve_mode}
            onChange={(e) => setParams((p) => ({ ...p, curve_mode: e.target.value as 'spline' | 'polygon' }))}
          >
            <option value="spline">Spline (Halus)</option>
            <option value="polygon">Polygon (Lurus)</option>
          </select>
        </label>

        <div className="flex flex-col justify-center gap-1.5">
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={params.edge_snap}
              onChange={(e) => setParams((p) => ({ ...p, edge_snap: e.target.checked }))}
              className="accent-[var(--accent)]"
            />
            <span className="font-semibold flex items-center gap-1">
              <Sparkles className="w-3 h-3 om-accent-text" /> Edge Snap LAB
            </span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={params.geometric_snap}
              onChange={(e) => setParams((p) => ({ ...p, geometric_snap: e.target.checked }))}
              className="accent-[var(--accent)]"
            />
            <span className="font-semibold text-emerald-400">{t('CAD Snap (Sudut/Lingkaran)', 'CAD Geometry Snap')}</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={params.supersample_2x}
              onChange={(e) => setParams((p) => ({ ...p, supersample_2x: e.target.checked }))}
              className="accent-[var(--accent)]"
            />
            <span>{t('2× Sub-Pixel Lock', '2× Sub-Pixel Lock')}</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={params.group_by_color}
              onChange={(e) => setParams((p) => ({ ...p, group_by_color: e.target.checked }))}
              className="accent-[var(--accent)]"
            />
            <span>{t('Group Layer Warna', 'Group Color Layers')}</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={params.tight_crop}
              onChange={(e) => setParams((p) => ({ ...p, tight_crop: e.target.checked }))}
              className="accent-[var(--accent)]"
            />
            <span>{t('Crop Ketat (ViewBox)', 'Tight ViewBox Crop')}</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={params.seam_seal}
              onChange={(e) => setParams((p) => ({ ...p, seam_seal: e.target.checked }))}
              className="accent-[var(--accent)]"
            />
            <span>{t('Anti-Celah (Seam Seal)', 'Anti-Gap Seam Seal')}</span>
          </label>
        </div>
      </div>

      {/* Live Metrics Bar */}
      {metrics && (
        <div className="flex flex-wrap items-center gap-3 px-3 py-1.5 rounded-lg bg-[var(--surface-elevated)] border border-[var(--border)] text-[11px] font-mono">
          <span>Paths: <b>{metrics.path_count}</b></span>
          <span>Nodes: <b>{metrics.node_count}</b></span>
          <span>Size: <b>{formatBytes(metrics.size_bytes)}</b></span>
          <span>Time: <b>{metrics.duration_ms}ms</b></span>
          {metrics.supersampled_2x && (
            <span className="text-sky-400 font-sans font-semibold">⚡ 2× Sub-Pixel</span>
          )}
          {((metrics.corners_sharpened || 0) > 0 || (metrics.lines_flattened || 0) > 0 || (metrics.circles_fitted || 0) > 0) && (
            <span className="text-emerald-400 font-sans font-semibold">
              ◆ CAD: {metrics.corners_sharpened || 0} sudut · {metrics.lines_flattened || 0} garis · {metrics.circles_fitted || 0} lingkaran
            </span>
          )}
          {(metrics.color_groups || 0) > 0 && (
            <span className="text-amber-300 font-sans">{metrics.color_groups} layer warna</span>
          )}
          {metrics.backdrop_stripped && (
            <span className="text-emerald-400 font-sans font-semibold">✓ Backdrop putih dibersihkan</span>
          )}
        </div>
      )}

      {/* Interactive Palette Bar (Click color to recolor live, click eye to hide/delete color layer) */}
      {palette.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 px-3 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[11px]">
          <span className="font-semibold opacity-75 mr-1">{t('Palet SVG:', 'SVG Palette:')}</span>
          {palette.slice(0, 16).map((sw) => {
            const isHidden = !!hiddenColors[sw.color]
            const activeCol = colorMap[sw.color] || sw.color
            return (
              <div
                key={sw.color}
                className={`flex items-center gap-1 px-1.5 py-0.5 rounded-md border text-[10px] font-mono ${
                  isHidden ? 'border-red-500/50 opacity-45 line-through' : 'border-[var(--border)] bg-[var(--surface-elevated)]'
                }`}
              >
                <input
                  type="color"
                  value={/^#[0-9a-f]{6}$/i.test(activeCol) ? activeCol : '#000000'}
                  onChange={(e) => setColorMap((m) => ({ ...m, [sw.color]: e.target.value }))}
                  className="w-3.5 h-3.5 rounded cursor-pointer border-0 bg-transparent p-0"
                  title={t('Klik untuk ganti warna layer ini', 'Click to recolor this layer')}
                />
                <span>{activeCol}</span>
                <span className="opacity-55">({sw.count})</span>
                <button
                  onClick={() => setHiddenColors((h) => ({ ...h, [sw.color]: !h[sw.color] }))}
                  className="ml-0.5 opacity-70 hover:opacity-100"
                  title={isHidden ? t('Tampilkan warna ini', 'Show color') : t('Sembunyikan/hapus warna ini', 'Hide/delete color')}
                >
                  {isHidden ? <EyeOff className="w-3 h-3 text-red-400" /> : <Eye className="w-3 h-3" />}
                </button>
              </div>
            )
          })}
          {(Object.values(hiddenColors).some(Boolean) || Object.keys(colorMap).length > 0) && (
            <button
              onClick={() => {
                setHiddenColors({})
                setColorMap({})
              }}
              className="px-2 py-0.5 rounded border border-[var(--border)] hover:border-[var(--accent)] flex items-center gap-1 text-[10px]"
            >
              <RotateCcw className="w-3 h-3" /> Reset
            </button>
          )}
        </div>
      )}

      {/* Preview Stage */}
      <div className={`relative rounded-xl border border-[var(--border)] p-4 overflow-auto min-h-[340px] max-h-[460px] ${bgClass}`} style={bgStyle}>
        {loading && (
          <div className="absolute top-3 right-3 z-20 px-3 py-1.5 rounded-full bg-slate-950/85 border border-[var(--accent)] text-xs font-semibold flex items-center gap-1.5 om-accent-text">
            <Loader2 className="w-3.5 h-3.5 animate-spin" /> {t('Tracing SVG...', 'Tracing SVG...')}
          </div>
        )}

        <div className={`grid gap-4 items-center justify-items-center ${view === 'split' ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'}`}>
          {(view === 'split' || view === 'raster') && (
            <div className="text-center space-y-1">
              <div className="text-[10px] font-bold uppercase tracking-wider opacity-75">Raster (Input)</div>
              <img
                src={rasterUrl}
                alt="Raster"
                className="max-h-[360px] rounded-lg mx-auto"
                style={{ transform: `scale(${zoom})`, transformOrigin: 'top center' }}
              />
            </div>
          )}

          {(view === 'split' || view === 'svg') && (
            <div className="text-center space-y-1">
              <div className="text-[10px] font-bold uppercase tracking-wider om-accent-text">Vector SVG (Live)</div>
              {svgUrl ? (
                <img
                  src={svgUrl}
                  alt="Vector SVG Preview"
                  className="max-h-[360px] rounded-lg mx-auto"
                  style={{ transform: `scale(${zoom})`, transformOrigin: 'top center' }}
                />
              ) : (
                <div className="py-16 text-xs opacity-60">{t('Menunggu hasil tracing...', 'Waiting for trace...')}</div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
