import React, { useState } from 'react'
import {
  Award,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  HelpCircle,
  Instagram,
  Keyboard,
  Mail,
  Shield,
  Sparkles,
} from 'lucide-react'
import { OnlyMageLogo } from './OnlyMageLogo'
import type { BrandingInfo } from '../types'

interface Props {
  lang: 'id' | 'en'
  branding: BrandingInfo
  dark: boolean
}

const TUTORIALS_ID = [
  {
    id: 'quick',
    title: '1. Alur Cepat 4 Langkah (Pemula)',
    summary: 'Upload → Dropdown + Checkbox → Terapkan → Download',
    steps: [
      'Buka menu Studio Editor, lalu tarik & lepas (drag & drop) gambar PNG/JPG/WebP ke kotak upload.',
      'Pilih Mode Cepat di bagian Dropdown (misalnya "Otomatis Pintar", "Hapus Kotak-Kotak Palsu", atau "Logo HD → Vector SVG").',
      'Centang atau hapus centang fungsi apa saja di daftar Checkbox sesuai kebutuhan Anda.',
      'Klik tombol hijau/ungu besar TERAPKAN (APPLY), cek hasil pada slider Before/After atau tombol Preview Latar (Hitam/Putih/Hijau Neon/Merah).',
      'Centang format yang diinginkan di panel Download (PNG/SVG/PDF/PSD/dll.), lalu klik DOWNLOAD. Jika lebih dari 1 format, otomatis dikemas ZIP!',
    ],
  },
  {
    id: 'checkerboard',
    title: '2. Menghapus Background Kotak-Kotak Palsu (Fake PNG)',
    summary: 'Bersih sampai lubang huruf O, A, B tanpa melubangi baju putih!',
    steps: [
      'Pilih Mode Cepat "Hapus Kotak-Kotak Palsu (Anti-Checkerboard)".',
      'Pastikan checkbox "Hapus Kotak-Kotak Palsu" dan "Bersihkan Lubang Huruf O/A/B (Hole Hunter)" aktif.',
      'Klik TERAPKAN. OnlyMage otomatis mendeteksi ukuran petak (mis. 8px/12px/16px) via autokorelasi, melakukan flood-fill dari tepi, dan membersihkan celah tertutup.',
      'Ganti tombol preview latar ke Hitam dan Hijau Neon untuk memastikan tidak ada sisa bintik abu-abu.',
      'Jika objek memiliki tepi agak pucat, aktifkan juga checkbox "Defringe / Anti-Halo Tepi".',
    ],
  },
  {
    id: 'cutout',
    title: '3. Remove Background AI (BiRefNet / BEN2 / U²-Netp)',
    summary: 'Tanpa API berbayar, 100% lokal di komputer Anda',
    steps: [
      'Buka menu Model & Tools, lalu download model MIT pilihan Anda (direkomendasikan: BiRefNet Lite untuk produk/umum, BEN2 untuk rambut & bulu hewan, U²-Netp untuk laptop ringan).',
      'Di Studio Editor, pilih model tersebut di Dropdown "Model Cutout".',
      'Centang "Remove Background (AI Cutout)" + "Defringe / Anti-Halo Tepi".',
      'Gunakan tombol "Arena 2×2" jika ingin membandingkan hasil beberapa model secara berdampingan.',
      'Catatan: Jika belum sempat mendownload model ONNX, OnlyMage tetap bekerja menggunakan fallback segmentation lokal.',
    ],
  },
  {
    id: 'hd',
    title: '4. Make HD (Upscale 2× / 4×)',
    summary: 'Memperbaiki gambar kecil/buram sebelum cetak atau vectorize',
    steps: [
      'Pilih Dropdown "Make HD Scale" ke 2× atau 4×.',
      'Centang "Bersihkan Kompresi WA (Un-JPEG)" bila gambar berasal dari WhatsApp/Telegram.',
      'Centang "Make HD (Upscale & Tajamkan)".',
      'Untuk AI GPU super-resolution penuh lintas NVIDIA/AMD/Intel, jalankan scripts/fetch_binaries.py.',
    ],
  },
  {
    id: 'vector',
    title: '5. Vectorize ke SVG Tanpa Pecah (Pengganti CorelDRAW PowerTRACE)',
    summary: 'SVG kurva Bézier mulus, Recolor Palet & siap CorelDRAW/Illustrator',
    steps: [
      'Pilih Mode Cepat "Logo HD → Vector SVG".',
      'Untuk logo berwarna, gunakan Engine "VTracer" + Preset "Logo / Flat" dan aktifkan "Sharp Typography".',
      'Untuk tanda tangan/sketsa hitam-putih/stempel, gunakan Engine "Potrace" + Preset "Hitam-Putih / Sketsa".',
      'Gunakan tombol Zoom 400%–800% untuk memastikan tepi vektor tetap mulus tanpa pecah.',
      'Ganti warna logo lewat panel "Recolor SVG" di bawah kartu Auto-QA, lalu klik "Simpan SVG Baru".',
    ],
  },
  {
    id: 'sticker',
    title: '6. Stiker DTF, Cutline SVG & Raster / Halftone DPI',
    summary: 'Border putih otomatis, CUTLINE merah, White Underbase & pilih DPI raster',
    steps: [
      'Pilih Mode "Stiker DTF + Cutline + PSD" untuk mendapatkan PNG 300 DPI, *_CUTLINE.svg, serta .PSD multi-layer.',
      'Untuk efek raster/halftone sablon, centang "Efek Halftone / Raster Sablon (Pilih DPI)" lalu pilih kerapatan 72/150/300/600 DPI.',
      'Untuk sablon manual multi-warna, centang "Pisah Warna Sablon Manual (Spot Color)".',
    ],
  },
  {
    id: 'neon',
    title: '7. Mode Neon / Glow Extract (Hapus Latar Gelap, Simpan Splash!)',
    summary: 'Fisika cahaya aditif Unscreen/Unmultiply + 2 layer .PSD otomatis',
    steps: [
      'Pilih Mode Cepat "Neon / Glow Extract" atau centang "Mode Neon / Glow Extract (Simpan Splash)".',
      'Atur 3 mini-slider: Cutoff Gelap, Lebar Aura Glow, dan Boost Cahaya Neon.',
      'Jika ada ikon kecil di pojok screenshot (mis. ikon lens), centang "Bersihkan Ikon Sudut (Inpaint)".',
      'Export .PSD otomatis memisahkan 2 layer: "Neon Glow Aura" dan "Neon Core (Inti Garis)".',
    ],
  },
  {
    id: 'scan',
    title: '8. Scan Dokumen, Pas Foto, Tata Ulang KTP/4R & Target KB',
    summary: 'CamScanner lokal + Auto-Layout + Watermark KTP + Censor Box (Default OFF)',
    steps: [
      'Centang "Mode Scan Dokumen" → pilih Color Scan (KTP/stempel), Grayscale, atau B&W Ultra-Crisp + Fit Kertas.',
      'Untuk Pas Foto: centang "Ganti Warna Background / Pas Foto" → klik tombol Merah / Biru / Putih / Abu / Custom + Gradient opsional.',
      'Untuk KTP depan-belakang / Pas Foto 4R / Multi-Page PDF: gunakan dropdown "Tata Ulang / Auto-Layout" atau halaman Batch & Gang-Sheet.',
      'Untuk upload CPNS/SSCASN/VISA: pilih dropdown "Target JPG" (< 100 KB / < 200 KB / < 500 KB / < 1 MB).',
      'Sensor Data Sensitif (Censor Box) selalu NONAKTIF secara default. Centang hanya jika ingin menarik kotak Blur/Pixelate/Hitam di atas area rahasia.',
    ],
  },
  {
    id: 'files',
    title: '9. File Manager, Reveal in Explorer & History Anti Mati Listrik',
    summary: 'SQLite WAL + Atomic File Write + IndexedDB Mirror',
    steps: [
      'File mentah ada di "Sebelum Edit (input/)", hasil di "Sesudah Edit (output/)".',
      'Klik ikon folder tepat sebelum tombol tong sampah untuk langsung "Buka Folder / Reveal in Explorer".',
      'Hapus satuan maupun massal aman lewat opsi "Pindah ke Trash" (bisa di-Restore kapan saja).',
      'Draft kerja otomatis tersimpan di IndexedDB (~500 ms) sehingga aman saat reload atau mati listrik.',
    ],
  },
  {
    id: 'mcp',
    title: '10. Menghubungkan OnlyMage ke AI (MCP Server)',
    summary: 'Pakai Antigravity, Claude Desktop, atau Cursor tanpa API key tambahan',
    steps: [
      'Buka menu "MCP & AI" di sidebar.',
      'Salin snippet JSON config lokal atau prompt instalasi otomatis AI_INSTALL.md.',
      'AI Anda langsung dapat memanggil seluruh tools lokal OnlyMage secara otomatis.',
    ],
  },
]

