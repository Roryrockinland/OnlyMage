# Blueprint Project: **OnlyMage** — Local AI Cutout, Anti-Checkerboard, Make HD & Vector Studio (Web UI + MCP + CLI)

> **Status:** Mulai Implementasi (Build Phase)  
> **Brand:** **OnlyMage** — Original prism-lens monogram icon (clean circular creator-badge vibe, bentuk orisinal berbeda)  
> **Creator / Credits:** Dirancang & dibuat oleh **RORYROCKINLAND** — **Rory Prayana** | Instagram: `@roryrockinland` | Email: *(editable di `brand.ts` / Credits)* | **Lisensi: MIT**  
> **Tema UI:** Default **Light (Putih + Hijau Neon `#00E65A`)** ↔ Toggle **Dark (Obsidian + Ungu Neon `#B026FF`)** + **Neon Glow Text Selection (`::selection`)** (bukan blok kotak biasa)  
> **Help & Tutorial:** Halaman **Help & Tutorial lengkap** terintegrasi di dalam Web UI (Panduan cepat, langkah demi langkah semua fitur, shortcuts, FAQ, MCP setup, & Credits).  
> **Folder Project:** `e:\project\background remover`  
> **Mode Utama:** **Localhost + GitHub (Open-Source Ready)** — *opsional deploy online (Docker / VPS / static WASM) kapan saja*  
> **Prinsip Utama:** 100% tanpa API eksternal berbayar, privasi penuh (data tidak keluar komputer), berfungsi menyeluruh **tanpa perlu membuka Photoshop atau CorelDRAW**, dapat dipakai lewat **Web UI, MCP Server, maupun CLI**.

---

## 1. Mengapa Pindah ke Localhost + GitHub Adalah Keputusan Tepat
Dibanding shared cPanel (yang membatasi RAM, CPU, tanpa GPU, dan timeout pendek), arsitektur **Localhost + GitHub** membuka kemampuan kelas profesional:
- **Kualitas AI jauh lebih tinggi** karena bisa memakai model lokal terbaik + deteksi otomatis hardware (**GPU NVIDIA CUDA / Apple Silicon MPS / Windows DirectML / CPU**).
- **Resolusi tinggi (4K / 8K) & batch ratusan file** tanpa takut server crash atau request timeout.
- **Mudah dipakai siapa saja** lewat GitHub: cukup `git clone` lalu jalankan `start.bat` (Windows), `start.sh` (macOS/Linux), atau `docker compose up`.
- **MCP lokal (`stdio`) super cepat & aman** untuk Antigravity, Claude Desktop, Cursor, dan AI client lainnya, plus opsi **Streamable HTTP**.
- **Bonus masa depan:** Karena frontend terpisah rapi, versi ringan *browser-only* (WASM) atau deployment VPS/cPanel tetap bisa ditambahkan belakangan tanpa membongkar arsitektur inti.

---

## 2. Arsitektur Besar (1 Core Engine → 3 Pintu Akses)

```text
                      ┌────────────────────────────┐
                      │   Web UI Studio (React)    │  ← Manusia / Desainer / Seller
                      ├────────────────────────────┤
  CORE ENGINE         │   MCP Server (stdio/HTTP)  │  ← AI Client (Antigravity, Claude, Cursor)
  (Python Local)  ◄───├────────────────────────────┤
  Tanpa API Luar      │   CLI & Watch Folder       │  ← Otomatisasi Percetakan / Batch Harian
                      └────────────────────────────┘
```

**Penyimpanan Lokal Bersih (Non-Destructive):**
- File asli **tidak pernah ditimpa**.
- Semua langkah edit (mask, toleransi checkerboard, recolor vector, border stiker, crop) disimpan sebagai **Recipe / Project JSON** sehingga bisa di-*undo*, *redo*, *reset*, dan diulang ke banyak gambar sekaligus (seperti *Photoshop Actions*).

---

## 3. Enam Pilar Fitur Mendalam (Pengganti Photoshop & CorelDRAW)

### Pilar 1 — Pro Cutout & Masking Engine *(Pengganti Select Subject / Pen Tool Photoshop)*
- **Multi-Model Tiering (Auto Hardware Detect + Transparansi Lisensi):**
  - *Fast / CPU Ringan:* `u2netp` / `silueta` (cepat untuk laptop standar).
  - *Pro All-Rounder (MIT — Aman Komersial):* **`BiRefNet` (General / Lite)** — pemenang akurasi struktur tajam untuk produk, objek umum, & resolusi tinggi.
  - *Pro Rambut & Bulu (MIT — Aman Komersial):* **`BEN2`** (*Background Eraser Network v2*) — memiliki *confidence-guided refiner network* khusus helai rambut tipis & bulu hewan.
  - *Opsional Non-Komersial:* **`Bria RMBG 2.0`** *(CC-BY-NC 4.0 — **tidak dijadikan default**, hanya opsi download terpisah dengan peringatan lisensi yang jelas).*
- **Alpha Matting & Edge Defringing:**
  - *Closed-form / Guided Filter / PyMatting* untuk helai rambut & tepi semi-transparan.
  - *Color Decontamination* untuk membuang halo warna sisa background (putih/hijau/abu-abu).
- **Interactive Smart Selection (Opsional Fase Lanjutan):**
  - Klik titik **Simpan (Hijau)** / **Buang (Merah)** berbantuan model segmentasi lokal (konsep *SAM2-lite*) untuk menyelamatkan area super rumit tanpa trace manual.
- **Mask Layer Refinement:** Erode/Dilate, Feather, Smooth, Restore/Erase brush, Magic Wand (Contiguous & Global).

### Pilar 2 — Surgical Anti Fake-Checkerboard *(Hapus Kotak-Kotak Palsu)*
Banyak gambar "PNG palsu" gagal diatasi AI biasa. Pipeline 4 lapis:
1. **Deteksi Grid Otomatis (FFT / Autokorelasi):** Mendeteksi ukuran kotak (mis. 8px, 10px, 12px, 16px, dll.) dan variasi grid rendah-kontras (putih+abu-abu, abu+abu tua, bahkan JPEG yang sudah pecah/noisy).
2. **Color Clustering + Flood Fill dari Tepi:** Membuang background luar tanpa memakan area putih/abu-abu **di dalam** subjek (baju putih, teks putih, mata, kilap produk).
3. **Interior Hole Hunter (Proteksi Subjek AI):** Mendeteksi celah tertutup (lubang huruf `O`, `A`, `R`, `B`, gagang cangkir, sela jari) yang ternyata masih berisi pola checkerboard, lalu menghapusnya bersih.
4. **Border Color Unmixing / Alpha Reconstruction:** Menghitung ulang nilai alpha di pixel perbatasan (*anti-aliasing*) supaya tepi mulus bebas bintik abu-abu saat ditempel ke latar gelap atau terang.
- Kontrol manual penyelamat: **Eyedropper warna kotak**, **slider Toleransi & Noise JPEG**, **preview latar kontras (Hitam / Neon Hijau / Merah)**.

### Pilar 3 — Pro Vectorize & Node Studio *(Pengganti CorelDRAW PowerTRACE)*
- **Pre-Processing Pintar (Kunci Anti-Pecah):**
  - **AI Super-Resolution Opsional** (lokal, mis. `Real-ESRGAN` / *anime-compact* atau *Lanczos+sharpen*) untuk memperbaiki gambar buram/kecil dari WhatsApp atau screenshot *sebelum* di-trace.
  - **Bilateral / Edge-Preserving Denoise** agar garis lengkung bersih dari bintik kompresi.
  - **Smart Color Quantization (Lab Color Space):** Menggabungkan warna hampir sama menjadi solid color supaya logo tidak berubah jadi ratusan potongan shape sampah.
- **Triple Tracing Engine (Gratis, Tanpa Paywall Vectorizer.ai):**
  - **VTracer (Rust → Python binding):** Engine default cepat & ringan di CPU; kurva Bézier warna mulus dengan pemotongan lubang (*hierarchical cutout*) rapi.
  - **Potrace:** Standar emas untuk logo hitam-putih, tanda tangan, cap/stempel, dan sketsa tinta.
  - **StarVector (`starvector-1b` / `8b`, Opsional Pro GPU):** Model AI multimodal (*Image-to-SVG*) yang menghasilkan **kode SVG semantik asli** (`<circle>`, `<rect>`, `<path>` bersih) — saingan serius Vectorizer.ai untuk ikon, logo, diagram, & tipografi!
- **Post-Processing & Cleanup Vektor:**
  - *Despeckle* (hapus otomatis shape mikro di bawah ukuran tertentu).
  - *Curve/Path Simplification* (mengurangi node berlebihan agar ringan dibuka di plotter/mesin cutting/Inkscape).
  - Optimasi file SVG (`scour` / `svgo`).
- **Built-in Mini Vector Inspector & Editor (Tanpa CorelDRAW):**
  - **Recolor Palette Interaktif:** Ubah warna per grup layer langsung di browser (mis. logo biru → emas dalam 1 klik).
  - **Show/Hide/Delete Shape Kecil** langsung dari canvas.
  - **Split-View Zoom Inspector (400%–800%):** Bandingkan sisi PNG asli (pecah) vs SVG hasil (tajam mulus) + statistik jumlah *path*, *nodes*, warna, & ukuran file.
  - **Catatan ekspektasi jujur:** Logo, ikon, tipografi, stiker, ilustrasi flat → tajam tanpa batas zoom. Foto realistis bergradasi halus → menjadi gaya *vector art / posterized* (tersedia preset `Logo / Flat`, `Ilustrasi Warna`, `Hitam-Putih / Sketsa`, `Poster Detail Tinggi`).

