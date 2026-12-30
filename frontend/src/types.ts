export interface CensorBox {
  x: number
  y: number
  w: number
  h: number
}

export interface Recipe {
  recipe_name: string
  mode: string
  pre_fix: {
    deskew: boolean
    un_jpeg: boolean
    moire_clean: boolean
    signature_mode: boolean
    corner_clean: boolean
    corner_target: string
    doc_scan: boolean
    doc_preset: string
    doc_paper: string
    doc_contrast: number
  }
  background: {
    anti_checkerboard: boolean
    checker_tolerance: number
    remove_holes: boolean
    checker_colors: string[]
    ai_cutout: boolean
    model: string
    alpha_matting: boolean
    alpha_floor: number
    alpha_ceil: number
    edge_choke_px: number
    unwhite: boolean
    defringe: boolean
    tta_flip?: boolean
    white_remove_mode: 'off' | 'outer_and_gaps' | 'all'
    white_color: string
    white_tolerance: number
    white_softness: number
    neon_glow: boolean
    neon_cutoff: number
    neon_gamma: number
    neon_boost: number
    chroma_key: boolean
    chroma_colors: string[]
    chroma_tolerance: number
  }
  enhance: {
    auto_split: boolean
    make_hd: boolean
    upscale_engine: string
    scale: number
    face_restore: boolean
  }
  vectorize: {
    enabled: boolean
    engine: string
    preset: string
    hierarchical?: 'stacked' | 'cutout'
    sharp_typography: boolean
    pre_clean?: boolean
    upscale_small?: boolean
    line_art: boolean
    despeckle_px: number
  }
  finishing: {
    auto_trim: boolean
    margin_px: number
    ratio: string
    dpi: number
    bg_replace: string
    sticker_border: boolean
    sticker_width_px: number
    sticker_color: string
    sticker_cutline: boolean
    white_underbase: boolean
    underbase_choke_px: number
    halftone: boolean
    halftone_dpi: number
    halftone_dot_size: number
    shadow: string
    spot_separation: boolean
    bg_gradient: boolean
    bg_gradient_bottom: string
    auto_layout: boolean
    layout_template: string
    layout_cut_guides: boolean
    watermark: string
    security_watermark: string
    censor_enabled: boolean
    censor_mode: string
    censor_strength: number
    censor_boxes: CensorBox[]
    exif_scrub: boolean
  }
  export: {
    formats: string[]
    cmyk: boolean
    target_kb: number
  }
}

export interface OutputFile {
  format: string
  filename: string
  path?: string
  rel_path: string
  size_bytes: number
  path_count?: number
  colors?: string[]
  layers?: number
}

export interface RunResult {
  run_id?: string
  id?: string
  input_name: string
  input_rel_path?: string
  output_rel_dir: string
  thumb_before: string
  thumb_after: string
  heatmap_url?: string
  steps_applied: string[]
  recipe: Recipe
  qa: {
    score: number
    grade: string
    warnings: string[]
    metrics?: Record<string, number>
  }
  qa_score?: number
  palette?: { hex: string; rgb: number[]; cmyk: number[]; ratio: number }[]
  outputs: OutputFile[]
  size_before: number
  size_after: number
  duration_ms: number
  file_status?: string
  created_at?: number
  width_after?: number
  height_after?: number
}

export interface FileEntry {
  name: string
  rel_path: string
  origin_scope?: string
  origin_rel_path?: string
  is_dir: boolean
  size_bytes: number
  file_count?: number
  modified_at: number
  ext: string
}

export interface BrandingInfo {
  appName: string
  taglineId: string
  taglineEn: string
  version: string
  studio: string
  author: string
  instagramHandle: string
  instagramUrl: string
  email: string
  emailNote?: string
  license: string
  repository: string
}

export const DEFAULT_RECIPE: Recipe = {
  recipe_name: 'Default Cutout',
  mode: 'auto',
  pre_fix: {
    deskew: false,
    un_jpeg: false,
    moire_clean: false,
    signature_mode: false,
    corner_clean: false,
    corner_target: 'bottom-left',
    doc_scan: false,
    doc_preset: 'color_scan',
    doc_paper: 'original',
    doc_contrast: 1.25,
  },
  background: {
    anti_checkerboard: true,
    checker_tolerance: 24,
    remove_holes: true,
    checker_colors: [],
    ai_cutout: true,
    model: 'auto',
    alpha_matting: true,
    alpha_floor: 12,
    alpha_ceil: 242,
    edge_choke_px: 0,
    unwhite: true,
    defringe: true,
    tta_flip: false,
    white_remove_mode: 'off',
    white_color: '#FFFFFF',
    white_tolerance: 28,
    white_softness: 22,
    neon_glow: false,
    neon_cutoff: 18,
    neon_gamma: 0.85,
    neon_boost: 1.25,
    chroma_key: false,
    chroma_colors: [],
    chroma_tolerance: 48,
  },
  enhance: { auto_split: false, make_hd: false, upscale_engine: 'auto', scale: 2, face_restore: false },
  vectorize: { enabled: false, engine: 'vtracer', preset: 'logo_flat', hierarchical: 'stacked', sharp_typography: true, pre_clean: true, upscale_small: true, line_art: false, despeckle_px: 8 },
  finishing: {
    auto_trim: true,
    margin_px: 12,
    ratio: 'original',
    dpi: 300,
    bg_replace: '',
    sticker_border: false,
    sticker_width_px: 18,
    sticker_color: '#FFFFFF',
    sticker_cutline: true,
    white_underbase: false,
    underbase_choke_px: 2,
    halftone: false,
    halftone_dpi: 300,
    halftone_dot_size: 8,
    shadow: '',
    spot_separation: false,
    bg_gradient: false,
    bg_gradient_bottom: '#063A87',
    auto_layout: false,
    layout_template: 'pas_foto_3x4_4r',
    layout_cut_guides: true,
    watermark: '',
    security_watermark: '',
    censor_enabled: false,
    censor_mode: 'blur',
    censor_strength: 25,
    censor_boxes: [],
    exif_scrub: true,
  },
  export: { formats: ['png'], cmyk: false, target_kb: 0 },
}

export function formatBytes(bytes: number): string {
  if (!bytes) return '0 B'
  const u = ['B', 'KB', 'MB', 'GB']
  const i = Math.min(u.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)))
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${u[i]}`
}