const TUTORIALS_EN = [
  {
    id: 'quick',
    title: '1. Quick 4-Step Workflow (Beginner)',
    summary: 'Upload → Dropdown + Checkboxes → Apply → Download',
    steps: [
      'Open Studio Editor and drag & drop any PNG/JPG/WebP image into the upload box.',
      'Choose a Quick Mode from the Dropdown (e.g. "Smart Auto", "Remove Fake Checkerboard", or "HD Logo → Vector SVG").',
      'Check or uncheck any combination of functions in the Checklist.',
      'Click APPLY PIPELINE, inspect with the Before/After slider and 5 preview background swatches (Black/White/Neon Green/Red).',
      'Check the desired export formats (PNG/SVG/PDF/PSD/etc.) and click DOWNLOAD RESULT (multiple formats auto-bundle into ZIP!).',
    ],
  },
  {
    id: 'checkerboard',
    title: '2. Remove Fake Checkerboard Backgrounds (Fake PNG)',
    summary: 'Cleans O, A, B holes without punching holes through white shirts!',
    steps: [
      'Choose Quick Mode "Remove Fake Checkerboard".',
      'Keep "Remove Fake Checkerboard" and "Clean Enclosed Holes O/A/B (Hole Hunter)" checked.',
      'Click APPLY. OnlyMage detects tile size via autocorrelation, runs border flood-fill, and clears alternating enclosed holes.',
      'Switch preview background to Black and Neon Green to confirm zero gray residue.',
      'Enable "Defringe / Edge Anti-Halo" if edges still look slightly pale.',
    ],
  },
  {
    id: 'cutout',
    title: '3. Local AI Background Removal (BiRefNet / BEN2 / U²-Netp)',
    summary: 'Zero paid APIs — runs 100% locally on your computer',
    steps: [
      'Open Models & Tools and download your preferred MIT/Apache model (recommended: BiRefNet Lite for products, BEN2 for hair/fur, U²-Netp for light CPUs).',
      'Select it under the "Cutout Model" dropdown in Studio Editor.',
      'Check "Remove Background (AI Cutout)" + "Defringe / Edge Anti-Halo".',
      'Use "Arena 2×2" to compare multiple models side by side.',
      'Note: Even before downloading an ONNX model, OnlyMage works with built-in local fallback segmentation.',
    ],
  },
  {
    id: 'hd',
    title: '4. Make HD (2× / 4× Upscale)',
    summary: 'Restore blurry/small images before printing or vectorizing',
    steps: [
      'Set "Make HD Scale" to 2× or 4×.',
      'Check "Clean Compression / Noise (Un-JPEG)" for WhatsApp/compressed images.',
      'Check "Make HD (Upscale & Sharpen)".',
      'For full GPU super-resolution across NVIDIA/AMD/Intel, run scripts/fetch_binaries.py.',
    ],
  },
  {
    id: 'vector',
    title: '5. Crisp Vector SVG (CorelDRAW PowerTRACE Alternative)',
    summary: 'Smooth Bézier SVG curves, interactive palette recolor & print-ready',
    steps: [
      'Select Quick Mode "HD Logo → Vector SVG".',
      'For colored logos, use "VTracer" + "Logo / Flat" preset with "Sharp Typography".',
      'For signatures/sketches/stamps, use "Potrace" + "B&W / Sketch" preset.',
      'Zoom 400%–800% to verify crisp, infinitely scalable edges.',
      'Recolor vectors directly inside the "Recolor SVG" panel below Auto-QA and save a new SVG.',
    ],
  },
  {
    id: 'sticker',
    title: '6. DTF Stickers, CUTLINE SVG & Raster / Halftone DPI',
    summary: 'Die-cut white border, magenta CUTLINE, White Underbase & selectable DPI',
    steps: [
      'Select "DTF Sticker + Cutline + PSD" to get 300 DPI PNG, separate *_CUTLINE.svg, and multi-layer .PSD.',
      'When checking "Halftone / Screen Raster (Choose DPI)", select 72 / 150 / 300 / 600 DPI and base dot size.',
      'Check "Spot Color Screen Separation" for manual multi-screen printing plates with registration crosses.',
    ],
  },
  {
    id: 'neon',
    title: '7. Neon / Glow Extract (Remove Dark Backdrop, Keep Glow!)',
    summary: 'Additive light Unscreen/Unmultiply + automatic 2-layer .PSD',
    steps: [
      'Select "Neon / Glow Extract (Keep Aura)" mode or check the checkbox.',
      'Fine-tune the 3 contextual sliders: Dark Cutoff, Glow Aura Spread, and Neon Light Boost.',
      'If a screenshot has a tiny badge in the corner, check "Clean Corner Icon (Inpaint)".',
      '.PSD export automatically separates "Neon Glow Aura" and "Neon Core".',
    ],
  },
  {
    id: 'scan',
    title: '8. Document Scan, ID Photos, Auto-Layout & Target KB',
    summary: 'Local CamScanner + 4R/A4 Layouts + Security Watermark + Censor Box (OFF by default)',
    steps: [
      'Check "Document Scan Mode" → pick Color Scan (ID/stamps), Grayscale, or B&W Ultra-Crisp + page fit.',
      'For ID photos: check "Change Background Color / ID Photo" → pick Red / Blue / White / Gray / custom + optional soft gradient.',
      'For ID front/back on A4, 4R photo sheets, or Multi-Page PDFs: use "Auto-Layout Sheet" or Batch & Gang-Sheet → "Build Sheet".',
      'For strict upload portals: choose "Target JPG" (< 100 KB / < 200 KB / < 500 KB / < 1 MB).',
      'Sensitive Data Censor Box is strictly OFF by default. Check it only when you want to drag Blur/Pixelate/Black boxes manually.',
    ],
  },
  {
    id: 'files',
    title: '9. File Manager, Reveal in Explorer & Power-Loss-Safe History',
    summary: 'SQLite WAL + Atomic File Write + IndexedDB Mirror',
    steps: [
      'Raw files live in "Before Edit (input/)", outputs live in "After Edit (output/)".',
      'Click the folder icon right before the trash icon to "Open Folder / Reveal in Explorer".',
      'Deleting defaults safely to "Move to Trash" so you can restore files anytime.',
      'Active Studio drafts auto-save to IndexedDB (~500 ms) so reloads or power loss never wipe your work.',
    ],
  },
  {
    id: 'mcp',
    title: '10. Connect OnlyMage to AI (MCP Server)',
    summary: 'Use Antigravity, Claude Desktop, or Cursor with zero extra API keys',
    steps: [
      'Open "MCP & AI" in the sidebar.',
      'Copy the ready-to-use local JSON config or the AI_INSTALL.md auto-install prompt.',
      'Your AI client can immediately call all local OnlyMage tools directly.',
    ],
  },
]

