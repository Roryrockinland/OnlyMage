import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  Check,
  Eraser,
  Hand,
  Lasso,
  Loader2,
  MousePointerClick,
  Paintbrush,
  Pentagon,
  RotateCcw,
  Save,
  Scissors,
  Sparkles,
  Wand2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { api } from '../api'

type Tool =
  | 'wand_local'
  | 'wand_global'
  | 'lasso_free'
  | 'lasso_poly'
  | 'smart_select'
  | 'erase'
  | 'restore'
  | 'pan'

interface Point2D {
  x: number
  y: number
}

interface SmartPoint {
  x: number // normalized 0..1
  y: number // normalized 0..1
  label: 0 | 1
}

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

/** Fast sRGB (0..255) -> CIE LAB conversion for perceptual Magic Wand matching. */
function rgbToLab(r: number, g: number, b: number): [number, number, number] {
  let rl = r / 255
  let gl = g / 255
  let bl = b / 255
  rl = rl > 0.04045 ? Math.pow((rl + 0.055) / 1.055, 2.4) : rl / 12.92
  gl = gl > 0.04045 ? Math.pow((gl + 0.055) / 1.055, 2.4) : gl / 12.92
  bl = bl > 0.04045 ? Math.pow((bl + 0.055) / 1.055, 2.4) : bl / 12.92

  let x = (rl * 0.4124 + gl * 0.3576 + bl * 0.1805) / 0.95047
  let y = rl * 0.2126 + gl * 0.7152 + bl * 0.0722
  let z = (rl * 0.0193 + gl * 0.1192 + bl * 0.9505) / 1.08883

  const f = (t: number) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116)
  x = f(x)
  y = f(y)
  z = f(z)
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)]
}

