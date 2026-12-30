import type { BrandingInfo, FileEntry, Recipe, RunResult } from './types'

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try {
      const data = await res.json()
      msg = data.detail || msg
    } catch {
      // ignore
    }
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

export const api = {
  branding: () => req<BrandingInfo>('/api/branding'),
  stats: () => req<{ storage: Record<string, number>; history_count: number; interrupted_jobs: unknown[] }>('/api/stats'),
  doctor: () => req<Record<string, unknown>>('/api/doctor'),
  autostartStatus: () =>
    req<{ enabled: boolean; supported: boolean; platform: string; mechanism: string; target: string; open_browser_on_startup: boolean }>('/api/autostart'),
  setAutostart: (enabled: boolean, open_browser = false, port = 8000) =>
    req<{ enabled: boolean; supported: boolean; platform: string; mechanism: string; target: string; open_browser_on_startup: boolean }>('/api/autostart', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled, open_browser, port }),
    }),
  upload: async (files: File[], folder = '_umum') => {
    const fd = new FormData()
    files.forEach((f) => fd.append('files', f))
    fd.append('folder', folder)
    return req<{ uploaded: { filename: string; rel_path: string; size_bytes: number }[]; folder: string }>('/api/upload', {
      method: 'POST',
      body: fd,
    })
  },
  inspect: async (rel_path: string, scope = 'input') => {
    const fd = new FormData()
    fd.append('rel_path', rel_path)
    fd.append('scope', scope)
    return req<Record<string, unknown>>('/api/inspect', { method: 'POST', body: fd })
  },
  unloadModels: () => req<{ unloaded: boolean; cancelled_workers: number }>('/api/models/unload', { method: 'POST' }),
  cancelJob: (job_id: string) => req<{ cancelled: boolean; job_id: string }>(`/api/jobs/${encodeURIComponent(job_id)}/cancel`, { method: 'POST' }),
  apply: (rel_path: string, recipe: Recipe, scope = 'input', output_folder = '_umum', job_id?: string) =>
    req<RunResult>('/api/apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope, rel_path, recipe, output_folder, job_id }),
    }),
  arena: (rel_path: string, models: string[], scope = 'input') =>
    req<{ cards: { label: string; thumb_after: string; preview_rel_path: string; qa_score: number; duration_ms: number; engine_used: string }[] }>('/api/arena', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope, rel_path, models }),
    }),
  batch: (rel_paths: string[], recipe: Recipe, gang_sheet = false, paper = 'A3') =>
    req<{ processed: number; results: RunResult[]; gang_sheet: unknown; errors: string[] }>('/api/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rel_paths, recipe, output_folder: '_batch', gang_sheet, paper }),
    }),
  multipageLayout: (rel_paths: string[], template: string, dpi = 300, doc_scan = false, doc_preset = 'color_scan') =>
    req<{ run_id: string; template: string; count: number; outputs: { format: string; filename: string; rel_path: string; size_bytes: number }[] }>('/api/layout/multipage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope: 'input', rel_paths, template, dpi, doc_scan, doc_preset, cut_guides: true }),
    }),
  listFiles: (scope: 'input' | 'output' | 'trash', path = '') =>
    req<{ scope: string; path: string; items: FileEntry[] }>(`/api/files?scope=${encodeURIComponent(scope)}&path=${encodeURIComponent(path)}`),
  createFolder: (scope: 'input' | 'output', path: string) =>
    req('/api/files/folder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope, path }),
    }),
  deleteFiles: (scope: 'input' | 'output' | 'trash', rel_paths: string[], mode: 'trash' | 'permanent' = 'trash') =>
    req<{ deleted: number; errors: string[] }>('/api/files/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope, rel_paths, mode }),
    }),
  restoreFiles: (trash_rel_paths: string[]) =>
    req<{ restored: number }>('/api/files/restore', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ trash_rel_paths }),
    }),
  revealFile: (scope: 'input' | 'output' | 'trash', rel_path = '') =>
    req<{ opened: boolean; path: string }>('/api/files/reveal', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope, rel_path }),
    }),
  emptyTrash: () => req<{ deleted: number }>('/api/trash/empty', { method: 'POST' }),
  clearTemp: () => req<{ freed_bytes: number }>('/api/temp/clear', { method: 'POST' }),
  panicClean: () => req('/api/panic-clean', { method: 'POST' }),
  history: (q = '') => req<{ items: RunResult[] }>(`/api/history?q=${encodeURIComponent(q)}`),
  deleteHistory: (ids: string[]) =>
    req<{ deleted: number }>('/api/history/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids }),
    }),
  presets: () => req<{ items: { id: string; name: string; category: string; description: string; recipe: Partial<Recipe>; is_builtin: boolean }[] }>('/api/presets'),
  savePreset: (name: string, recipe: Recipe, description = '') =>
    req('/api/presets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description, recipe }),
    }),
  deletePreset: (id: string) => req(`/api/presets/${id}`, { method: 'DELETE' }),
  models: () => req<{ catalog: Record<string, unknown>[]; custom: Record<string, unknown>[]; has_pro_model?: boolean }>('/api/models'),
  saveTouchup: async (rel_path: string, blob: Blob, scope = 'output') => {
    const fd = new FormData()
    fd.append('scope', scope)
    fd.append('rel_path', rel_path)
    fd.append('file', blob, 'touchup.png')
    return req<{ saved: boolean; rel_path: string; size_bytes: number; width: number; height: number }>('/api/touchup/save', {
      method: 'POST',
      body: fd,
    })
  },
  downloadModel: (model_id: string) =>
    req('/api/models/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model_id }),
    }),
  deleteModel: (model_id: string) => req(`/api/models/${model_id}`, { method: 'DELETE' }),
  recolorSvg: (rel_path: string, color_map: Record<string, string>) =>
    req<{ rel_path: string; filename: string; svg: string }>('/api/vector/recolor', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rel_path, color_map }),
    }),
  downloadZip: async (scope: 'input' | 'output', rel_paths: string[], zip_name = 'onlymage_export.zip') => {
    const res = await fetch('/api/export/zip', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope, rel_paths, zip_name }),
    })
    if (!res.ok) throw new Error('Gagal membuat ZIP')
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = zip_name
    a.click()
    URL.revokeObjectURL(url)
  },
  rawUrl: (scope: 'input' | 'output' | 'trash', path: string, download = false) =>
    `/api/file/raw?scope=${encodeURIComponent(scope)}&path=${encodeURIComponent(path)}${download ? '&download=true' : ''}`,
}