### Pilar 4 — Finishing, Print Prep & Stiker Studio *(Pengganti Finishing Photoshop/CorelDRAW)*
- **Auto-Crop / Trim Transparan** + margin/padding otomatis (`px`, `%`, atau **`mm/cm`**).
- **Ukuran Cetak & DPI Nyata:** Export PNG `72 / 150 / 300 DPI` (siap cetak spanduk, kaos DTF, kemasan, stiker).
- **Auto Die-Cut Sticker Border:** Membuat **garis kontur putih otomatis** dari alpha mask + opsional **layer cutline merah (SVG)** untuk mesin cutting plotter (*print & cut*)!
- **Effects Non-Destruktif:** Drop shadow halus, outer glow, stroke/outline warna custom.
- **Background Replacer:** Transparan, warna solid, gradient, blur latar asli, atau upload background custom.
- **Color Correction Ringan:** Brightness, Contrast, Saturation, Sharpness, Threshold (buat stempel/sablon 1 warna).
- **Multi-Format Export:** Lihat **Bagian 4B — Matriks Lengkap Format Export (termasuk PSD & CDR)** di bawah.

### Pilar 5 — Automation, Batch Queue & Watch Folder
- **Batch Processing:** Drag & drop puluhan/ratusan gambar → proses antrean paralel → download 1 file **ZIP** (PNG + SVG + PDF).
- **Recipe / Preset Actions:** Simpan kombinasi pengaturan (*contoh: "Preset Stiker DTF": Hapus Checkerboard → Trim → Border Putih 3mm → Export PNG 300 DPI + Cutline SVG*) dan jalankan 1 klik ke seluruh folder.
- **Watch Folder Mode (Opsional):** Masukkan file ke folder `workspace/input/` → aplikasi otomatis memproses dan menyimpan hasilnya ke `workspace/output/`.
- **CLI Lokal (`bgstudio`):** Bisa dipanggil dari terminal atau skrip lain.

### Pilar 6 — First-Class MCP Server (Siap Dipakai AI Client)
Mendukung **`stdio`** (lokal, latensi nol, tinggal daftarkan di config AI client) dan **Streamable HTTP** (jika ingin dipakai lintas aplikasi/jaringan lokal).

Daftar tools MCP yang dirancang:
| Tool MCP | Fungsi Utama |
|---|---|
| `inspect_image` | Cek dimensi, DPI, apakah punya alpha asli, deteksi otomatis *fake checkerboard*, jenis gambar (logo vs foto vs sketsa) |
| `remove_background` | Hapus background → PNG transparan (pilih model, matting, defringe, auto-crop) |
| `remove_checkerboard` | Pipeline khusus hapus kotak-kotak palsu + hole hunter + edge unmixing |
| `upscale_image` | *Make HD* — tingkatkan resolusi (`Real-ESRGAN` / `Swin2SR` + opsi Face Restore `CodeFormer`/`GFPGAN`) & bersihkan noise |
| `vectorize_image` | Ubah gambar → SVG / PDF vektor dengan preset & laporan jumlah path/ukuran |
| `recolor_svg` | Ubah palet warna pada SVG hasil trace |
| `add_sticker_outline` | Tambahkan border putih & layer cutline SVG siap cutting |
| `run_recipe` / `batch_process_folder` | Terapkan preset ke banyak file sekaligus |

Setiap tool mengembalikan **path hasil + laporan JSON terstruktur** (metrik kualitas, peringatan jika ada indikasi sisa halo/checkerboard, ukuran file sebelum/sesudah).

---

## 4. Rencana Teknologi & Library Penunjang

| Layer | Bahasa | Teknologi / Library | Peran |
|---|---|---|---|
| **Web UI Studio** | TypeScript | React, Vite, Tailwind CSS, Zustand (state & undo/redo), **Dexie.js / `idb` (IndexedDB)**, Lucide Icons | Antarmuka editor cepat, modern, responsif, & tahan crash/mati listrik |
| **Canvas Editor** | TypeScript | HTML5 Canvas / Konva (atau Fabric.js) + Pan/Zoom | Brush Erase/Restore, Magic Wand, Split Zoom SVG Inspector, Sticker Outline Preview |
| **Core Engine** | Python 3.10–3.12 | Pillow, `opencv-python-headless`, NumPy, SciPy, `scikit-image` | Deteksi FFT checkerboard, flood-fill, color clustering, defringing, DPI & resize |
| **AI Lokal (BG & Make HD)** | Python (ONNX / Vulkan) | `onnxruntime` (CPU/CUDA/DirectML), `pymatting`, **`BiRefNet`** (MIT), **`BEN2`** (MIT), `u2netp`, opsional `Bria RMBG 2.0` (non-komersial), **`Real-ESRGAN`** (`ncnn-vulkan` / ONNX — NVIDIA/AMD/Intel), **`Swin2SR`**, **`CodeFormer` / `GFPGAN`** (Face Restore), opsional `SAM2-lite` | Cutout tajam, rambut/bulu halus, & Make HD + restorasi wajah tanpa API |
| **Vectorize & Export** | Rust/Python | **`vtracer`**, `potrace` (opsional/fallback), **`StarVector`** (opsional AI SVG pro GPU), `scour` / `svgo`, `cairosvg` / `reportlab` (PDF vektor), `pytoshop` (PSD multi-layer), `ezdxf` (opsional DXF), Inkscape CLI (opsional EPS) | Tracing mulus/semantik, cleanup node, export SVG/PDF/PSD/EPS/DXF |
| **API & Streaming** | Python | FastAPI, Uvicorn, WebSockets / SSE | Progress real-time untuk batch & model download |
| **MCP Server** | Python | `mcp` SDK (FastMCP) | `stdio` & Streamable HTTP untuk AI client |
| **Packaging & Ops** | Script/Container | `uv` / `venv`, `start.bat`, `start.sh`, `Dockerfile`, `docker-compose.yml`, GitHub Actions (CI test) | Instalasi 1 klik & jaminan kualitas di GitHub |

---

## 4B. Matriks Lengkap Format Export (Termasuk PSD & CDR)

| Kategori | Format | Status | Keterangan Teknis & Kegunaan |
|---|---|---|---|
| **Raster & Transparansi** | **`PNG`** | Native (Wajib) | Lossless, full alpha transparan, metadata DPI nyata (`72/150/300/600 DPI`). |
| | **`WebP`** | Native (Wajib) | Transparan, ukuran kecil untuk website modern (lossless / lossy). |
| | **`AVIF`** | Native (Opsional) | Kompresi paling hemat untuk web modern + dukungan alpha. |
| | **`JPG / JPEG`** | Native (Wajib) | Tanpa transparan (untuk hasil yang sudah diganti background solid/gradient/custom). |
| | **`TIFF`** | Native (Direkomendasikan) | Lossless + alpha + DPI tinggi; siap workflow percetakan (opsional profil warna **CMYK** via ICC). |
| | **`ICO`** | Native (Bonus) | Favicon multi-ukuran otomatis (`16, 32, 48, 64, 128, 256 px`). |
| **Vektor & Cetak / Cutting** | **`SVG`** | Native (Wajib) | Kurva Bézier mulus, **ber-layer per warna + layer `CUTLINE` terpisah**, terbuka rapi di CorelDRAW, Illustrator, Inkscape, Figma, Canva, & browser. |
| | **`PDF` (Vektor)** | Native (Wajib) | Path vektor asli dengan ukuran cetak akurat (`mm/cm`) & layer cutline; standar emas kirim ke percetakan. |
| | **`EPS`** | Via Inkscape / Ghostscript CLI | Opsional jika CLI terpasang; format klasik pertukaran CorelDRAW & Illustrator. |
| | **`DXF`** | Native (`ezdxf`, Opsional) | Bonus untuk mesin laser cutting, CNC, dan plotter teknis. |
| **Adobe Photoshop** | **`.PSD`** | **Bisa! Native (`pytoshop`)** | **Multi-layer sungguhan** tanpa perlu membuka Photoshop! Struktur layer otomatis: `Original (Hidden)`, `Cutout Subject`, `Sticker Border`, `Shadow / Glow`, `White Underbase (DTF)`, `Cutline Guide`, `Background`. *(Bisa dibuka & diedit di Photoshop, Photopea, GIMP, Affinity Photo.)* |
| **CorelDRAW** | **`.CDR`** | **Tidak native** *(Solusi setara tersedia)* | Format `.cdr` bersifat *proprietary* tertutup milik Corel dan berubah tiap versi, sehingga **tidak ada library open-source stabil** untuk menulis `.cdr` modern secara langsung. **Solusi standar industri 100% kompatibel:** export **`.SVG` (ber-layer)** atau **`.PDF` Vektor** → tinggal *Import / Drag & Drop* ke CorelDRAW langsung jadi kurva siap edit node, ungroup, recolor, & cutting. *(Opsi khusus Windows jika CorelDRAW terpasang: konversi otomatis via COM/`win32com`.)* |
| **Bundle, Print & Dev** | **`ZIP`** | Native (Wajib) | Paket hasil batch (PNG + SVG + PDF + PSD sekaligus dalam satu arsip rapi). |
| | **`PDF` Gang-Sheet / Multi-Page** | Native (Wajib) | Lembar susun cetak siap A4 / A3 / meteran DTF (58×100 cm) lengkap dengan *crop mark* & layer cutline. |
| | **`SVG Sprite` & `JSON/CSS Palette`** | Native (Bonus Dev) | Gabungkan banyak ikon SVG jadi 1 file sprite + ekstrak palet warna HEX/RGB/CMYK ke CSS/JSON/kartu brand PNG. |
| | **`GIF / APNG` Showcase** | Native (Opsional) | Animasi singkat perbandingan Before/After untuk portofolio, katalog, atau README GitHub. |