/**
 * Production-grade HTML5 Canvas Touch-Up Editor (Low-RAM, potato-PC safe):
 * - CIE LAB 8-connected Magic Wand + Global Color Wand with live selection preview & feather
 * - Freehand Lasso & Polygonal Lasso (Erase Inside / Keep Only / Restore)
 * - Smart Select / Magic Hand (1-click object selection via optional SAM ONNX or local GrabCut)
 * - Feathered Eraser / Restore Brush with continuous stroke interpolation
 * - Lightweight Zoom & Pan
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
  const overlayRef = useRef<HTMLCanvasElement>(null)
  const origDataRef = useRef<ImageData | null>(null)
  const undoStackRef = useRef<ImageData[]>([])
  const selectionMaskRef = useRef<Uint8Array | null>(null)
  const wandSeedRef = useRef<[number, number, number] | null>(null)

  const drawingRef = useRef(false)
  const lastBrushPtRef = useRef<Point2D | null>(null)
  const lassoPtsRef = useRef<Point2D[]>([])
  const panStartRef = useRef<{ x: number; y: number; px: number; py: number } | null>(null)

  const [tool, setTool] = useState<Tool>('wand_local')
  const [tolerance, setTolerance] = useState(26)
  const [feather, setFeather] = useState(2)
  const [brushSize, setBrushSize] = useState(26)
  const [hardness, setHardness] = useState(70)
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState<Point2D>({ x: 0, y: 0 })
  const [spacePressed, setSpacePressed] = useState(false)

  const [hasSelection, setHasSelection] = useState(false)
  const [polyCount, setPolyCount] = useState(0)
  const [smartPts, setSmartPts] = useState<SmartPoint[]>([])
  const [smartBusy, setSmartBusy] = useState(false)
  const [smartEngine, setSmartEngine] = useState<string>('')

  const [undoCount, setUndoCount] = useState(0)
  const [saving, setSaving] = useState(false)
  const [ready, setReady] = useState(false)

  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)

  // Fetch optional Smart Select engine status once.
  useEffect(() => {
    api
      .smartSelectStatus()
      .then((s) => setSmartEngine(s.onnx_ready ? `${s.engine} (ONNX)` : t('Lokal Ringan', 'Local Fast')))
      .catch(() => setSmartEngine(''))
  }, [])

  const renderOverlay = useCallback(
    (polyPts?: Point2D[], cursorPt?: Point2D | null, activeSmartPts?: SmartPoint[]) => {
      const ov = overlayRef.current
      if (!ov) return
      const ctx = ov.getContext('2d')
      if (!ctx) return
      const w = ov.width
      const h = ov.height
      ctx.clearRect(0, 0, w, h)

      const mask = selectionMaskRef.current
      if (mask && mask.length === w * h) {
        const img = ctx.createImageData(w, h)
        const d = img.data
        for (let y = 0; y < h; y += 1) {
          const row = y * w
          for (let x = 0; x < w; x += 1) {
            const i = row + x
            const m = mask[i]
            if (m < 8) continue
            const isBorder =
              x === 0 ||
              y === 0 ||
              x === w - 1 ||
              y === h - 1 ||
              mask[i - 1] < 8 ||
              mask[i + 1] < 8 ||
              mask[i - w] < 8 ||
              mask[i + w] < 8
            const p = i * 4
            if (isBorder) {
              // High-contrast dashed marching-ants edge
              const dash = ((x + y) >> 2) & 1
              d[p] = dash ? 0 : 255
              d[p + 1] = dash ? 240 : 255
              d[p + 2] = 255
              d[p + 3] = 235
            } else {
              d[p] = 0
              d[p + 1] = 220
              d[p + 2] = 255
              d[p + 3] = Math.min(115, Math.round((m / 255) * 105))
            }
          }
        }
        ctx.putImageData(img, 0, 0)
      }

      // Draw active lasso path
      const pts = polyPts ?? lassoPtsRef.current
      if (pts.length > 0) {
        ctx.save()
        ctx.strokeStyle = '#00F5FF'
        ctx.lineWidth = Math.max(1.5, 2 / zoom)
        ctx.setLineDash([6 / zoom, 4 / zoom])
        ctx.beginPath()
        ctx.moveTo(pts[0].x, pts[0].y)
        for (let i = 1; i < pts.length; i += 1) {
          ctx.lineTo(pts[i].x, pts[i].y)
        }
        if (cursorPt) {
          ctx.lineTo(cursorPt.x, cursorPt.y)
        }
        ctx.stroke()
        ctx.setLineDash([])
        // Draw start anchor dot so polygonal lasso can be closed cleanly
        ctx.fillStyle = '#00F5FF'
        ctx.beginPath()
        ctx.arc(pts[0].x, pts[0].y, Math.max(3.5, 5 / zoom), 0, Math.PI * 2)
        ctx.fill()
        ctx.restore()
      }

      // Draw Smart Select click markers (+ green / - red)
      const sPts = activeSmartPts ?? smartPts
      if (sPts.length > 0) {
        ctx.save()
        const r = Math.max(4, 6 / zoom)
        for (const sp of sPts) {
          const cx = sp.x * w
          const cy = sp.y * h
          ctx.beginPath()
          ctx.arc(cx, cy, r, 0, Math.PI * 2)
          ctx.fillStyle = sp.label === 1 ? '#10B981' : '#F43F5E'
          ctx.fill()
          ctx.lineWidth = Math.max(1.5, 2 / zoom)
          ctx.strokeStyle = '#FFFFFF'
          ctx.stroke()
        }
        ctx.restore()
      }
    },
    [smartPts, zoom]
  )

  const clearSelection = useCallback(() => {
    selectionMaskRef.current = null
    wandSeedRef.current = null
    lassoPtsRef.current = []
    setPolyCount(0)
    setHasSelection(false)
    setSmartPts([])
    renderOverlay([], null, [])
  }, [renderOverlay])

  useEffect(() => {
    let cancelled = false
    setReady(false)
    undoStackRef.current = []
    setUndoCount(0)
    clearSelection()
    setZoom(1)
    setPan({ x: 0, y: 0 })

    const afterImg = new Image()
    afterImg.crossOrigin = 'anonymous'
    const origImg = new Image()
    origImg.crossOrigin = 'anonymous'

    let loaded = 0
    const finish = () => {
      loaded += 1
      if (loaded < 2 || cancelled) return
      const canvas = canvasRef.current
      const ov = overlayRef.current
      if (!canvas || !ov) return
      const w = afterImg.naturalWidth
      const h = afterImg.naturalHeight
      canvas.width = w
      canvas.height = h
      ov.width = w
      ov.height = h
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

  const handleUndo = useCallback(() => {
    const canvas = canvasRef.current
    if (!canvas || undoStackRef.current.length === 0) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    const prev = undoStackRef.current.pop()
    if (ctx && prev) ctx.putImageData(prev, 0, 0)
    setUndoCount(undoStackRef.current.length)
  }, [])

  /** Feather a 0..255 binary/soft selection mask using separable 1D box blur (fast, low RAM). */
  const featherMask = (mask: Uint8Array, w: number, h: number, radius: number): Uint8Array => {
    const r = Math.max(0, Math.min(8, Math.round(radius)))
    if (r === 0) return mask
    const tmp = new Uint8Array(w * h)
    const out = new Uint8Array(w * h)
    const win = r * 2 + 1
    // Horizontal pass
    for (let y = 0; y < h; y += 1) {
      const row = y * w
      let sum = 0
      for (let x = -r; x <= r; x += 1) {
        sum += mask[row + Math.max(0, Math.min(w - 1, x))]
      }
      for (let x = 0; x < w; x += 1) {
        tmp[row + x] = Math.round(sum / win)
        const addX = Math.min(w - 1, x + r + 1)
        const remX = Math.max(0, x - r)
        sum += mask[row + addX] - mask[row + remX]
      }
    }
    // Vertical pass
    for (let x = 0; x < w; x += 1) {
      let sum = 0
      for (let y = -r; y <= r; y += 1) {
        sum += tmp[Math.max(0, Math.min(h - 1, y)) * w + x]
      }
      for (let y = 0; y < h; y += 1) {
        out[y * w + x] = Math.round(sum / win)
        const addY = Math.min(h - 1, y + r + 1)
        const remY = Math.max(0, y - r)
        sum += tmp[addY * w + x] - tmp[remY * w + x]
      }
    }
    return out
  }

  /** Apply current selection mask to canvas: erase_in, keep_in (erase outside), or restore_in. */
  const applySelectionAction = useCallback(
    (action: 'erase_in' | 'keep_in' | 'restore_in') => {
      const canvas = canvasRef.current
      const mask = selectionMaskRef.current
      if (!canvas || !mask) return
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      if (!ctx) return

      pushUndo()
      const w = canvas.width
      const h = canvas.height
      const img = ctx.getImageData(0, 0, w, h)
      const d = img.data
      const orig = origDataRef.current
      const seedRgb = wandSeedRef.current

      for (let i = 0; i < w * h; i += 1) {
        const m = mask[i] / 255
        const p = i * 4
        if (action === 'erase_in') {
          if (m <= 0.01) continue
          const keep = 1 - m
          if (keep < 0.05) {
            d[p + 3] = 0
          } else {
            // Color-to-Alpha unmix on feathered boundary when seeded by Magic Wand
            if (seedRgb && m > 0.05 && m < 0.95) {
              const denom = Math.max(keep, 0.1)
              d[p] = Math.min(255, Math.max(0, Math.round((d[p] - m * seedRgb[0]) / denom)))
              d[p + 1] = Math.min(255, Math.max(0, Math.round((d[p + 1] - m * seedRgb[1]) / denom)))
              d[p + 2] = Math.min(255, Math.max(0, Math.round((d[p + 2] - m * seedRgb[2]) / denom)))
            }
            d[p + 3] = Math.round(d[p + 3] * keep)
          }
        } else if (action === 'keep_in') {
          if (m >= 0.99) continue
          if (m < 0.05) {
            d[p + 3] = 0
          } else {
            d[p + 3] = Math.round(d[p + 3] * m)
          }
        } else if (action === 'restore_in' && orig && orig.width === w && orig.height === h) {
          if (m <= 0.01) continue
          d[p] = Math.round(d[p] * (1 - m) + orig.data[p] * m)
          d[p + 1] = Math.round(d[p + 1] * (1 - m) + orig.data[p + 1] * m)
          d[p + 2] = Math.round(d[p + 2] * (1 - m) + orig.data[p + 2] * m)
          d[p + 3] = Math.round(d[p + 3] * (1 - m) + orig.data[p + 3] * m)
        }
      }

      ctx.putImageData(img, 0, 0)
      clearSelection()
    },
    [clearSelection]
  )

  // Keyboard shortcuts: Space for pan, Delete/Enter for selection, Esc to cancel, Ctrl+Z for undo.
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.code === 'Space') setSpacePressed(true)
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault()
        handleUndo()
      } else if (e.key === 'Escape') {
        clearSelection()
      } else if ((e.key === 'Delete' || e.key === 'Backspace' || e.key === 'Enter') && selectionMaskRef.current) {
        e.preventDefault()
        applySelectionAction('erase_in')
      }
    }
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === 'Space') setSpacePressed(false)
    }
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('keyup', onKeyUp)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('keyup', onKeyUp)
    }
  }, [applySelectionAction, clearSelection, handleUndo])

  const getCanvasCoords = (e: React.PointerEvent<HTMLCanvasElement>): Point2D | null => {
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

  /** CIE LAB 8-connected Magic Wand (contiguous or global) -> builds preview selection mask. */
  const selectMagicWand = (sx: number, sy: number, globalMode: boolean) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) return

    const w = canvas.width
    const h = canvas.height
    const img = ctx.getImageData(0, 0, w, h)
    const d = img.data
    const p0 = (sy * w + sx) * 4
    if (d[p0 + 3] < 10) return

    const tr = d[p0]
    const tg = d[p0 + 1]
    const tb = d[p0 + 2]
    wandSeedRef.current = [tr, tg, tb]
    const [tL, tA, tB] = rgbToLab(tr, tg, tb)

    // CIE LAB Delta-E tolerance (0..100 perceptual scale)
    const tol = Math.max(4, tolerance * 0.72)
    const tolSq = tol * tol
    const softHi = tol + Math.max(4, feather * 4 + 6)
    const softHiSq = softHi * softHi

    const labDistSq = (idx: number) => {
      const [l, a, b] = rgbToLab(d[idx], d[idx + 1], d[idx + 2])
      const dl = l - tL
      const da = a - tA
      const db = b - tB
      return dl * dl + da * da + db * db
    }

    const mask = new Uint8Array(w * h)

    if (globalMode) {
      for (let i = 0; i < w * h; i += 1) {
        const p = i * 4
        if (d[p + 3] < 8) continue
        const dsq = labDistSq(p)
        if (dsq <= tolSq) {
          mask[i] = 255
        } else if (dsq <= softHiSq) {
          const tRamp = 1 - (Math.sqrt(dsq) - tol) / Math.max(softHi - tol, 1)
          mask[i] = Math.max(0, Math.min(255, Math.round(tRamp * 255)))
        }
      }
    } else {
      // 8-connected flood fill (including diagonals)
      const visited = new Uint8Array(w * h)
      const qx = new Int32Array(w * h)
      const qy = new Int32Array(w * h)
      let head = 0
      let tail = 0
      qx[tail] = sx
      qy[tail] = sy
      tail += 1
      visited[sy * w + sx] = 1

      const dirs = [
        [-1, 0],
        [1, 0],
        [0, -1],
        [0, 1],
        [-1, -1],
        [1, -1],
        [-1, 1],
        [1, 1],
      ]

      while (head < tail) {
        const cx = qx[head]
        const cy = qy[head]
        head += 1
        const ci = cy * w + cx
        mask[ci] = 255

        for (let k = 0; k < 8; k += 1) {
          const nx = cx + dirs[k][0]
          const ny = cy + dirs[k][1]
          if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue
          const ni = ny * w + nx
          if (visited[ni]) continue
          const np = ni * 4
          if (d[np + 3] < 8) {
            visited[ni] = 1
            continue
          }
          const dsq = labDistSq(np)
          if (dsq <= tolSq) {
            visited[ni] = 1
            qx[tail] = nx
            qy[tail] = ny
            tail += 1
          } else if (dsq <= softHiSq) {
            const tRamp = 1 - (Math.sqrt(dsq) - tol) / Math.max(softHi - tol, 1)
            mask[ni] = Math.max(mask[ni], Math.round(tRamp * 255))
          }
        }
      }
    }

    selectionMaskRef.current = feather > 0 ? featherMask(mask, w, h, feather) : mask
    setHasSelection(true)
    renderOverlay([], null)
  }

  /** Rasterize closed lasso polygon into selectionMaskRef using offscreen canvas. */
  const finalizeLassoMask = (pts: Point2D[]) => {
    const canvas = canvasRef.current
    if (!canvas || pts.length < 3) {
      lassoPtsRef.current = []
      setPolyCount(0)
      renderOverlay([], null)
      return
    }
    const w = canvas.width
    const h = canvas.height
    const off = document.createElement('canvas')
    off.width = w
    off.height = h
    const octx = off.getContext('2d')
    if (!octx) return
    octx.fillStyle = '#FFFFFF'
    octx.beginPath()
    octx.moveTo(pts[0].x, pts[0].y)
    for (let i = 1; i < pts.length; i += 1) {
      octx.lineTo(pts[i].x, pts[i].y)
    }
    octx.closePath()
    octx.fill()
    const data = octx.getImageData(0, 0, w, h).data
    const mask = new Uint8Array(w * h)
    for (let i = 0; i < w * h; i += 1) {
      mask[i] = data[i * 4 + 3]
    }
    wandSeedRef.current = null
    selectionMaskRef.current = feather > 0 ? featherMask(mask, w, h, feather) : mask
    lassoPtsRef.current = []
    setPolyCount(0)
    setHasSelection(true)
    renderOverlay([], null)
  }

  /** Trigger backend Smart Select (optional SAM ONNX or fast local GrabCut). */
  const runSmartSelectWithPoints = async (nextPts: SmartPoint[]) => {
    const canvas = canvasRef.current
    if (!canvas || nextPts.length === 0) return
    setSmartBusy(true)
    try {
      const res = await api.smartSelect(outputRelPath, nextPts, 'output')
      setSmartEngine(res.onnx_used ? `${res.engine_used} (ONNX)` : t('Lokal Ringan', 'Local Fast'))
      const maskImg = new Image()
      await new Promise<void>((resolve, reject) => {
        maskImg.onload = () => resolve()
        maskImg.onerror = () => reject(new Error('Mask decode failed'))
        maskImg.src = res.mask_data_url
      })
      const w = canvas.width
      const h = canvas.height
      const off = document.createElement('canvas')
      off.width = w
      off.height = h
      const octx = off.getContext('2d')
      if (!octx) return
      octx.drawImage(maskImg, 0, 0, w, h)
      const data = octx.getImageData(0, 0, w, h).data
      const mask = new Uint8Array(w * h)
      for (let i = 0; i < w * h; i += 1) {
        mask[i] = data[i * 4]
      }
      wandSeedRef.current = null
      selectionMaskRef.current = mask
      setHasSelection(true)
      renderOverlay([], null, nextPts)
    } catch (e: any) {
      notify(e.message || t('Smart Select gagal.', 'Smart Select failed.'), 'err')
    } finally {
      setSmartBusy(false)
    }
  }

  /** Feathered circular brush dab with hardness falloff. */
  const paintDab = (ctx: CanvasRenderingContext2D, cx: number, cy: number, w: number, h: number) => {
    const r = Math.max(2, Math.round(brushSize))
    const x0 = Math.max(0, cx - r)
    const y0 = Math.max(0, cy - r)
    const x1 = Math.min(w - 1, cx + r)
    const y1 = Math.min(h - 1, cy + r)
    const bw = x1 - x0 + 1
    const bh = y1 - y0 + 1
    if (bw <= 0 || bh <= 0) return

    const img = ctx.getImageData(x0, y0, bw, bh)
    const d = img.data
    const orig = origDataRef.current
    const hardRatio = Math.max(0.05, Math.min(1, hardness / 100))
    const innerR = r * hardRatio

    for (let y = y0; y <= y1; y += 1) {
      const dy = y - cy
      for (let x = x0; x <= x1; x += 1) {
        const dx = x - cx
        const dist = Math.sqrt(dx * dx + dy * dy)
        if (dist > r) continue
        const strength = dist <= innerR ? 1.0 : Math.max(0, (r - dist) / Math.max(r - innerR, 0.001))
        const li = ((y - y0) * bw + (x - x0)) * 4

        if (tool === 'erase') {
          d[li + 3] = Math.round(d[li + 3] * (1 - strength))
        } else if (tool === 'restore' && orig && orig.width === w && orig.height === h) {
          const oi = (y * orig.width + x) * 4
          d[li] = Math.round(d[li] * (1 - strength) + orig.data[oi] * strength)
          d[li + 1] = Math.round(d[li + 1] * (1 - strength) + orig.data[oi + 1] * strength)
          d[li + 2] = Math.round(d[li + 2] * (1 - strength) + orig.data[oi + 2] * strength)
          d[li + 3] = Math.round(d[li + 3] * (1 - strength) + orig.data[oi + 3] * strength)
        }
      }
    }
    ctx.putImageData(img, x0, y0)
  }

  /** Interpolate brush dabs smoothly between two pointer points so fast strokes never skip. */
  const paintStrokeSegment = (from: Point2D, to: Point2D) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) return
    const dx = to.x - from.x
    const dy = to.y - from.y
    const dist = Math.hypot(dx, dy)
    const step = Math.max(1, Math.floor(brushSize * 0.25))
    const steps = Math.max(1, Math.ceil(dist / step))
    for (let s = 0; s <= steps; s += 1) {
      const f = s / steps
      paintDab(ctx, Math.round(from.x + dx * f), Math.round(from.y + dy * f), canvas.width, canvas.height)
    }
  }

  const onPointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!ready) return
    if (tool === 'pan' || spacePressed || e.button === 1) {
      panStartRef.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y }
      return
    }
    const pt = getCanvasCoords(e)
    if (!pt) return

    if (tool === 'wand_local' || tool === 'wand_global') {
      selectMagicWand(pt.x, pt.y, tool === 'wand_global')
    } else if (tool === 'lasso_free') {
      selectionMaskRef.current = null
      setHasSelection(false)
      drawingRef.current = true
      lassoPtsRef.current = [pt]
      renderOverlay(lassoPtsRef.current, null)
    } else if (tool === 'lasso_poly') {
      const pts = lassoPtsRef.current
      if (pts.length >= 3) {
        const dStart = Math.hypot(pt.x - pts[0].x, pt.y - pts[0].y)
        if (dStart <= Math.max(10, 14 / zoom)) {
          finalizeLassoMask(pts)
          return
        }
      }
      lassoPtsRef.current = [...pts, pt]
      setPolyCount(lassoPtsRef.current.length)
      renderOverlay(lassoPtsRef.current, null)
    } else if (tool === 'smart_select') {
      const canvas = canvasRef.current
      if (!canvas) return
      const isNeg = e.button === 2 || e.shiftKey
      const nextPts: SmartPoint[] = [
        ...smartPts,
        { x: pt.x / Math.max(canvas.width - 1, 1), y: pt.y / Math.max(canvas.height - 1, 1), label: isNeg ? 0 : 1 },
      ]
      setSmartPts(nextPts)
      renderOverlay([], null, nextPts)
      runSmartSelectWithPoints(nextPts)
    } else if (tool === 'erase' || tool === 'restore') {
      pushUndo()
      drawingRef.current = true
      lastBrushPtRef.current = pt
      paintStrokeSegment(pt, pt)
    }
  }

  const onPointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (panStartRef.current) {
      const dx = e.clientX - panStartRef.current.x
      const dy = e.clientY - panStartRef.current.y
      setPan({ x: panStartRef.current.px + dx, y: panStartRef.current.py + dy })
      return
    }
    const pt = getCanvasCoords(e)
    if (!pt) return

    if (tool === 'lasso_poly' && lassoPtsRef.current.length > 0) {
      renderOverlay(lassoPtsRef.current, pt)
      return
    }
    if (!drawingRef.current) return

    if (tool === 'lasso_free') {
      const last = lassoPtsRef.current[lassoPtsRef.current.length - 1]
      if (!last || Math.hypot(pt.x - last.x, pt.y - last.y) >= 3) {
        lassoPtsRef.current.push(pt)
        renderOverlay(lassoPtsRef.current, null)
      }
    } else if (tool === 'erase' || tool === 'restore') {
      const from = lastBrushPtRef.current ?? pt
      paintStrokeSegment(from, pt)
      lastBrushPtRef.current = pt
    }
  }

  const onPointerUp = () => {
    if (panStartRef.current) {
      panStartRef.current = null
      return
    }
    if (drawingRef.current && tool === 'lasso_free') {
      drawingRef.current = false
      finalizeLassoMask(lassoPtsRef.current)
      return
    }
    drawingRef.current = false
    lastBrushPtRef.current = null
  }

  const onDoubleClick = () => {
    if (tool === 'lasso_poly' && lassoPtsRef.current.length >= 3) {
      finalizeLassoMask(lassoPtsRef.current)
    }
  }

  const onWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (!e.ctrlKey && !e.metaKey) return
    e.preventDefault()
    const delta = e.deltaY < 0 ? 0.25 : -0.25
    setZoom((z) => Math.max(0.5, Math.min(6, Number((z + delta).toFixed(2)))))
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

  const toolsList: { id: Tool; icon: React.ComponentType<{ className?: string }>; label: string }[] = [
    { id: 'wand_local', icon: Wand2, label: t('Wand LAB', 'LAB Wand') },
    { id: 'wand_global', icon: Sparkles, label: t('Wand Global', 'Global Wand') },
    { id: 'lasso_free', icon: Lasso, label: t('Lasso Bebas', 'Free Lasso') },
    { id: 'lasso_poly', icon: Pentagon, label: t('Lasso Poligon', 'Poly Lasso') },
    { id: 'smart_select', icon: MousePointerClick, label: t('Smart Hand', 'Smart Hand') },
    { id: 'erase', icon: Eraser, label: t('Hapus', 'Erase') },
    { id: 'restore', icon: Paintbrush, label: t('Pulihkan', 'Restore') },
    { id: 'pan', icon: Hand, label: 'Pan' },
  ]

  return (
    <div className="space-y-2.5 w-full">
      {/* Main Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 p-2 rounded-xl bg-[var(--surface-elevated)] border border-[var(--accent)]/40 text-xs">
        <div className="flex flex-wrap items-center gap-1">
          {toolsList.map((btn) => {
            const Icon = btn.icon
            const active = tool === btn.id
            return (
              <button
                key={btn.id}
                onClick={() => {
                  setTool(btn.id)
                  if (btn.id !== 'lasso_poly') {
                    lassoPtsRef.current = []
                    setPolyCount(0)
                    renderOverlay([], null)
                  }
                }}
                className={`px-2 py-1.5 rounded-lg border font-semibold flex items-center gap-1 transition text-[11px] ${
                  active ? 'border-[var(--accent)] bg-[var(--accent-soft)] om-accent-text' : 'border-[var(--border)] opacity-80 hover:opacity-100'
                }`}
              >
                <Icon className="w-3.5 h-3.5" /> {btn.label}
              </button>
            )
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(tool === 'wand_local' || tool === 'wand_global') && (
            <>
              <label className="flex items-center gap-1.5 text-[11px]">
                <span className="opacity-70">{t('Toleransi', 'Tol')} <b>{tolerance}</b></span>
                <input type="range" min={5} max={85} value={tolerance} onChange={(e) => setTolerance(Number(e.target.value))} className="w-16 accent-[var(--accent)]" />
              </label>
              <label className="flex items-center gap-1.5 text-[11px]">
                <span className="opacity-70">{t('Halus', 'Feather')} <b>{feather}px</b></span>
                <input type="range" min={0} max={6} value={feather} onChange={(e) => setFeather(Number(e.target.value))} className="w-14 accent-[var(--accent)]" />
              </label>
            </>
          )}
          {(tool === 'lasso_free' || tool === 'lasso_poly') && (
            <label className="flex items-center gap-1.5 text-[11px]">
              <span className="opacity-70">{t('Halus Tepi', 'Feather')} <b>{feather}px</b></span>
              <input type="range" min={0} max={6} value={feather} onChange={(e) => setFeather(Number(e.target.value))} className="w-16 accent-[var(--accent)]" />
            </label>
          )}
          {(tool === 'erase' || tool === 'restore') && (
            <>
              <label className="flex items-center gap-1.5 text-[11px]">
                <span className="opacity-70">{t('Kuas', 'Size')} <b>{brushSize}px</b></span>
                <input type="range" min={4} max={90} value={brushSize} onChange={(e) => setBrushSize(Number(e.target.value))} className="w-16 accent-[var(--accent)]" />
              </label>
              <label className="flex items-center gap-1.5 text-[11px]">
                <span className="opacity-70">{t('Keras', 'Hard')} <b>{hardness}%</b></span>
                <input type="range" min={10} max={100} value={hardness} onChange={(e) => setHardness(Number(e.target.value))} className="w-14 accent-[var(--accent)]" />
              </label>
            </>
          )}

          {/* Lightweight Zoom Controls */}
          <div className="flex items-center gap-1 border border-[var(--border)] rounded-lg px-1 py-0.5">
            <button onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))))} className="p-1 hover:text-[var(--accent)]" title="Zoom Out">
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => {
                setZoom(1)
                setPan({ x: 0, y: 0 })
              }}
              className="text-[10px] font-mono px-1"
              title="Reset 100%"
            >
              {Math.round(zoom * 100)}%
            </button>
            <button onClick={() => setZoom((z) => Math.min(6, Number((z + 0.5).toFixed(2))))} className="p-1 hover:text-[var(--accent)]" title="Zoom In">
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
          </div>

          <button
            onClick={handleUndo}
            disabled={undoCount === 0}
            className="px-2 py-1.5 rounded-lg border border-[var(--border)] disabled:opacity-35 flex items-center gap-1"
            title="Undo (Ctrl+Z)"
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

      {/* Selection Action Bar (shown when Wand / Lasso / Smart Select preview is active) */}
      {(hasSelection || polyCount >= 3 || smartBusy) && (
        <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-cyan-500/10 border border-cyan-400/50 text-xs">
          <div className="flex items-center gap-2 font-semibold text-cyan-300">
            {smartBusy ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {t('Menghitung seleksi objek...', 'Computing object mask...')}
              </>
            ) : polyCount >= 3 && !hasSelection ? (
              <>
                <Pentagon className="w-3.5 h-3.5" />
                {t(`Poligon (${polyCount} titik) — klik titik awal / klik ganda untuk menutup.`, `Polygon (${polyCount} pts) — click start dot or double-click to close.`)}
              </>
            ) : (
              <>
                <Check className="w-3.5 h-3.5" />
                {t('Area terseleksi (preview cyan) — pilih aksi:', 'Selection active (cyan preview) — choose action:')}
              </>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {polyCount >= 3 && !hasSelection && (
              <button
                onClick={() => finalizeLassoMask(lassoPtsRef.current)}
                className="px-2.5 py-1 rounded-lg bg-cyan-500/25 border border-cyan-400 text-cyan-100 font-semibold"
              >
                {t('Tutup Poligon', 'Close Polygon')}
              </button>
            )}
            {hasSelection && (
              <>
                <button
                  onClick={() => applySelectionAction('erase_in')}
                  className="px-2.5 py-1 rounded-lg bg-rose-500/20 border border-rose-400/70 text-rose-200 font-semibold flex items-center gap-1"
                >
                  <Eraser className="w-3 h-3" /> {t('Hapus Dalam', 'Erase Inside')}
                </button>
                <button
                  onClick={() => applySelectionAction('keep_in')}
                  className="px-2.5 py-1 rounded-lg bg-emerald-500/20 border border-emerald-400/70 text-emerald-200 font-semibold flex items-center gap-1"
                >
                  <Scissors className="w-3 h-3" /> {t('Pertahankan (Hapus Luar)', 'Keep Only')}
                </button>
                <button
                  onClick={() => applySelectionAction('restore_in')}
                  className="px-2.5 py-1 rounded-lg bg-sky-500/20 border border-sky-400/70 text-sky-200 font-semibold flex items-center gap-1"
                >
                  <Paintbrush className="w-3 h-3" /> {t('Pulihkan', 'Restore')}
                </button>
              </>
            )}
            <button onClick={clearSelection} className="px-2 py-1 rounded-lg border border-[var(--border)] opacity-80 hover:opacity-100">
              {t('Batal', 'Cancel')}
            </button>
          </div>
        </div>
      )}

      {/* Contextual Hint */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] opacity-75 px-1">
        <span>
          {tool === 'wand_local' && t('Wand CIE LAB (8-arah): klik area untuk preview seleksi, lalu klik Hapus Dalam / Delete.', 'CIE LAB 8-connected Wand: click area to preview selection, then Apply or press Delete.')}
          {tool === 'wand_global' && t('Wand Global LAB: klik 1 warna untuk memilih semua warna serupa di seluruh gambar + anti-halo.', 'Global LAB Wand: click 1 color to select all matching pixels across image + anti-halo.')}
          {tool === 'lasso_free' && t('Lasso Bebas: tahan & lingkari area secara bebas untuk membuat seleksi.', 'Freehand Lasso: drag to draw a freeform selection loop.')}
          {tool === 'lasso_poly' && t('Lasso Poligon: klik titik demi titik untuk garis lurus, klik ganda atau klik titik awal untuk menutup.', 'Polygonal Lasso: click vertices for straight edges, double-click or click start dot to close.')}
          {tool === 'smart_select' &&
            t(
              `Smart Hand (${smartEngine || 'Lokal'}): klik kiri pada objek (+ hijau), Shift+klik atau klik kanan untuk area yang dibuang (- merah).`,
              `Smart Hand (${smartEngine || 'Local'}): left-click object (+ green), Shift+click or right-click to exclude (- red).`
            )}
          {tool === 'erase' && t('Kuas Hapus (ber-feather): tahan & gosok. Tahan Spasi untuk geser (Pan).', 'Feathered Eraser: drag to erase smoothly. Hold Space to pan.')}
          {tool === 'restore' && t('Kuas Pulihkan (ber-feather): tahan & gosok untuk mengembalikan pixel dari gambar asli.', 'Feathered Restore Brush: drag to restore pixels from the original image.')}
          {tool === 'pan' && t('Mode Pan: tahan & geser kanvas. Gunakan tombol +/- atau Ctrl+Scroll untuk Zoom.', 'Pan Mode: drag to move canvas. Use +/- or Ctrl+Scroll to zoom.')}
        </span>
      </div>

      {/* Dual-Layer Canvas Stage (Image + Selection Overlay) */}
      <div
        onWheel={onWheel}
        className={`flex items-center justify-center overflow-hidden p-3 rounded-xl border border-[var(--border)] h-[460px] ${bgClass}`}
        style={bgStyle}
      >
        <div
          className="relative inline-block"
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
            transformOrigin: 'center center',
          }}
        >
          <canvas
            ref={canvasRef}
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
            onPointerLeave={onPointerUp}
            onDoubleClick={onDoubleClick}
            onContextMenu={(e) => {
              if (tool === 'smart_select') e.preventDefault()
            }}
            className={`max-h-[430px] max-w-full block select-none touch-none ${
              tool === 'pan' || spacePressed ? 'cursor-grab active:cursor-grabbing' : 'cursor-crosshair'
            }`}
            style={{ width: 'auto', height: 'auto' }}
          />
          <canvas
            ref={overlayRef}
            className="absolute inset-0 w-full h-full pointer-events-none select-none"
          />
        </div>
      </div>
    </div>
  )
}