const FAQS_ID = [
  { q: 'Apakah OnlyMage membutuhkan internet atau API berbayar?', a: 'Tidak! 100% pemrosesan inti berjalan lokal di PC Anda tanpa biaya API dan tanpa mengirim gambar ke server luar.' },
  { q: 'Kenapa foto realistis yang di-vectorize terlihat seperti poster?', a: 'Format SVG tersusun dari kurva & bidang warna solid. Untuk logo/ikon/tipografi hasilnya ultra tajam; untuk foto realistis gunakan PNG/TIFF 300 DPI + Make HD.' },
  { q: 'Bagaimana jika file penting tidak sengaja terhapus?', a: 'Gunakan opsi default "Pindah ke Trash (Aman)", lalu Restore kapan saja dari tab Trash Sementara.' },
  { q: 'Apakah hasil OnlyMage aman untuk komersial?', a: 'Ya! Kode berlisensi MIT dan model default (BiRefNet, BEN2, IS-Net, U²-Netp) berlisensi MIT/Apache-2.0. Hanya model opsional RMBG 2.0 yang non-komersial.' },
  { q: 'Apakah Panic Clean menghapus history browser?', a: 'Tidak! Panic Clean hanya membersihkan workspace/temp/, workspace/trash/, History SQLite, dan cache IndexedDB milik OnlyMage saja.' },
]