### Detail Kejujuran Teknis `.PSD` & `.CDR`
- **Tentang `.PSD`:** Layer pixel (transparansi, nama layer, urutan, visibility, opacity, blend mode dasar, DPI) **100% bisa ditulis** dengan `pytoshop`. Keterbatasannya: *Smart Object*, *Live Layer Styles (`fx`)* ala Photoshop, dan *vector shape layer* kompleks disimpan sebagai **pixel layer terpisah** agar tetap aman dibuka di semua versi Photoshop/Photopea tanpa rusak.
- **Tentang `.CDR`:** Jangan memaksa konverter tidak resmi (seperti format `.cdr` kuno) karena sering merusak kurva Bézier & warna. Menggunakan **SVG ber-layer / PDF Vektor** jauh lebih akurat, bersih, dan langsung di-support penuh oleh CorelDRAW X7 hingga versi terbaru.
- **Catatan `.AI` (Adobe Illustrator):** File `.ai` modern pada dasarnya berbasis kontainer PDF; jadi **PDF Vektor** kita langsung bisa dibuka & diedit penuh di Adobe Illustrator.
- **Catatan Warna Percetakan (CMYK):** Default export adalah **sRGB** (paling akurat di layar). Untuk kebutuhan cetak offset/spanduk, tersedia opsi konversi warna ke **CMYK** pada `TIFF`/`PDF` menggunakan profil ICC lokal agar warna tidak meleset jauh saat dicetak.

---

## 4C. Katalog Lengkap Ide Lanjutan ("All-In Local Studio")
Semua ide di bawah **100% bisa dijalankan lokal tanpa API eksternal** dan dimasukkan ke backlog resmi project:

### A. Spesialis Percetakan, Sablon & UMKM
1. **DTF & Sticker Gang-Sheet Auto-Packer (*Nesting*):**
   Susun otomatis puluhan stiker/desain transparan ke satu lembar **A4 / A3 / A3+ / Roll DTF (58 cm × 100 cm)** serapat mungkin dengan jarak aman (*bleed/gap*), lalu export **PNG 300 DPI + PDF + SVG Cutline** siap cetak & potong.
2. **White Underbase & Choke Generator (Sablon DTF / Kaos Gelap):**
   Membuat layer tinta putih otomatis (*white underbase*) yang sedikit diperkecil (**choke 1–2 px**) supaya tinta putih tidak mengintip di tepi desain saat disablon, plus simpan otomatis ke layer `.PSD` / channel cetak.
3. **Halftone / Raster Sablon Generator:**
   Mengubah gradasi foto menjadi pola titik (*dot halftone* / *ordered dither*) siap sablon manual/plastisol/DTF.
4. **Auto Die-Cut Sticker Border + Cutline Layer:**
   Membuat garis kontur putih halus (*smooth rounded offset*) dari alpha mask + layer `CUTLINE` vektor merah/magenta terpisah.

### B. Spesialis Dokumen, Logo & Vektor Presisi
5. **Mode "Scan Tanda Tangan & Stempel dari Kertas":**
   Upload foto tanda tangan/cap di kertas (meski ada bayangan HP, kertas kekuningan, atau garis buku) → *adaptive illumination flattening* otomatis meratakan pencahayaan, membuang kertas & garis, menghasilkan **PNG transparan bersih + SVG tanda tangan** siap tempel di PDF/Word.
6. **Sharp Typography & Straight-Line Snap (Anti-Meleot untuk Logo):**
   Mode khusus logo/huruf yang menjaga sudut tajam (tidak jadi bundar saat di-trace), meratakan warna solid, serta opsi *line/angle snapping* (mengunci garis hampir lurus ke `0° / 45° / 90°`).
7. **Line-Art, Vinyl 1-Warna & Laser-Engrave Mode:**
   Ubah foto/sketsa menjadi garis vektor hitam-putih bersih (*outline / threshold / centerline*) untuk *cutting vinyl*, *laser engraving* (`SVG`/`DXF`), maupun buku mewarnai.
8. **Brand Color Palette Extractor:**
   Tarik otomatis kode warna dominan hasil vectorize (**HEX, RGB, CMYK**) → export sebagai **kartu palet PNG**, `JSON`, atau variabel CSS.

### C. Spesialis Seller Marketplace & Produktivitas
9. **Product Studio Mode:**
   Auto-center & auto-level produk, **Contact Shadow realistis** (bukan sekadar bayangan datar), *mirror floor reflection* halus, serta preset kanvas siap pakai (**Shopee, Tokopedia, Instagram 4:5/1:1, YouTube Thumbnail**).
10. **Quality Score & Artifact Heatmap (Auto-QA):**
    Engine memberi skor kualitas otomatis (`0–100`) dan menampilkan overlay sorotan warna jika mendeteksi: sisa pola checkerboard, halo tepi, resolusi kurang untuk cetak 300 DPI, atau jumlah *path* SVG terlalu padat.
11. **Copy-to-Clipboard Instan (`Ctrl+V` Ready):**
    Salin PNG transparan langsung ke clipboard OS — tinggal paste ke WhatsApp Web, Canva, Figma, Word, PowerPoint, atau Photoshop tanpa repot download-upload.
12. **Smart Privacy / EXIF Scrubber:**
    Opsi otomatis membersihkan metadata kamera/GPS saat export gambar untuk publikasi online, sambil tetap mempertahankan metadata **DPI cetak**.

### D. Arsitektur, Ekosistem & Kenyamanan GitHub
13. **Local Project Vault / Riwayat Edit (SQLite):**
    Menyimpan riwayat proyek, thumbnail, dan *Recipe JSON* secara lokal (bisa cari, beri tag, bandingkan v1 vs v2, *re-edit* kapan saja, bersihkan 1 klik).
14. **Custom Model Drop-In (`models/custom/`):**
    Cukup taruh file model `.onnx` apa saja buatan sendiri/komunitas ke folder `models/custom/`, otomatis terdeteksi & muncul di dropdown UI tanpa mengubah kode.
15. **Multi-Bahasa UI (`Bahasa Indonesia` & `English`):**
    Disiapkan sejak awal agar nyaman dipakai di Indonesia sekaligus siap go-global di GitHub.
16. **Integrasi Klik Kanan OS (Opsional Bonus Masa Depan):**
    Menu konteks Windows Explorer (*"Buka / Hapus BG di Local Studio"*) dan tray launcher ringan.
17. **Global Keyboard Shortcuts ala Aplikasi Desktop:**
    `Ctrl+Z / Ctrl+Y` (Undo/Redo), `Space + Drag` (Pan), `Scroll` (Zoom), `[` / `]` (Ukuran brush), `B` (Brush), `E` (Eraser), `W` (Magic Wand), `Ctrl+Shift+E` (Export cepat), `Ctrl+Shift+C` (Copy PNG transparan).

---

## 4D. Hasil Riset Pencarian Google (2025–2026) & Strategi "Booming" di GitHub

Berdasarkan pencarian terbaru untuk **"remove background"**, **"vectorize"**, dan **"make HD"**, berikut temuan utama yang langsung kita terapkan agar project ini punya daya tarik tinggi (*viral potential*) tanpa API dan Rp 0:

### 1. Temuan Kunci 3 Kata Kunci Utama
| Kata Kunci | Masalah User di Pasar | Senjata Open-Source Lokal Terbaik Kita |
|---|---|---|
| **`remove background`** | Banyak web gratis menurunkan resolusi / watermark, dan gagal di rambut halus atau *fake checkerboard*. | **`BiRefNet`** (MIT, produk & detail tajam) + **`BEN2`** (MIT, rambut & bulu) + **Pipeline Anti Fake-Checkerboard 4 Lapis**. *(RMBG 2.0 hanya opsional non-komersial).* |
| **`vectorize`** | **Vectorizer.ai** memaksa bayar mahal per download; trace jadul (Illustrator/Potrace lama) berat & warna acak. | **`VTracer`** (cepat di CPU, SVG warna rapi) + **`Potrace`** (monokrom tajam) + opsi **`StarVector`** (AI semantik SVG sejati, butuh GPU). |
| **`make HD`** | Web upscaler (Remini/Magnific/Topaz) mahal & penuh kredit; upscaler biasa merusak wajah jadi aneh. | **`Real-ESRGAN` (`ncnn-vulkan` ala Upscayl — jalan di GPU NVIDIA/AMD/Intel!)** + **`Swin2SR` / `UltraSharp`** (detail tajam) + **`CodeFormer` / `GFPGAN`** (khusus restorasi wajah agar natural). |

### 2. Killer Feature yang Bikin Orang Share di GitHub: **All-in-One Chain "HD → Cutout → Vector"**
Saat ini user harus membuka **3 aplikasi/website berbeda**:
- Website 1: *Make HD* (Upscayl / Remini)
- Website 2: *Remove Background* (remove.bg)
- Website 3: *Vectorize* (Vectorizer.ai) + *Editor* (Photoshop / CorelDRAW)

