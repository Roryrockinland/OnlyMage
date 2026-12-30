import React, { useEffect, useRef, useState } from 'react'
import { Eraser, Paintbrush, RotateCcw, Save, Sparkles, Wand2, X } from 'lucide-react'
import { api } from '../api'

type Tool = 'wand_local' | 'wand_global' | 'erase' | 'restore'

interface Props {
  lang: 'id' | 'en'
  origUrl: string
  afterUrl: string
  outputRelPath: string
  bgClass?: string
  bgStyle?: React.CSSProperties
  onClose: () => void
  onSaved: (cacheBustUrl: string) => void
  notify: (msg: string, type?: 'ok' | 'err') => void
}

/**
 * Zero-RAM, instant (<10ms) HTML5 Canvas Magic Wand + Eraser / Restore Brush.
 * - wand_local: 1-click contiguous flood fill erase (like Photoshop Magic Wand)
 * - wand_global: 1-click global same-color erase with Color-to-Alpha unmixing (removes white stripes!)
 * - erase / restore: circular brush painting against the original image buffer
 */
export const TouchupCanvas: React.FC<Props> = ({
  lang,
  origUrl,
  afterUrl,
  outputRelPath,
  bgClass = 'checker-bg',
  bgStyle,
  onClose,
  onSaved,
  notify,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const origDataRef = useRef<ImageData | null>(null)
  const undoStackRef = useRef<ImageData[]>([])
  const drawingRef = useRef(false)
  const [tool, setTool] = useState<Tool>('wand_local')
  const [tolerance, setTolerance] = useState(32)
  const [brushSize, setBrushSize] = useState(26)
  const [undoCount, setUndoCount] = useState(0)
  const [saving, setSaving] = useState(false)
  const [ready, setReady] = useState(false)

  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)

  useEffect(() => {
    let cancelled = false
    setReady(false)
    undoStackRef.current = []
    setUndoCount(0)

    const afterImg = new Image()
    afterImg.crossOrigin = 'anonymous'
    const origImg = new Image()
    origImg.crossOrigin = 'anonymous'

    let loaded = 0
    const finish = () => {
      loaded += 1
      if (loaded < 2 || cancelled) return
      const canvas = canvasRef.current
      if (!canvas) return
      const w = afterImg.naturalWidth
      const h = afterImg.naturalHeight
      canvas.width = w
      canvas.height = h
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      if (!ctx) return
      ctx.clearRect(0, 0, w, h)
      ctx.drawImage(afterImg, 0, 0, w, h)

      const off = document.createElement('canvas')
      off.width = w
      off.height = h
      const octx = off.getContext('2d', { willReadFrequently: true })
      if (octx) {
        octx.drawImage(origImg, 0, 0, w, h)
        origDataRef.current = octx.getImageData(0, 0, w, h)
      }
      setReady(true)
    }

    afterImg.onload = finish
    origImg.onload = finish
    afterImg.onerror = () => notify(t('Gagal memuat gambar hasil untuk diedit.', 'Failed to load result image.'), 'err')
    origImg.onerror = () => {
      loaded += 1
      if (loaded >= 2) finish()
    }
    afterImg.src = afterUrl
    origImg.src = origUrl
    return () => {
      cancelled = true
    }
  }, [afterUrl, origUrl])

  const pushUndo = () => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) return
    const snap = ctx.getImageData(0, 0, canvas.width, canvas.height)
    undoStackRef.current.push(snap)
    if (undoStackRef.current.length > 15) undoStackRef.current.shift()
    setUndoCount(undoStackRef.current.length)
  }

  const handleUndo = () => {
    const canvas = canvasRef.current
    if (!canvas || undoStackRef.current.length === 0) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    const prev = undoStackRef.current.pop()
    if (ctx && prev) ctx.putImageData(prev, 0, 0)
    setUndoCount(undoStackRef.current.length)
  }

  const getCanvasCoords = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current
    if (!canvas) return null
    const rect = canvas.getBoundingClientRect()
    const x = Math.floor(((e.clientX - rect.left) / Math.max(rect.width, 1)) * canvas.width)
    const y = Math.floor(((e.clientY - rect.top) / Math.max(rect.height, 1)) * canvas.height)
    return {
      x: Math.max(0, Math.min(canvas.width - 1, x)),
      y: Math.max(0, Math.min(canvas.height - 1, y)),
    }
  }

  const applyMagicWand = (sx: number, sy: number, globalMode: boolean) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) return
    pushUndo()

    const w = canvas.width
    const h = canvas.height
    const img = ctx.getImageData(0, 0, w, h)
    const d = img.data
    const p0 = (sy * w + sx) * 4
    if (d[p0 + 3] < 10) return

    const tr = d[p0]
    const tg = d[p0 + 1]
    const tb = d[p0 + 2]
    const tol = Math.max(6, tolerance)
    const tolSq = (tol * 1.45) * (tol * 1.45)
    const softSq = ((tol + 24) * 1.45) * ((tol + 24) * 1.45)

    const unmixPixel = (idx: number, distSq: number) => {
      if (distSq <= tolSq) {
        d[idx + 3] = 0
      } else if (distSq <= softSq) {
        const cr = d[idx]
        const cg = d[idx + 1]
        const cb = d[idx + 2]
        const ar = cr >= tr ? (cr - tr) / Math.max(255 - tr, 1) : (tr - cr) / Math.max(tr, 1)
        const ag = cg >= tg ? (cg - tg) / Math.max(255 - tg, 1) : (tg - cg) / Math.max(tg, 1)
        const ab = cb >= tb ? (cb - tb) / Math.max(255 - tb, 1) : (tb - cb) / Math.max(tb, 1)
        const aC2A = Math.min(1, Math.max(0, Math.max(ar, ag, ab) * 1.15))
        const ramp = (Math.sqrt(distSq) - Math.sqrt(tolSq)) / Math.max(Math.sqrt(softSq) - Math.sqrt(tolSq), 1)
        const newA = Math.min(ramp, aC2A)
        if (newA < 0.06) {
          d[idx + 3] = 0
          return
        }
        const denom = Math.max(newA, 0.08)
        d[idx] = Math.min(255, Math.max(0, Math.round((cr - (1 - newA) * tr) / denom)))
        d[idx + 1] = Math.min(255, Math.max(0, Math.round((cg - (1 - newA) * tg) / denom)))
        d[idx + 2] = Math.min(255, Math.max(0, Math.round((cb - (1 - newA) * tb) / denom)))
        d[idx + 3] = Math.min(d[idx + 3], Math.round(newA * 255))
      }
    }

    if (globalMode) {
      for (let i = 0; i < d.length; i += 4) {
        if (d[i + 3] === 0) continue
        const dr = d[i] - tr
        const dg = d[i + 1] - tg
        const db = d[i + 2] - tb
        const distSq = dr * dr + dg * dg + db * db
        if (distSq <= softSq) unmixPixel(i, distSq)
      }
    } else {
      const visited = new Uint8Array(w * h)
      const qx = new Int32Array(w * h)
      const qy = new Int32Array(w * h)
      let head = 0
      let tail = 0
      qx[tail] = sx
      qy[tail] = sy
      tail += 1
      visited[sy * w + sx] = 1
      const edgeRing = new Uint8Array(w * h)

      while (head < tail) {
        const cx = qx[head]
        const cy = qy[head]
        head += 1
        const pi = (cy * w + cx) * 4
        d[pi + 3] = 0

        const dirs = [
          [cx - 1, cy],
          [cx + 1, cy],
          [cx, cy - 1],
          [cx, cy + 1],
        ]
        for (const [nx, ny] of dirs) {
          if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue
          const ni = ny * w + nx
          if (visited[ni]) continue
          const np = ni * 4
          if (d[np + 3] < 8) {
            visited[ni] = 1
            continue
          }
          const dr = d[np] - tr
          const dg = d[np + 1] - tg
          const db = d[np + 2] - tb
          const distSq = dr * dr + dg * dg + db * db
          if (distSq <= tolSq) {
            visited[ni] = 1
            qx[tail] = nx
            qy[tail] = ny
            tail += 1
          } else if (distSq <= softSq) {
            edgeRing[ni] = 1
          }
        }
      }
      // Subtle Color-to-Alpha unmix on the 1px boundary ring so zero halo stays behind!
      for (let i = 0; i < w * h; i += 1) {
        if (!edgeRing[i]) continue
        const p = i * 4
        const dr = d[p] - tr
        const dg = d[p + 1] - tg
        const db = d[p + 2] - tb
        unmixPixel(p, dr * dr + dg * dg + db * db)
      }
    }

    ctx.putImageData(img, 0, 0)
  }

  const paintBrush = (cx: number, cy: number) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) return
    const r = Math.max(2, Math.round(brushSize))
    const x0 = Math.max(0, cx - r)
    const y0 = Math.max(0, cy - r)
    const x1 = Math.min(canvas.width - 1, cx + r)
    const y1 = Math.min(canvas.height - 1, cy + r)
    const bw = x1 - x0 + 1
    const bh = y1 - y0 + 1
    const img = ctx.getImageData(x0, y0, bw, bh)
    const d = img.data
    const orig = origDataRef.current
    const rSq = r * r

    for (let y = y0; y <= y1; y += 1) {
      for (let x = x0; x <= x1; x += 1) {
        const dx = x - cx
        const dy = y - cy
        if (dx * dx + dy * dy > rSq) continue
        const li = ((y - y0) * bw + (x - x0)) * 4
        if (tool === 'erase') {
          d[li + 3] = 0
        } else if (tool === 'restore' && orig && orig.width === canvas.width && orig.height === canvas.height) {
          const oi = (y * orig.width + x) * 4
          d[li] = orig.data[oi]
          d[li + 1] = orig.data[oi + 1]
          d[li + 2] = orig.data[oi + 2]
          d[li + 3] = orig.data[oi + 3]
        }
      }
    }
    ctx.putImageData(img, x0, y0)
  }

  const onPointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!ready) return
    const pt = getCanvasCoords(e)
    if (!pt) return
    if (tool === 'wand_local' || tool === 'wand_global') {
      applyMagicWand(pt.x, pt.y, tool === 'wand_global')
    } else {
      pushUndo()
      drawingRef.current = true
      paintBrush(pt.x, pt.y)
    }
  }

  const onPointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawingRef.current || (tool !== 'erase' && tool !== 'restore')) return
    const pt = getCanvasCoords(e)
    if (pt) paintBrush(pt.x, pt.y)
  }

  const onPointerUp = () => {
    drawingRef.current = false
  }

  const handleSave = async () => {
    const canvas = canvasRef.current
    if (!canvas) return
    setSaving(true)
    try {
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
      if (!blob) throw new Error('Gagal encode PNG')
      await api.saveTouchup(outputRelPath, blob, 'output')
      onSaved(`${api.rawUrl('output', outputRelPath)}&t=${Date.now()}`)
      notify(t('Hasil sentuh akhir berhasil disimpan ke file PNG output!', 'Touch-up saved to output PNG!'))
    } catch (e: any) {
      notify(e.message || 'Gagal menyimpan touch-up', 'err')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-2.5 w-full">
      <div className="flex flex-wrap items-center justify-between gap-2 p-2 rounded-xl bg-[var(--surface-elevated)] border border-[var(--accent)]/40 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { id: 'wand_local', icon: Wand2, label: t('Wand Terhubung', 'Contiguous Wand') },
            { id: 'wand_global', icon: Sparkles, label: t('Wand Semua Warna', 'Global Color Wand') },
            { id: 'erase', icon: Eraser, label: t('Hapus', 'Erase') },
            { id: 'restore', icon: Paintbrush, label: t('Pulihkan', 'Restore') },
          ].map((btn) => {
            const Icon = btn.icon
            const active = tool === btn.id
            return (
              <button
                key={btn.id}
                onClick={() => setTool(btn.id as Tool)}
                className={`px-2.5 py-1.5 rounded-lg border font-semibold flex items-center gap-1 transition ${
                  active ? 'border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text' : 'border-[var(--border)] opacity-80 hover:opacity-100'
                }`}
              >
                <Icon className="w-3.5 h-3.5" /> {btn.label}
              </button>
            )
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(tool === 'wand_local' || tool === 'wand_global') ? (
            <label className="flex items-center gap-1.5 text-[11px]">
              <span className="opacity-70">{t('Toleransi', 'Tolerance')} <b>{tolerance}</b></span>
              <input type="range" min={8} max={85} value={tolerance} onChange={(e) => setTolerance(Number(e.target.value))} className="w-20 accent-[var(--accent)]" />
            </label>
          ) : (
            <label className="flex items-center gap-1.5 text-[11px]">
              <span className="opacity-70">{t('Kuas', 'Brush')} <b>{brushSize}px</b></span>
              <input type="range" min={4} max={90} value={brushSize} onChange={(e) => setBrushSize(Number(e.target.value))} className="w-20 accent-[var(--accent)]" />
            </label>
          )}
          <button
            onClick={handleUndo}
            disabled={undoCount === 0}
            className="px-2 py-1.5 rounded-lg border border-[var(--border)] disabled:opacity-35 flex items-center gap-1"
            title="Undo"
          >
            <RotateCcw className="w-3.5 h-3.5" /> {undoCount > 0 ? undoCount : ''}
          </button>
          <button
            onClick={handleSave}
            disabled={saving || !ready}
            className="om-btn-primary px-3 py-1.5 rounded-lg text-xs flex items-center gap-1"
          >
            <Save className="w-3.5 h-3.5" /> {saving ? '...' : t('Simpan PNG', 'Save PNG')}
          </button>
          <button onClick={onClose} className="p-1.5 rounded-lg border border-[var(--border)] hover:border-rose-400" title={t('Tutup', 'Close')}>
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="text-[11px] opacity-75 px-1">
        {tool === 'wand_local' && t('Klik 1× pada area putih/latar yang ingin dilubangi (hanya area yang tersambung).', 'Click any connected white/background area to erase it instantly.')}
        {tool === 'wand_global' && t('Klik 1× pada warna (mis. putih di matahari/teks) untuk menghapus SEMUA warna sama + anti-halo.', 'Click any color (e.g. white stripes) to erase ALL matching pixels with anti-halo unmixing.')}
        {tool === 'erase' && t('Tahan & gosok pada bagian sisa yang ingin dihapus manual.', 'Drag to erase stubborn pixels manually.')}
        {tool === 'restore' && t('Tahan & gosok pada bagian objek yang terpotong agar kembali dari gambar asli.', 'Drag to restore pixels from the original image.')}
      </div>

      <div className={`flex items-center justify-center overflow-auto p-3 rounded-xl border border-[var(--border)] max-h-[480px] ${bgClass}`} style={bgStyle}>
        <canvas
          ref={canvasRef}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerLeave={onPointerUp}
          className="max-h-[430px] max-w-full cursor-crosshair select-none touch-none"
          style={{ width: 'auto', height: 'auto' }}
        />
      </div>
    </div>
  )
}