const FAQS_EN = [
  { q: 'Does OnlyMage require internet or paid APIs?', a: 'No! 100% of core processing runs locally on your PC with zero API fees and zero cloud uploads.' },
  { q: 'Why do realistic photos look posterized when vectorized?', a: 'SVGs are made of mathematical curves and flat fills. Logos/icons/typography stay razor sharp; for realistic photos use 300 DPI PNG/TIFF + Make HD.' },
  { q: 'What if I accidentally delete an important file?', a: 'The default "Move to Trash (Safe)" option keeps files recoverable anytime via the Restore button.' },
  { q: 'Is OnlyMage safe for commercial use?', a: 'Yes! The code is MIT-licensed and default models (BiRefNet, BEN2, IS-Net, U²-Netp) are MIT/Apache-2.0. Only the optional RMBG 2.0 download is non-commercial.' },
  { q: 'Does Panic Clean delete my browser history?', a: 'No! Panic Clean only clears OnlyMage temp/, trash/, SQLite history, and OnlyMage IndexedDB cache.' },
]

export const HelpPage: React.FC<Props> = ({ lang, branding, dark }) => {
  const t = (idText: string, enText: string) => (lang === 'id' ? idText : enText)
  const [openId, setOpenId] = useState<string>('quick')
  const tutorials = lang === 'id' ? TUTORIALS_ID : TUTORIALS_EN
  const faqs = lang === 'id' ? FAQS_ID : FAQS_EN

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="om-card p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-2 max-w-2xl">
          <div className="inline-flex items-center gap-1.5 text-xs font-bold px-2.5 py-1 rounded-full bg-[var(--accent-soft)] om-accent-text">
            <BookOpen className="w-3.5 h-3.5" /> {t('Pusat Bantuan & Tutorial Lengkap', 'Complete Help & Tutorial Center')}
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight">
            {t('Panduan Lengkap', 'Complete Guide to')} <span className="om-accent-text">{branding.appName}</span>
          </h1>
          <p className="text-xs sm:text-sm opacity-75">
            {t(
              'Pelajari cara menghapus background, anti-checkerboard, neon glow, scan dokumen, pas foto, Make HD, vectorize SVG, ekspor PSD/DTF, serta menghubungkan MCP ke AI Anda.',
              'Learn background removal, fake-checkerboard cleanup, neon glow extraction, document scanning, ID photos, Make HD, SVG vectorizing, PSD/DTF export, and MCP AI integration.'
            )}
          </p>
        </div>
        <OnlyMageLogo size={54} dark={dark} showText={false} />
      </div>

      <div className="space-y-2.5">
        <h2 className="text-sm font-extrabold uppercase tracking-wider opacity-70 flex items-center gap-2">
          <Sparkles className="w-4 h-4 om-accent-text" /> {t('Tutorial Fitur Langkah demi Langkah', 'Step-by-Step Feature Tutorials')}
        </h2>
        {tutorials.map((tut) => {
          const isOpen = openId === tut.id
          return (
            <div key={tut.id} className="om-card overflow-hidden">
              <button
                onClick={() => setOpenId(isOpen ? '' : tut.id)}
                className="w-full p-4 flex items-center justify-between gap-3 text-left hover:bg-[var(--surface)] transition"
              >
                <div>
                  <div className="font-bold text-sm">{tut.title}</div>
                  <div className="text-xs opacity-65 mt-0.5">{tut.summary}</div>
                </div>
                {isOpen ? <ChevronDown className="w-4 h-4 om-accent-text shrink-0" /> : <ChevronRight className="w-4 h-4 opacity-50 shrink-0" />}
              </button>
              {isOpen && (
                <div className="px-5 pb-4 pt-1 border-t border-[var(--border)] space-y-2">
                  {tut.steps.map((s, i) => (
                    <div key={i} className="flex items-start gap-2.5 text-xs leading-relaxed">
                      <CheckCircle2 className="w-4 h-4 om-accent-text shrink-0 mt-0.5" />
                      <span>{s}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>

      <div className="om-card p-5 space-y-3">
        <h2 className="text-sm font-extrabold flex items-center gap-2">
          <Keyboard className="w-4 h-4 om-accent-text" /> {t('Pintasan Keyboard & Tips Cepat', 'Shortcuts & Quick Tips')}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2 text-xs">
          {[
            ['Ctrl + V', t('Paste PNG hasil Copy ke Canva/WA/Word/PS', 'Paste copied PNG into Canva/WA/Word/PS')],
            [t('Slider Bawah', 'Bottom Slider'), t('Geser perbandingan Before / After', 'Slide Before / After comparison')],
            ['Zoom 400%–800%', t('Uji ketajaman SVG vs raster', 'Inspect vector SVG sharpness vs raster')],
            ['Light / Dark Switch', t('Putih+Hijau Neon ↔ Hitam+Ungu Neon', 'White+Neon Green ↔ Dark+Neon Purple')],
            [t('Seleksi Teks', 'Text Selection'), t('Efek teks glow neon (bukan blok datar)', 'Neon glow text selection (no flat block)')],
            [t('Pindah ke Trash', 'Move to Trash'), t('Penghapusan aman, bisa di-Restore', 'Safe deletion with Restore support')],
          ].map(([k, v]) => (
            <div key={k} className="p-2.5 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
              <div className="font-mono font-bold om-accent-text">{k}</div>
              <div className="opacity-75 mt-0.5">{v}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="om-card p-5 space-y-3">
        <h2 className="text-sm font-extrabold flex items-center gap-2">
          <HelpCircle className="w-4 h-4 om-accent-text" /> {t('FAQ & Pemecahan Masalah', 'FAQ & Troubleshooting')}
        </h2>
        <div className="space-y-3">
          {faqs.map((f, idx) => (
            <div key={idx} className="border-b border-[var(--border)] last:border-0 pb-3 last:pb-0">
              <div className="font-bold text-xs">{f.q}</div>
              <p className="text-xs opacity-75 mt-1 leading-relaxed">{f.a}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="om-card p-6 space-y-4 border-[var(--accent)]/50">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-bold om-accent-text">
              <Award className="w-4 h-4" /> {t('Credits & Lisensi Resmi', 'Official Credits & License')}
            </div>
            <h2 className="text-xl font-extrabold">{branding.appName} v{branding.version}</h2>
            <p className="text-xs opacity-80">
              {t('Dibuat dan dirancang oleh', 'Designed and created by')} <b className="om-accent-text">{branding.studio}</b> — <b>{branding.author}</b>
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[var(--accent-soft)] border border-[var(--accent)] text-xs font-extrabold om-accent-text">
            <Shield className="w-3.5 h-3.5" /> {t('Lisensi', 'License')} {branding.license}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <a href={branding.instagramUrl} target="_blank" rel="noreferrer" className="flex items-center gap-3 p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] hover:border-[var(--accent)] transition">
            <Instagram className="w-5 h-5 om-accent-text" />
            <div>
              <div className="font-bold">Instagram</div>
              <div className="opacity-75 font-mono">{branding.instagramHandle}</div>
            </div>
          </a>
          <a href={`mailto:${branding.email}`} className="flex items-center gap-3 p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] hover:border-[var(--accent)] transition">
            <Mail className="w-5 h-5 om-accent-text" />
            <div>
              <div className="font-bold">Email</div>
              <div className="opacity-75 font-mono">{branding.email}</div>
            </div>
          </a>
        </div>

        <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[11px] font-mono opacity-80 leading-relaxed">
          MIT License — Copyright (c) 2026 {branding.author} ({branding.studio}).<br />
          {t(
            'Gratis digunakan, dimodifikasi, dan dibagikan kembali dengan menyertakan atribusi hak cipta asli.',
            'Free to use, modify, and redistribute with the original copyright notice included.'
          )}
          <div className="mt-2 pt-2 border-t border-[var(--border)] opacity-75">
            {t('Didukung oleh ekosistem open-source lokal:', 'Powered by local open-source tools:')} BiRefNet (MIT), BEN2 (MIT), U²-Netp (Apache-2.0), PyMatting, VTracer, Potrace, Real-ESRGAN, FastAPI, React, Dexie.js (IndexedDB), & Model Context Protocol (MCP).
          </div>
        </div>
      </div>

      {/* Strict Legal & Anti-Forgery Notice */}
      <div className="om-card p-5 border-2 border-rose-500/70 bg-rose-500/5 space-y-2.5">
        <div className="text-sm font-extrabold text-rose-600 dark:text-rose-400 flex items-center gap-2 uppercase tracking-wide">
          <Shield className="w-4 h-4 shrink-0" />
          {t(
            'Peringatan Hukum Keras — Dilarang Memalsukan Dokumen',
            'Strict Legal Warning — Document Forgery Strictly Prohibited'
          )}
        </div>
        <p className="text-xs leading-relaxed opacity-95">
          {t(
            'DILARANG KERAS menggunakan OnlyMage untuk memalsukan, merekayasa, mengubah isi, atau membuat dokumen palsu dalam bentuk apa pun (KTP, SIM, Paspor, KK, Ijazah, Kontrak, Invoice, Bukti Transfer, Stempel, maupun Tanda Tangan orang lain). Segala tindakan ilegal, penipuan, pencurian identitas, dan penyalahgunaan aplikasi ini DILARANG sesuai ketentuan hukum pidana & perdata yang berlaku (termasuk KUHP & UU ITE).',
            'It is STRICTLY PROHIBITED to use OnlyMage to forge, fabricate, alter, counterfeit, or falsify any document (ID cards, driver licenses, passports, diplomas, contracts, invoices, bank receipts, official stamps, or another person’s signature). All illegal activities, fraud, identity theft, and unlawful misuse are strictly forbidden under applicable criminal and civil laws.'
          )}
        </p>
        <p className="text-[11px] font-semibold opacity-80">
          {t(
            'Hanya gunakan untuk dokumen/gambar milik sendiri yang sah atau dengan izin resmi pemiliknya. Segala risiko dan konsekuensi hukum sepenuhnya adalah TANGGUNG JAWAB PENGGUNA, bukan pembuat maupun developer software ini.',
            'Use ONLY on your own lawful files or with explicit owner permission. ALL risks and legal consequences are the SOLE RESPONSIBILITY OF THE USER, NOT the creator or developer of this software.'
          )}
        </p>
      </div>
    </div>
  )
}