Project kita menggabungkan **ketiganya dalam 1 alur 1 klik** (mis. *"Foto WA buram di atas kotak-kotak palsu → Make HD → Hapus Checkerboard → Vectorize SVG → Border Stiker 3mm → Export PNG 300 DPI + SVG + PDF + PSD"*), **100% offline & gratis selamanya.**

### 3. Posisi GitHub & SEO Positioning
- **Target tagline:** *"Free, Local-First Alternative to remove.bg + Vectorizer.ai + Upscayl/Remini — With Anti-Checkerboard, PSD/SVG/DTF Export, Web UI & MCP Server."*
- **Demo Visual yang Langsung Menjual:** Siapkan 3 GIF/slider Before-After di bagian atas `README.md`:
  1. Rambut kusut & *fake checkerboard* → PNG transparan bersih.
  2. Foto kecil/buram → *Make HD* + Face Restore.
  3. Logo pecah → SVG zoom 800% tanpa pecah sedikit pun.
- **Zero-Friction Onboarding:** `start.bat` (Windows), `start.sh` (Mac/Linux), `uvx` (1 baris), dan `docker compose up`.

---

## 4E. Arsitektur Hybrid Cerdas: Tanpa API Tetap Pintar + Opsional AI/API + Install Lewat AI

### 1. Tiga Mode Kecerdasan (User Bebas Pilih)
| Mode | Butuh API? | Cara Kerja |
|---|---|---|
| **Mode 1 — 100% Lokal (DEFAULT)** | **Tidak (Rp 0)** | Semua engine (`BiRefNet`, `BEN2`, `Anti-Checkerboard`, `VTracer`, `Potrace`, `Real-ESRGAN`, `GFPGAN`, `StarVector` opsional) + rule engine visi komputer otomatis berjalan offline. |
| **Mode 2 — AI Lokal (Ollama / Vision LLM)** | **Tidak (Rp 0)** | Opsional sambungkan ke **Ollama** lokal (`qwen2.5-vl`, `llava`, dll.) untuk fitur pintar tambahan: *auto-rename file SEO, auto alt-text marketplace, saran komposisi, & keputusan preset cerdas*. |
| **Mode 3 — BYOK API Opsional (*Bring Your Own Key*)** | Opsional | User boleh memasukkan API key sendiri (Gemini / OpenAI / Anthropic / Replicate) sebagai *plugin* opsional (mis. untuk laptop super lemah yang butuh cloud fallback atau captioning produk otomatis). **Default mati — tanpa key apa pun semua fitur inti tetap 100% jalan.** |

### 2. Bisa Di-Installkan ke Pengguna Lewat AI yang Sudah Terpasang
Supaya orang awam pun bisa menyuruh AI mereka (*Antigravity, Claude Desktop, Claude Code, Cursor, Codex, dll.*) untuk memasang project ini secara otomatis:
- **Paket `uvx` Ready (`pyproject.toml` → PyPI):** 1 perintah langsung jalan tanpa ribet `venv`/`pip` manual:
  - Contoh config MCP: `"command": "uvx", "args": ["nama-project-mcp"]`
  - Contoh Claude Code CLI: `claude mcp add bgstudio -- uvx nama-project-mcp`
- **File `AI_INSTALL.md` + `llms.txt` di Root Repo:** Panduan khusus yang ditulis agar **AI agent** bisa langsung membacanya: cek OS & GPU user, jalankan instalasi, unduh model MIT yang cocok, daftarkan MCP ke config user, lakukan *self-test*, dan lapor siap pakai!
- **Bundled Agent Skill (`SKILL.md`):** Sertakan skill siap pakai di dalam repo supaya AI yang sudah terpasang langsung paham *kapan* harus memanggil `remove_checkerboard`, `remove_background`, `upscale_hd`, atau `vectorize_image`.
- **Kotak "Copy Prompt untuk AI Anda" di `README.md` & Web UI:**
  Contoh prompt 1 klik salin: *"Tolong baca `AI_INSTALL.md` di repo ini, install secara lokal sesuai spek PC saya, hubungkan sebagai MCP server, dan uji dengan 1 gambar contoh."*

---

## 4F. Ide Bonus Level Berikutnya (*Game-Changer* — 100% Lokal)
Tambahan ide kreatif yang sering luput di aplikasi serupa namun sangat dicari desainer, seller, percetakan, dan komunitas GitHub:

1. **Auto-Split Multiple Objects (*1 Gambar Banyak Stiker → File Terpisah!*):**
   Upload 1 lembar berisi 10–20 ikon/stiker/objek → deteksi otomatis tiap objek terpisah, *crop*, *auto-trim*, lalu export jadi file PNG/SVG satuan + 1 ZIP rapi.
2. **2×2 Model Arena (Bandingkan Model Sinkron):**
   Tampilkan hasil `BiRefNet` vs `BEN2` vs `u2netp` (atau `VTracer` vs `Potrace` vs `StarVector`) secara berdampingan dengan **pan & zoom sinkron** → tinggal klik pemenang terbaik lalu export.
3. **Perspective Deskew & 4-Corner Flatten:**
   Foto tanda tangan, logo papan, kartu nama, atau dokumen miring dari HP → deteksi 4 sudut otomatis (atau atur manual) → ratakan lurus *sebelum* hapus background / Make HD / vectorize.
4. **Smart Un-JPEG, Dering & Moiré Cleaner:**
   Membersihkan blok kompresi WhatsApp (8×8), bayangan *ringing* di sekitar huruf, dan pola garis *moiré* dari foto layar monitor agar hasil Make HD & Vectorize jauh lebih mulus.
5. **Chroma / Green-Screen & Multi-Color Key + Spill Suppression:**
   Hapus latar hijau/biru atau beberapa warna sekaligus (mis. putih + krem + bayangan abu) lengkap dengan penetralan pantulan warna di tepi kulit/rambut.
6. **Live Mockup Preview (Cek Hasil di Dunia Nyata):**
   Pratinjau instan hasil desain di atas **Kaos Hitam/Putih, Stiker Glossy, Tote Bag, Mug, Navbar Dark/Light Mode (untuk logo), dan Favicon Tab Browser** — 100% template lokal.
7. **1-Click Brand Logo Kit Generator (ZIP):**
   Dari 1 logo saja, otomatis hasilkan paket lengkap: versi warna transparan, **Monokrom Hitam**, **Monokrom Putih** (dark mode/watermark), **App Icon & Favicon Pack (`16–1024 px`)**, serta watermark transparan.
8. **Auto Background Harmonizer (Anti Kesan "Tempelan"):**
   Saat mengganti latar baru, otomatis tambahkan penyesuaian halus warna tepi (*rim tint*) dan *contact/ambient shadow* agar subjek menyatu natural.
9. **Spot Color Separation & Registration Marks (Sablon Manual!):**
   Pisah otomatis desain menjadi **1 file per warna (1 screen = 1 warna)** lengkap dengan tanda *registration cross (+)* untuk kebutuhan sablon manual multi-warna.
10. **Print Bleed, Crop Marks & Safe-Area Guide:**
    Tambahkan otomatis *bleed* (2–3 mm) dan *crop marks* standar percetakan offset agar desain tidak terpotong mesin potong.
11. **Batch Watermark & Brand Stamp:**
    Tempel watermark logo transparan (sudut atau pola diagonal) ke puluhan foto katalog sekaligus dengan template aturan nama file (`{nama}_cutout_300dpi.png`, `{nama}_cutline.svg`).
12. **Seamless Pattern / Tile Tester (`3×3`):**
    Cek apakah motif kain/packaging/kertas kado tersambung mulus tanpa patahan sebelum dicetak.
13. **Visual Pipeline Node Mode (Opsional Power User):**
    Mode rangkai blok sederhana (*Input → Deskew → Anti-Checkerboard → Make HD → Auto-Split → Vectorize → Gang-Sheet*) yang bisa disimpan sebagai JSON dan dibagikan di GitHub!
14. **Portable Mode & Tombol "Panic Clean" Privasi:**
    Seluruh data/model/cache tersimpan di 1 folder portabel (bisa dipindah ke USB/drive lain), plus 1 klik hapus semua file *temp* untuk dokumen rahasia (KTP, tanda tangan, NDA klien).
15. **`bgstudio doctor` (Self-Diagnostic Otomatis):**
    1 perintah untuk mengecek Python, GPU (CUDA/Vulkan/DirectML), RAM, status model, tools opsional (Inkscape/Ghostscript), dan koneksi MCP — sangat menekan bug/error instalasi di GitHub Issues!

---

## 4G. Desain UX Fungsional: Dropdown + Checkbox → Terapkan → Download
Agar seluruh fitur melimpah di project ini **tetap sederhana, cepat, dan tidak membingungkan** (bahkan untuk pemula), seluruh kontrol dirangkum dalam 1 alur kerja 4 langkah:

```text
[1. Upload Gambar / Folder]
        │
        ▼
[2. Pilih Preset & Pengaturan via DROPDOWN]
    • Mode Cepat: Otomatis / Produk / Rambut & Bulu / Logo / Tanda Tangan / Stiker DTF / Sablon Manual
    • Model Cutout: Auto / BiRefNet (MIT) / BEN2 (MIT) / u2netp (Ringan) / RMBG 2.0 (Opsional NC)
    • Engine Make HD: Mati / Real-ESRGAN (2×/4×) / Swin2SR / UltraSharp
    • Engine Vectorize: Mati / VTracer (Warna) / Potrace (Mono) / StarVector (GPU Pro)
    • Rasio & DPI Export: Asli / 1:1 / 4:5 / A4 / A3 / DTF 58×100cm • 72 / 150 / 300 / 600 DPI
        │
        ▼
[3. Centang CHECKBOX Fungsi yang Ingin Diterapkan (Multi-Select)]
    Pre-Fix & Cutout
      [ ] Luruskan Foto Miring (Perspective Deskew)
      [ ] Mode Scan Dokumen (CamScanner Lokal — Lurus, Bersih, Tajam)
      [ ] Tata Ulang & Rapikan Halaman (Auto-Layout / KTP / Pas Foto / Multi-Page)
      [ ] Bersihkan Kompresi WA / Noise / Moiré (Un-JPEG)
      [x] Hapus Kotak-Kotak Palsu (Anti-Checkerboard)
      [x] Remove Background (AI Cutout) + Defringe Halo
      [ ] Mode Neon / Glow Extract (Hapus Latar Gelap, Simpan Pendaran Cahaya!)
      [ ] Hapus Layar Hijau / Multi-Warna (Chroma Key)
      [ ] Pisah Banyak Objek Otomatis (Auto-Split)
    Peningkatan & Vektor
      [ ] Make HD (Upscale)
      [ ] Restorasi Wajah Natural (CodeFormer / GFPGAN)
      [ ] Vectorize ke SVG Tanpa Pecah
      [ ] Sharp Typography & Straight-Line Snap
      [ ] Mode Line-Art / Laser Engrave / Vinyl 1-Warna
      [ ] Pisah Warna Sablon Manual (Spot Color + Registration)
    Finishing & Cetak
      [ ] Auto-Crop / Trim + Margin/Padding
      [ ] Border Stiker + Layer Cutline SVG
      [ ] Ganti Warna Background / Pas Foto (Merah / Biru / Putih / Custom)
      [ ] White Underbase + Choke (DTF Kaos Gelap)
      [ ] Efek Halftone / Raster Sablon
      [ ] Contact Shadow / Drop Shadow / Harmonizer
      [ ] Susun Lembar Cetak (Gang-Sheet Auto-Packer)
      [ ] Watermark / Logo Kit / EXIF Privacy Scrub
        │
        ▼
[4. Klik Tombol Utama: TERAPKAN (Apply)]
    → Preview hasil + Before/After Zoom + 2×2 Arena + Live Mockup + Skor Kualitas (0–100)
        │
        ▼
[5. Centang CHECKBOX Format DOWNLOAD → Klik DOWNLOAD]
    [x] PNG Transparan   [ ] WebP   [ ] JPG   [ ] TIFF (CMYK opsional)   [ ] ICO
    [x] SVG Ber-Layer    [ ] PDF Vektor / Gang-Sheet   [ ] PSD Multi-Layer
    [ ] EPS (via Inkscape)   [ ] DXF (Laser/CNC)   [ ] Palet Warna (JSON/CSS/PNG)
    *(1 format terpilih = download file langsung; >1 format atau batch = otomatis ZIP rapi!)*
```

- **Fitur Bonus UX:** Kombinasi **Dropdown + Checkbox** yang sedang dipakai bisa disimpan menjadi **Preset Kustom** (*mis. "Stiker DTF Favorit Saya"*) dan dipanggil ulang dalam 1 klik, atau langsung disalin ke clipboard (`Ctrl+Shift+C`).

---

## 4H. Sistem Auto-Install Semua Penunjang (Zero-Pain Setup)
Saat project di-install (baik lewat `start.bat` / `start.sh`, `uvx`, Docker, maupun **di-installkan otomatis oleh AI agent** lewat `AI_INSTALL.md`), installer otomatis menangani **seluruh penunjang**:

1. **Runtime & Environment Otomatis (Tanpa Merusak Sistem User):**
   - Cek & pasang **`uv`** otomatis → otomatis menyediakan Python 3.11/3.12 di dalam `.venv/` terisolasi.
   - **Pre-built React UI (`dist/`)** disertakan pada rilis GitHub / paket Python → pengguna akhir **tidak wajib menginstall Node.js** hanya untuk menjalankan aplikasi! *(Node.js hanya dibutuhkan developer yang mau mengedit UI.)*
2. **Deteksi Hardware & Library Python Otomatis:**
   - Deteksi GPU (**NVIDIA CUDA / Apple Silicon MPS / Windows DirectML / CPU**) lalu otomatis install varian `onnxruntime` yang tepat.
   - Install otomatis semua penunjang inti: `fastapi`, `uvicorn`, `mcp`, `pillow`, `opencv-python-headless`, `numpy`, `scipy`, `scikit-image`, `pymatting`, `vtracer`, `scour`, `pytoshop`, `reportlab`, `cairosvg`, `ezdxf`, dll.
3. **Binary Portabel Otomatis (ke folder lokal `bin/`, tetap portabel tanpa ganggu PATH Windows):**
   - **`realesrgan-ncnn-vulkan`** (upscaler Make HD lintas GPU NVIDIA/AMD/Intel)
   - **`potrace`** (vectorize monokrom ultra-tajam)
   - Opsional: helper **Inkscape portable** (untuk export `.EPS`) jika user mencentang paket *Print Pro*.
4. **Profil Auto-Download Model AI (dengan Progress Bar, Resume & Verifikasi SHA-256):**
   - **Profil `Lite` (~50 MB):** `u2netp` + VTracer + Anti-Checkerboard + Potrace (cepat di semua laptop).
   - **Profil `Standard` *(Default)* (~300 MB):** **`BiRefNet-lite` (MIT)** + **`BEN2` (MIT)** + **`Real-ESRGAN`** + semua tool cetak/PSD/SVG.
   - **Profil `Full Studio` (Opsional GPU):** `BiRefNet Full` + `Swin2SR` + `CodeFormer/GFPGAN` (Face Restore) + **`StarVector`** (AI SVG pro).
   - *Transparansi jujur:* Paket sangat berat (`StarVector-8B`, `Inkscape`) & model **non-komersial** (`Bria RMBG 2.0`) **tidak dipaksa di awal** — bisa dicentang kapan saja di installer atau menu **Model Manager UI**.
5. **Verifikasi Akhir Otomatis:**
   - Installer otomatis menjalankan **`bgstudio doctor`** di akhir, menampilkan checklist hijau semua komponen, lalu langsung membuka **Web UI di browser** & menampilkan config **MCP siap pakai**.

---

## 4I. Desain Panel Pengguna / Admin (File Directory, Hapus & History)
Antarmuka dirancang rapi seperti **Admin / User Panel modern** (sidebar navigasi bersih, tabel/grid direktori file yang terpisah jelas antara **Sebelum Diedit** & **Setelah Diedit**, tombol aksi seperlunya tanpa penuh sesak, serta **History lengkap**).

### 1. Wireframe Tata Letak Panel Utama
```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│  [Logo] BG Studio Local          [🔍 Cari file/history...]    [ID/EN] [🧹 Clean] │
├─────────────────┬────────────────────────────────────────────────────────────────┤
│ NAVIGASI        │  STATISTIK CEPAT (Dashboard Header)                            │
│                 │  [ 12 File Masuk ]  [ 18 File Hasil ]  [ 34 History ] [ 240MB ]│
│ ▸ Studio Editor ├────────────────────────────────────────────────────────────────┤
│ ▸ File Manager  │  TAB:  [ 📁 Sebelum Edit (input/) ]  [ ✅ Sesudah Edit (output/) ] │
│   • Sebelum Edit│        [ 🕒 History Lengkap ]        [ 🗑️ Trash Sementara ]     │
│   • Sesudah Edit├────────────────────────────────────────────────────────────────┤
│ ▸ Batch & Cetak │  TOOLBAR RAPI (seperlunya saja):                               │
│ ▸ History Vault │  [ + Upload File ] [ Filter: Semua ▾ ] [ Urut: Terbaru ▾ ]     │
│ ▸ Preset Saya   │  [ ☐ Pilih Semua ] [ ▶ Proses Terpilih ] [ ⬇ ZIP ] [ 🗑 Hapus ] │
│ ▸ Model & Tools ├────────────────────────────────────────────────────────────────┤
│ ▸ MCP & AI      │  VIEW: [≡ List] [⊞ Grid]     Path: workspace / output / logo / │
│ ▸ Doctor / Info │  ────────────────────────────────────────────────────────────  │
│                 │  ☐ │ Thumb │ Nama File & Folder    │ Info      │ Skor │ Aksi   │
│ ─────────────── │  ──┼───────┼───────────────────────┼───────────┼──────┼─────── │
│ GPU: Ready ✓    │  ☐ │ [img] │ 📁 logo-toko/         │ 4 file    │  —   │ Buka 🗑│
│ Mode: 100% Lokal│  ☐ │ [img] │ logo_toko_cutout.png  │ 2048px 300│ 96 ✓ │ 👁 ⬇ 🗑│
│ Storage: 240 MB │  ☐ │ [svg] │ logo_toko_vector.svg  │ 42 KB ·18p│ 98 ✓ │ 👁 ⬇ 🗑│
│                 │  ☐ │ [psd] │ logo_toko_layer.psd   │ 6 Layer   │ 96 ✓ │ 👁 ⬇ 🗑│
│ [🗑 Bersihkan   │  ────────────────────────────────────────────────────────────  │
│  Cache / Temp]  │  Status: 2 file dipilih  •  Halaman 1 / 2                      │
└─────────────────┴────────────────────────────────────────────────────────────────┘
```

### 2. Struktur Direktori Nyata di Disk (Sinkron 1:1 dengan Panel)
```text
workspace/
├── input/                  ← Folder "Sebelum Diedit" (bisa buat subfolder per klien/proyek)
│   ├── _umum/
│   └── klien-a/
│       └── logo-awal.png
├── output/                 ← Folder "Sesudah Diedit" (otomatis terkelompok rapi per tanggal/nama)
│   └── klien-a/
│       └── logo-awal/
│           ├── logo-awal_cutout_300dpi.png
│           ├── logo-awal_vector.svg
│           ├── logo-awal_print.pdf
│           └── logo-awal_layered.psd
├── trash/                  ← Tong sampah sementara (bisa Restore sebelum hapus permanen!)
├── temp/                   ← Cache preview/heatmap (aman dibersihkan kapan saja)
└── vault.db                ← Database SQLite pencatat seluruh History & Metadata file
```

### 3. Daftar Tombol yang Diperlukan (Rapi, Minimalis & Fungsional)
| Lokasi | Tombol | Fungsi |
|---|---|---|
| **Header Atas** | `Search`, `ID/EN`, `Bersihkan Temp` | Cari file/history cepat, ganti bahasa, bersihkan cache |
| **Tab Sebelum Edit (`input/`)** | `+ Upload`, `Buat Folder`, `Edit di Studio`, `Hapus`, `Hapus Terpilih` | Kelola file mentah sebelum diproses; bisa hapus satuan maupun banyak sekaligus |
| **Tab Sesudah Edit (`output/`)** | `Lihat/Compare`, `Download`, `Download ZIP`, `Copy PNG`, `Edit Ulang`, `Hapus`, `Hapus Terpilih` | Kelola file hasil; buka di viewer/arena, unduh satuan/ZIP, atau hapus rapi |
| **Tab History Lengkap** | `Buka Hasil`, `Bandingkan (Before/After)`, `Terapkan Ulang Recipe`, `Simpan jadi Preset`, `Export Log CSV/JSON`, `Hapus History` | Audit penuh semua proses yang pernah dijalankan (meski file output sudah dihapus, log & *Recipe JSON* tetap bisa dicek!) |
| **Tab Trash Sementara** | `Restore`, `Hapus Permanen`, `Kosongkan Trash` | Pengaman agar tidak salah hapus file klien |
| **Modal Konfirmasi Hapus** | `Pindah ke Trash` *(Default aman)* / `Hapus Permanen` / `Batal` | Jelas memberi opsi: hapus file hasil saja, hapus file asli saja, atau hapus keduanya + log |

### 4. Informasi yang Dicatat di Tabel History Lengkap (`vault.db`)
- **Thumbnail Before & After** (kecil, cepat dibuka)
- **Nama File Asli & Folder Asal** (`input/...`) → **Folder/File Hasil** (`output/...`)
- **Waktu Proses** (tanggal & jam) & **Durasi** (mis. `1.4 dtk`)
- **Ringkasan Fungsi Dipakai** (badge ringkas: `Anti-Checkerboard` · `BiRefNet` · `Make HD 2×` · `VTracer SVG` · `PSD`)
- **Skor Kualitas (Auto-QA)** (`0–100`) & jumlah peringatan
- **Ukuran Sebelum vs Sesudah** (mis. `1.2 MB → 42 KB SVG`)
- **Status File Saat Ini** (`Tersedia`, `Di Trash`, atau `Sudah Dihapus Permanen`)
- **Aksi Cepat:** `Lihat`, `Compare`, `Ulangi Recipe`, `Download`, `Hapus`

### 5. Endpoint Tambahan Panel File Manager & History
- `GET /api/files?scope=input|output|trash&path=...` — Jelajah direktori & metadata
- `POST /api/files/folder` — Buat subfolder rapi di `input/` atau `output/`
- `DELETE /api/files` — Hapus satuan atau massal (opsi `mode=trash|permanent`)
- `POST /api/files/restore` — Kembalikan file dari `trash/`
- `GET /api/history` & `DELETE /api/history` — Cari, filter, export log, atau hapus entri history (satuan/massal)

---

## 4J. Dual-Layer Persistence & Crash Recovery (SQLite WAL + IndexedDB)
Supaya **history, file, draft edit, dan antrean batch benar-benar aman** saat internet mati, tab tertutup tak sengaja, maupun **mati listrik mendadak**, penyimpanan dirancang berlapis ganda:

### 1. Pembagian Peran Dua Lapis Penyimpanan
| Lapisan | Teknologi | Yang Disimpan | Keunggulan |
|---|---|---|---|
| **Layer 1 — Permanen (Disk Server Lokal)** | **SQLite (`WAL` mode + `synchronous=FULL`)** + **Atomic File Write** (`*.tmp → fsync → rename`) | Semua file asli (`input/`), file hasil (`output/`), seluruh log History, Recipe JSON, Preset, & status antrean batch | *Source of truth* utama, **tanpa batas kuota browser**, tahan korup saat listrik padam mendadak |
| **Layer 2 — Browser Lokal (Crash-Safe Mirror)** | **`IndexedDB` (via Dexie.js / `idb`)** + `navigator.storage.persist()` | **Auto-save draft aktif** (posisi pan/zoom, stroke brush mask, pilihan Dropdown + Checkbox, Undo/Redo stack), **mirror ringan History & Preset**, cache thumbnail WebP, & `pending_ops` | Tab tertutup / browser crash / reload → **pekerjaan langsung kembali utuh**, buka list super cepat tanpa internet |

### 2. Mekanisme Auto-Save & Recovery Otomatis
- **Auto-Save Draft (Debounced ~500 ms):** Setiap kali user mengubah Dropdown, mencentang Checkbox, atau menggambar brush Erase/Restore, state otomatis tersimpan ke `IndexedDB` (tanpa klik tombol save manual).
- **Checkpoint Batch per File:** Di SQLite, tiap 1 file selesai diproses → status langsung di-commit. Jika listrik padam di file ke-4 dari 10, file 1–3 sudah aman & terindeks di History.
- **Banner Pemulihan Otomatis saat Aplikasi Dibuka Ulang:**
  - Draft UI ditemukan di `IndexedDB`: *"Ditemukan editan terakhir yang belum selesai — **[Lanjutkan]** / **[Buang]**"*.
  - Job batch terputus di `SQLite`: *"3 dari 10 file selesai sebelum terputus — **[Lanjutkan Sisa 7 File]**"*.
- **Sinkronisasi 2 Arah (`IndexedDB` ↔ `SQLite`):** Memakai `UUID` + `updated_at` timestamp agar tidak pernah terjadi duplikat atau konflik.
- **Backup & Restore History:** Tombol **`Export Backup (JSON/DB)`** & **`Import Backup`** agar history + preset bisa diamankan ke drive lain / pindah PC.
- **Privasi Terjaga (`Panic Clean`):** Saat user menghapus file/history atau menekan *Panic Clean*, tersedia opsi membersihkan **SQLite/disk + IndexedDB sekaligus** supaya benar-benar bersih tanpa jejak.

> **Catatan teknis jujur:** File ukuran besar (PSD/TIFF/PNG 4K–8K & PDF cetak) disimpan penuh di **disk `workspace/` + SQLite** agar tidak membebani kuota browser, sedangkan **IndexedDB** menyimpan draft kerja, mask/undo aktif, thumbnail ringan, preset, dan mirror history — kombinasi paling aman, cepat, dan tahan mati listrik!

---

## 4K. Backlog Opsi Checkbox Baru (Dicatat — Belum Di-Coding)

### 1. `[ ] Mode Neon / Glow Extract` *(Hapus Latar Gelap, Simpan Splash Cahaya!)*
Untuk gambar lampu neon, api, petir, asap cahaya, magic VFX, atau tanda tangan glow di atas latar gelap/hitam/marun:
- **Tahap 1 — Dark Floor / Vignette Estimation:** Hitung warna dasar gelap tepi gambar lalu kurangi secara halus.
- **Tahap 2 — Light-to-Alpha (`Unscreen / Unmultiply`):** Area gelap → `alpha = 0%`, aura/splash neon → `alpha = 10%–70%` transparan halus, inti garis neon → `alpha = 100%`.
- **Tahap 3 — Color Unmixing:** Kembalikan warna cahaya murni agar tidak terlihat kusam/kecokelatan saat ditempel ke latar lain.
- **Slider Kontrol Ringkas:** `Cutoff Gelap`, `Kekuatan / Lebar Glow`, `Boost Neon`, + pembersih ikon sudut opsional.
- **Export Spesial:**
  - `.PSD` → otomatis 2 layer (`Neon Core` + `Neon Glow Aura`).
  - `.SVG` → garis inti vektor tajam + filter glow asli `<feGaussianBlur>`.

### 2. `[ ] Mode Scan Dokumen (CamScanner / Adobe Scan Lokal — Tanpa API)`
Mengubah foto HP dokumen/nota/KTP/formulir/buku (miring, kena bayangan tangan/HP, kertas kekuningan) menjadi **bersih & tajam seperti hasil mesin scanner**:
- **Tahap 1 — Deteksi 4 Sudut & Perspective Flatten:** Potong meja/lantai di sekitar kertas dan tarik lurus menjadi persegi rata (otomatis + opsi geser 4 titik sudut manual jika tepi kertas kurang kontras).
- **Tahap 2 — Shadow & Uneven Lighting Removal:** Membagi luminance dengan estimasi pencahayaan latar (*illumination normalization*) sehingga bayangan HP/tangan, lampu kuning, dan bintik kotor kertas hilang rata menjadi putih bersih.
- **Tahap 3 — 4 Preset Warna Scan:**
  - `Color Scan` *(KTP, stempel, invoice, tanda tangan warna)* — latar putih bersih, warna tinta & stempel tetap hidup.
  - `Grayscale Scan` *(dokumen resmi/arsip)* — halus & hemat ukuran.
  - `B&W Ultra-Crisp` *(teks kontrak/fotokopi)* — kontras tinggi, teks hitam pekat tajam.
  - `Original Flatten` *(hanya diluruskan tanpa ubah warna)*.
- **Tahap 4 — Micro-Deskew, Denoise & Penajaman Teks:** Luruskan kemiringan kecil teks (`1°–5°`), bersihkan bintik abu-abu kertas (*despeckle*), lalu tajamkan huruf agar nyaman dibaca & dicetak.
- **Tahap 5 — Fit Kertas Standar & Multi-Page PDF:** Otomatis pas ke **`A4`**, **`F4 / Folio`**, **`Letter`**, atau **`KTP / ID Card (85.6 × 54 mm)`** pada **300 DPI**, lalu export **`PDF`**, **`PDF Multi-Page`**, **`PNG`**, **`JPG`**, (+ opsional **OCR Searchable PDF** memakai *Tesseract* lokal jika dipasang).
- **Opsi Pengaman Privasi:** Saat memproses dokumen sensitif (KTP/kontrak/ijazah), tetap **100% lokal di PC Anda** tanpa upload ke cloud mana pun + bisa langsung pakai tombol *Panic Clean* setelah selesai.

### 3. `[ ] Mode Tata Ulang & Rapikan (Smart Auto-Layout Dokumen & Foto)`
Merapikan **foto dokumen berantakan, KTP depan-belakang, nota kecil, maupun kumpulan foto** menjadi 1 susunan halaman yang lurus, seragam, & siap cetak/kirim:
- **Multi-Item Split & Auto-Flatten:** 1 foto meja berisi banyak struk/kartu/foto → otomatis pisah per benda, potong pinggir, tarik lurus perspektif masing-masing.
- **Auto-Orientation (Tegak Otomatis):** Deteksi miring/terbalik (`90° / 180° / 270°`) agar teks & foto selalu tegak rapi (via analisis garis teks / opsional deteksi sudut OCR).
- **Template Penataan Otomatis (300 DPI):**
  - **`KTP / ID Card Studio`:** Susun otomatis **Depan & Belakang** sejajar rapi pada 1 lembar A4 ukuran fisik asli (`85.6 × 54 mm`).
  - **`Grid Dokumen / Foto`:** 1, 2, 4, 6, atau 9 item per halaman `A4 / F4 / Letter` dengan margin seragam, jarak rapi, & garis bantu potong tipis opsional.
  - **`Pas Foto & Print Foto`:** Preset otomatis `2×3`, `3×4`, `4×6`, `2R`, `3R`, `4R` (duplikat rapi siap cetak lab).
- **Seragamkan Pencahayaan Antar Halaman:** Saat menggabungkan banyak foto dari kondisi cahaya berbeda, otomatis samakan *white point*, kecerahan, dan kontras agar semua halaman terlihat berasal dari 1 scanner yang sama.
- **Manajer Urutan Halaman:** Geser *drag-and-drop* urutan halaman → export **`PDF Multi-Page`**, **`PNG` / `JPG`**, atau **`ZIP`**.
- **Catatan Jujur — Rekonstruksi Teks Editable (`.DOCX` / `Markdown`):** Jika yang diinginkan adalah **menata ulang isi teks & tabel dari foto dokumen menjadi teks yang bisa diedit**, itu **bisa secara lokal** lewat OCR (`Tesseract` / `PaddleOCR` — atau AI Vision lokal `Ollama` untuk hasil lebih pintar). Untuk dokumen tabel bertingkat/tulisan tangan rumit, tetap diperlukan pengecekan manual ringan setelah konversi.

### 4. `[ ] Mode Ganti Warna Background & Pas Foto Studio`
*(Catatan: di backend OnlyMage fungsi dasar `bg_replace` sudah ada — nanti tinggal kita lengkapi UI & fitur spesialis pas foto ini.)*
- **Tombol Preset 1 Klik Warna Resmi:**
  - **Merah Pas Foto** (`#DB1514` / `#CC0000`)
  - **Biru Pas Foto** (`#0B5ED7` / `#0052A5`)
  - **Putih Bersih** (`#FFFFFF` — paspor / visa / CV)
  - **Abu-Abu Studio** (`#E2E8F0`) + **Custom Color Picker (`HEX`)** & opsi **Gradient Halus Studio**
- **Hair Edge Defringe & Spill Removal (Anti Pantulan Warna Lama):**
  Saat mengubah latar merah → biru (atau sebaliknya), engine otomatis menetralkan sisa pantulan warna lama di helai rambut, bahu, & tepi telinga menggunakan `PyMatting` + *color decontamination* sebelum menempel warna baru.
- **Preset Ukuran Resmi Pas Foto (300 DPI) + Lembar Cetak:**
  - `2×3 cm`, `3×4 cm`, `4×6 cm` (auto-center posisi kepala & bahu).
  - Opsi **Susun ke Lembar Cetak Lab (`4R` / `A4`)** berisi beberapa duplikat + garis potong tipis → export `JPG` / `PNG` / `PDF` 300 DPI.
- **Export `.PSD` Terpisah:** Layer `Background Warna` dipisah di bawah layer `Cutout Subject` sehingga masih bisa diganti warnanya kapan saja.

## 4L. Ide Update Tambahan (Sangat Relevan & 100% Lokal)
1. **Smart Target File-Size Compressor (`< 200 KB` / `< 500 KB` / `< 1 MB`):**
   Sangat dicari di Indonesia untuk **upload CPNS, SSCASN, PPPK, VISA, beasiswa, & e-form**! Pilih batas maksimal (`100KB`, `200KB`, `500KB`, `1MB`, `2MB`) → OnlyMage otomatis mengoptimasi JPG/PDF/PNG tepat di bawah batas ukuran dengan kualitas tertinggi.
2. **Batch Pas Foto 1 Kelas / 1 Kantor:**
   Drop 30 foto → otomatis cutout, ganti latar **Merah/Biru/Putih**, samakan rasio **`3×4` / `4×6`**, samakan pencahayaan, dan susun ke lembar cetak `4R`/`A4` + file satuan `{nama}_3x4_biru.jpg`.
3. **Watermark Keamanan KTP/SIM (Anti Penyalahgunaan):**
   1 klik tempel teks diagonal transparan + tanggal otomatis (*mis. `"HANYA UNTUK VERIFIKASI KPR - 29/12/2026"`*) pada scan dokumen sensitif.
4. **Corner Auto-Clean & Spot-Heal Inpaint (`cv2.inpaint`):**
   Menghapus ikon pojok (seperti ikon Google Lens di screenshot!), stempel tanggal foto lama, atau debu/noda kecil di kertas dokumen.
5. **Sensor Data Sensitif / Censor Box (`Default: NONAKTIF [ ]`):**
   Tidak pernah mem-blur gambar secara otomatis tanpa dicentang. Saat diaktifkan tersedia **2 mode**:
   - **Manual *(Default & Paling Akurat)*:** User menarik kotak (*drag box*) tepat di area sensitif (NIK, nomor rekening, plat nomor, QR, tanda tangan) lalu memilih jenis sensor: **`Blur Halus`**, **`Pixelate / Mosaik`**, atau **`Kotak Hitam Solid`** + slider kekuatan.
   - **Semi-Otomatis *(Opsional)*:** Menandai kandidat area (wajah / angka panjang via OCR lokal jika aktif) dalam bentuk **kotak pratinjau** — user bebas geser/hapus kotak sebelum klik **`TERAPKAN`**.
   - **Non-Destructive:** File asli di `workspace/input/` tetap utuh; hapus centang = hasil langsung kembali normal.
6. **Smart Face-Level & Eye-Line Guide (Pas Foto Presisi):**
   Garis bantu otomatis posisi mata & ruang atas kepala (*headroom*) agar crop pas foto lurus & proporsional.
7. **Contextual Mini-Sliders (UI Tetap Bersih):**
   Slider detail (*Cutoff Gelap / Boost Neon*, *Kontras Scan*, *Color Picker Pas Foto*) **hanya muncul saat checkbox-nya dicentang**, sehingga panel utama tidak penuh sesak.
8. **Auto-Detect 6 Skenario (`Smart Route`):**
   Begitu gambar di-drop, `inspect_image` mengenali otomatis: *Fake Checkerboard*, *Neon/Glow*, *Dokumen/Kertas*, *Tanda Tangan*, *Logo Flat*, atau *Foto/Pas Foto* → tombol 1 klik **`Pakai Saran Otomatis`**.
9. **Interactive 4-Corner Drag Handles:**
   Jika warna kertas mirip meja sehingga auto-deskew meleset, geser manual 4 titik sudut langsung di atas gambar.
10. **Drag-and-Drop Multi-Page PDF Composer:**
    Susun urutan banyak foto dokumen hasil scan, putar per halaman, gabungkan ke 1 `PDF` rapi 300 DPI.
11. **Snapshot Compare (`v1`, `v2`, `v3`):**
    Bandingkan cepat percobaan *Merah vs Biru Pas Foto* atau *Glow tipis vs Glow tebal* sebelum download.
12. **Mode Installable Desktop Web App (PWA):**
    Klik *"Install OnlyMage"* di Chrome/Edge → terbuka sebagai jendela aplikasi desktop sendiri tanpa address bar.

---

## 5. Rancangan Struktur Repo GitHub (Bersih & Modular)

```text
background-remover/
├── README.md                  # Dokumentasi lengkap, demo GIF, tabel lisensi model, prompt install AI
├── AI_INSTALL.md              # Instruksi otomatis khusus AI agent (install, deteksi GPU, setup MCP, self-test)
├── llms.txt                   # Ringkasan arsitektur & cara pakai untuk crawler/AI assistant
├── skills/
│   └── bgstudio/SKILL.md      # Agent Skill siap pakai agar AI tahu alur tool terbaik
├── BLUEPRINT.md               # Dokumen perencanaan ini
├── LICENSE                    # Lisensi project (mis. MIT)
├── .gitignore                 # Abaikan folder models/, workspace/, __pycache__, node_modules, dist
├── docker-compose.yml         # Opsi 1 perintah via Docker
├── scripts/
│   ├── install.bat            # Auto-installer 1 klik Windows (uv, venv, binary bin/, model, doctor)
│   ├── install.sh             # Auto-installer 1 klik macOS/Linux
│   ├── start.bat              # Launcher 1 klik Windows (auto-install jika pertama kali + buka browser)
│   ├── start.sh               # Launcher 1 klik macOS/Linux
│   ├── fetch_binaries.py      # Unduh otomatis binary portabel (realesrgan-ncnn-vulkan, potrace, dll.) ke bin/
│   └── download_models.py     # Model Manager (profil Lite/Standard/Full + verifikasi SHA-256)
├── bin/                       # (di-.gitignore) Binary portabel lokal (tanpa ganggu PATH OS)
├── backend/
│   ├── pyproject.toml         # Dependency Python & CLI entrypoint `bgstudio`
│   ├── app/
│   │   ├── main.py            # FastAPI server + static serving build React
│   │   ├── api/               # Endpoint REST & WebSocket progress
│   │   ├── core/
│   │   │   ├── hardware.py    # Deteksi otomatis CUDA / MPS / DirectML / CPU
│   │   │   ├── inspect.py     # Auto-detect jenis gambar & fake checkerboard
│   │   │   ├── bg_remove.py   # Multi-model ONNX + alpha matting + defringe
│   │   │   ├── checkerboard.py# FFT grid detect + flood fill + hole hunter + unmixing
│   │   │   ├── upscale.py     # AI/Lanczos upscale & denoise
│   │   │   ├── vectorize.py   # Pre-process, VTracer/Potrace, despeckle, scour
│   │   │   ├── finishing.py   # Auto-trim, DPI, shadow, sticker border, cutline SVG
│   │   │   ├── recolor.py     # Editor palet warna SVG
│   │   │   └── recipes.py     # Sistem preset / batch / watch folder
│   │   └── mcp_server.py      # MCP Server (stdio & Streamable HTTP)
│   └── tests/                 # Automated tests + generator gambar test sintetis
├── frontend/
│   ├── package.json
│   └── src/
│       ├── components/        # Dropzone, CompareZoom, MultiBgPreview, CanvasTools, VectorPanel
│       ├── store/             # Undo/redo non-destructive & recipe state
│       └── pages/             # Studio, File Manager (input/output/trash), History, Batch, Presets, Models, MCP, Doctor
├── models/                    # (di-.gitignore) Cache model AI lokal
└── workspace/                 # (di-.gitignore) input/, output/, trash/, temp/, vault.db
```

---

## 6. Prinsip Kualitas & Etika Open-Source GitHub
1. **Repo GitHub tetap ringan:** Jangan commit file model AI (ratusan MB) ke Git. Gunakan `Model Manager` otomatis yang mengunduh model resmi ke `models/` sesuai pilihan user.
2. **Transparansi Lisensi Model:** Pisahkan dengan jelas model berlisensi **permissive/komersial** (MIT/Apache-2.0) vs model riset/non-komersial di README dan UI Model Manager agar aman dipakai pengguna GitHub.
3. **Suite Pengujian Otomatis (`tests/`):** Buat generator gambar uji sintetis (mis. logo huruf berlubang `O/A/B` di atas checkerboard 8px/12px/16px + artefak JPEG, gambar objek putih di atas kotak putih-abu) sehingga akurasi algoritma bisa diukur secara nyata, bukan sekadar tebak-tebakan.
4. **Tanpa API Tersembunyi & Tanpa Telemetri:** 100% berjalan lokal, transparan, dan mudah diaudit.

---

## 7. Roadmap Bertahap (MVP → Studio Lengkap)
- **Fase 1 — Core Engine & Benchmark:** `inspect`, `checkerboard`, `bg_remove` (ONNX ringan + opsi pro), `vectorize` (VTracer + Potrace + cleanup) + test suite sintetis & CLI.
- **Fase 2 — Backend FastAPI & MCP Server:** Bungkus seluruh engine jadi REST API + WebSocket progress + MCP (`stdio` & HTTP), lalu uji langsung dengan AI client.
- **Fase 3 — Web UI Studio (React):** Drag & drop, Auto-Detect 1 klik, Split-View Zoom Inspector (PNG vs SVG), Preview Multi-Background, Mini Canvas Editor (Erase/Restore/Magic Wand/Undo-Redo), Recolor SVG.
- **Fase 4 — Finishing & Workflow Pro:** Auto-trim & DPI cetak, Sticker Border + Cutline SVG, Preset/Recipe Actions, Batch ZIP, Watch Folder, Model Manager UI, halaman *Copy-Paste MCP Config*.
- **Fase 5 — Spesialis Cetak, Dokumen & Polish GitHub:** Gang-Sheet Auto-Packer (`A4/A3/DTF`), White Underbase + Choke & Halftone, Scan Tanda Tangan/Stempel, Product Studio (*contact shadow* & refleksi), Quality Score/Heatmap, SQLite History Vault, Multi-bahasa (`ID/EN`), Interactive point-prompt (opsional `SAM2-lite`), AI Upscaler opsional, Custom Model Drop-In, `start.bat`/`start.sh`, `Dockerfile`, README + demo GIF, GitHub Actions CI.

---

## 8. Catatan Peran & Kontribusi Gemini (Jelas & Transparan)
1. **Build Time — Engineer & Arsitek Penuh:**
   Gemini merancang arsitektur, menulis seluruh algoritma visi komputer (*anti-checkerboard*, matting, defringing, pre-processing vektor, DTF gang-sheet, white underbase, cutline SVG, export `.PSD`), membangun Web UI Studio, MCP Server, CLI, test suite, serta `AI_INSTALL.md`, `llms.txt`, & `SKILL.md`.
2. **Runtime via MCP — "Otak Creative Director" (Tanpa API Key di Dalam App!):**
   Saat MCP Server project ini dipasang ke **Antigravity / AI client** yang sudah Anda miliki, **Gemini langsung berperan sebagai AI pintar pengendali**: menganalisis gambar, memilih urutan pipeline paling tepat (*mis. inspect → hapus checkerboard → Make HD → vectorize → cek skor kualitas → ulangi dengan parameter lebih rapi bila perlu*), dan mengeksekusi semuanya **di PC lokal Anda**.
3. **Runtime di Web UI (Opsional BYOK Plugin):**
   Jika pengguna web ingin otomasi cerdas langsung di browser tanpa membuka AI client, mereka bisa memilih **Ollama lokal (Rp 0)** atau menempel **Gemini API Key sendiri (BYOK, default mati)**.
4. **Batas Jujur (100% Offline Murni):**
   Model Gemini **tidak dapat diunduh sebagai file offline** di folder `models/`. Jadi saat benar-benar offline tanpa internet & tanpa AI client, "otak AI" yang bekerja langsung adalah **model open-source lokal** (`BiRefNet`, `BEN2`, `VTracer`, `Potrace`, `StarVector`, `Real-ESRGAN`, `Swin2SR`, `CodeFormer`/`GFPGAN`, opsional `Ollama`) yang sudah dirancang & dikalibrasi oleh Gemini.

---

## 9. Daftar Cek Sebelum Mulai Coding (Fase 1)
- [ ] Spesifikasi PC lokal Anda (OS, RAM, dan apakah ada GPU NVIDIA/AMD/Apple Silicon)?
- [ ] Target utama pertama yang paling sering dipakai: **hapus checkerboard**, **remove BG foto/produk**, **vectorize logo/ilustrasi**, atau **preset stiker/cetak**?
- [ ] Apakah Anda ingin sekaligus menyiapkan **`Dockerfile`** sejak awal atau cukup **`start.bat` (Windows) + `start.sh`** dulu?
- [ ] Nama brand / nama repo GitHub yang diinginkan?
