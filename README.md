<div align="center">

[![Bahasa Indonesia](https://img.shields.io/badge/🇮🇩_Bahasa_Indonesia-AKTIF-00E65A?style=for-the-badge)](README.md)
[![English](https://img.shields.io/badge/🇬🇧_Read_in_English-Switch-B026FF?style=for-the-badge)](README.en.md)

<br />

<img src="docs/assets/hero-banner-v1.1.jpg" alt="OnlyMage v1.1 by RORYROCKINLAND" width="100%" />

<br />

# OnlyMage v1.2

**Local-First AI Remove Background • Color-to-Alpha Anti-Halo • Magic Wand Touch-Up • Anti Fake-Checkerboard • Neon Glow Extract • Document Scanner • Pas Foto Studio • Make HD • Vector SVG & Print Suite**

*100% Lokal • Tanpa API Berbayar • Privasi Penuh • Web UI Panel + MCP Server + CLI + PWA • **Lisensi MIT***

[![Version](https://img.shields.io/badge/Version-1.2.0-00E65A.svg?style=for-the-badge)](BRANDING.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-B026FF.svg?style=for-the-badge)](LICENSE)
[![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10--3.12-00E65A.svg?style=for-the-badge&logo=python&logoColor=black)](https://www.python.org/)
[![React + Vite](https://img.shields.io/badge/React-Vite%20%2B%20TS-B026FF.svg?style=for-the-badge&logo=react&logoColor=white)](frontend/)
[![MCP Ready](https://img.shields.io/badge/MCP-Ready-00E65A.svg?style=for-the-badge)](backend/app/mcp_server.py)
[![Zero API Cost](https://img.shields.io/badge/API%20Cost-Rp%200%20%2F%20Offline-B026FF.svg?style=for-the-badge)](#fitur-lengkap-v12)

Dibuat dan dirancang oleh **RORYROCKINLAND** — **Rory Prayana**  
[Instagram @roryrockinland](https://instagram.com/roryrockinland) • [Install Otomatis](#-instalasi-otomatis-git--requirements) • [Tutorial Cepat](#-tutorial-singkat) • [Integrasi AI (MCP)](#-integrasi-ai-mcp-server)

</div>

---

<p align="center">
  <img src="docs/assets/features-showcase.jpg" alt="OnlyMage 4-in-1 Showcase: Anti-Checkerboard, Make HD, Vector SVG & Die-Cut Sticker" width="100%" />
</p>

## Kenapa OnlyMage v1.1?

Tidak perlu lagi bolak-balik ke **remove.bg**, **Vectorizer.ai**, **Upscayl/Remini**, **CamScanner**, **Photoshop**, maupun **CorelDRAW**. **OnlyMage** menyatukan semuanya dalam **1 aplikasi lokal cepat, gratis selamanya, dan tanpa watermark**:

> **Upload → Auto-Detect / Dropdown & Checkbox → `TERAPKAN` → Preview + Snapshot `v1/v2/v3` → `DOWNLOAD`**

---

## Bukti Nyata Engine Anti Fake-Checkerboard

<p align="center">
  <img src="docs/assets/checkerboard-proof.png" alt="Real OnlyMage Engine Proof: Anti Fake-Checkerboard + Hole Hunter" width="100%" />
</p>

*Lubang tengah berisi kotak-kotak palsu ikut bersih sempurna, sementara ring putih di dalam objek tetap **terlindungi** tidak ikut bolong!*

---

## Fitur Lengkap v1.2

| Kategori | Fitur & Keunggulan |
|---|---|
| **Cutout & Anti-Halo *(Upgrade v1.2 Pro!)*** | **Smart AI Router 1024px** (`BiRefNet Lite` MIT, `IS-Net General` Apache-2.0, `BEN2 Base` MIT, `Silueta`, `U²-Netp`) + **Letterbox Aspect-Ratio Preserve** + **Auto-ROI Zoom-In Pass (2×–3× resolusi efektif, 0 RAM ekstra)**, **True Foreground–Background Linear Unmixing**, **Resolution-Adaptive Color-Aware Fast Guided Filter** (hemat RAM 69%), **Local Hair Strand Recovery & Trimap Color-Affinity**, **Enclosed Background-Gap Cleaner** (celah lengan/gagang/huruf), **Ghost-Blob Purge**, **Profil Tepi Adaptif (Foto/Rambut vs Logo)**, **Mode Presisi Tinggi Flip-TTA**, **Zero-Residue Cutout→Vector Sanitizer**, **Color-to-Alpha White Unmixing** (*Hapus Putih Luar & Celah Teks* atau *Hapus Semua Putih DTF*), **Deteksi Logo/Stiker Putih Otomatis (Banner 1-Klik)**, **Indikator Halo Putih + Tombol Bersihkan**, **Slider Live (tanpa re-run AI)**, Chroma Key + **Anti Fake-Checkerboard 4 Lapis + Hole Hunter** |
| **Sentuh Akhir Instan *(Upgrade v1.2 Pro!)*** | **Wand LAB** (CIE LAB 8-arah + *preview overlay* + *feather* 0–6px + *Color-to-Alpha unmix*), **Wand Global**, **Lasso Bebas** & **Lasso Poligon** (*Hapus Dalam / Pertahankan / Pulihkan*), **Smart Hand (`Smart Select`)** 1-klik objek (GrabCut lokal + siap MobileSAM/SAM2 ONNX *lazy-load*), **Kuas Hapus / Pulihkan** ber-*feather* dengan interpolasi halus, **Zoom & Pan**, **Undo**, & **Simpan langsung ke PNG** tanpa membebani RAM server |
| **Neon / Glow Extract** | Fisika cahaya aditif (*Unscreen / Unmultiply*): hapus latar hitam/marun sambil menyimpan **inti garis neon + pendaran glow semi-transparan**, slider *Cutoff/Aura/Boost*, + **`.PSD` 2 layer (`Neon Core` + `Neon Glow Aura`)** |
| **Scan Dokumen Lokal** | Ala *CamScanner* tanpa upload cloud: auto perspective flatten, hapus bayangan HP & kertas kuning, preset **`Color Scan` / `Grayscale` / `B&W Ultra-Crisp`**, fit **`A4 / F4 / Letter / KTP`** |
| **Pas Foto & Ganti Warna** | 1-klik warna resmi **Merah (`#DB1514`)**, **Biru (`#0B5ED7`)**, **Putih**, **Abu-Abu**, Color Picker bebas, **Gradient Studio**, & lembar cetak **`4R` (`2×3`, `3×4`, `4×6`)** |
| **Tata Ulang & Multi-Page** | Susun **KTP depan/belakang ukuran asli (`85.6×54mm`)** di A4, Grid `2/4/6/9`, **Gabung `PDF Multi-Page`**, & Gang-Sheet **`A4/A3/DTF`** |
| **Make HD & Vector SVG *(Selevel Vectorizer.ai!)*** | `Real-ESRGAN ncnn-vulkan` (tile adaptif aman VRAM) + `Lanczos4/Unsharp`, *Un-JPEG*, *Anti-Moiré*, **Corner Auto-Clean (`cv2.inpaint`)**, **Live Vector Playground** (preset **Geometric CAD**, slider *real-time* + `AbortController`, **Mode Wireframe/Outline** ala Illustrator, **Interactive SVG Palette Editor** klik ganti warna / sembunyikan layer), **YCrCb Chroma JPEG Cleaner**, **LAB Edge Snap (chunked hemat RAM)**, **2× Palette-Locked Supersampling**, **CAD SVG Geometry Engine** (*Bézier Flattening*, *Corner Un-Beveling*, *Axis Snap*, *Exact Circle/Ellipse Fitting*, *Z-Order-Safe Color Layer Grouping*), **Tight ViewBox Crop**, **Anti-Celah (`Seam Seal`)**, **Any-Color Backdrop Stripper**, **`VTracer`** Bézier warna, **`Potrace`/OpenCV** mono, *Sharp Typography*, *Recolor SVG*, & *Line-Art / Laser DXF* |
| **Raster / Halftone DPI** | Saat mencentang **Halftone / Raster Sablon**, langsung muncul pilihan **DPI Raster (`72 / 150 / 300 / 600 DPI`)** & ukuran titik! |
| **Kompres CPNS & Privasi** | **Target JPG `< 100KB / < 200KB (CPNS) / < 500KB / < 1MB / < 2MB`**, **Watermark Keamanan KTP**, **Sensor Data Sensitif / Censor Box (`Default: NONAKTIF [ ]`, Manual Drag-Box Blur/Pixelate/Hitam)**, & **Panic Clean** |
| **Admin/User Panel & Tahan Mati Listrik** | Direktori nyata `input/` (*Sebelum Edit*), `output/` (*Sesudah Edit*), `trash/` (*Restore aman*), **tombol `Buka di Explorer / Reveal`**, **SQLite `WAL` + `IndexedDB` (`Dexie.js`)** auto-save draft & crash recovery |
| **UX Dual Neon & PWA** | **Light (Putih + Hijau Neon `#00E65A`)** ↔ **Dark (Obsidian + Ungu Neon `#B026FF`)**, **efek seleksi teks glow neon**, **Contextual Mini-Sliders**, **Snapshot `v1/v2/v3`**, **Preset Logo/Sablon DTF**, **Help & Tutorial**, & **PWA Installable** |

---

## Format Export Lengkap (Termasuk `.PSD` & Solusi `.CDR`)

- **Raster:** `PNG` (`72/150/300/600 DPI`), `WebP`, `JPG` (+ **Target KB** CPNS/VISA), `TIFF` (opsi CMYK), `ICO` Favicon
- **Vektor & Percetakan:** `SVG` ber-layer + `_CUTLINE.svg`, **`PDF` Vektor & Multi-Page**, `DXF` (Laser/CNC)
- **Adobe Photoshop:** **`.PSD` Multi-Layer** native tanpa Photoshop (`Original`, `Background Warna`, `Shadow`, `Neon Core` + `Neon Glow Aura`, `Cutout Subject`, `Sticker Border`, `White Underbase`)
- **CorelDRAW:** Import langsung **`SVG` ber-layer / `PDF` Vektor** (100% kompatibel CorelDRAW X7–terbaru karena `.cdr` bersifat proprietary tertutup)
- **Paket & Dev:** `ZIP`, `Palette JSON + PNG Card`, `GIF Showcase`

---

## Instalasi Mudah & Mode Anti-Hang Windows

### 1. Installer `.exe` / Portable ZIP (2× Klik — Tanpa Python/Git/Node.js)
Unduh langsung dari halaman **GitHub Releases** (tersedia 2 varian):
- **`OnlyMage-Setup-1.2.0-Lite-win64.exe`** / `Portable-Lite.zip` — ukuran paling ringan (bawa `u2netp` + `silueta`), cocok kuota hemat. Bisa naik ke AI Pro 1024px lewat tombol 1-klik di Studio.
- **`OnlyMage-Setup-1.2.0-Pro-win64.exe`** / `Portable-Pro.zip` — **siap offline 100%** dengan model tajam **`IS-Net General 1024px`** (Apache-2.0) untuk foto, produk & logo!
- Tidak butuh hak Administrator (`PrivilegesRequired=lowest`).
- Saat Windows login *(jika **Auto-Startup** aktif)*, **System Tray + server lokal ringan + browser** langsung terbuka dalam mode **idle hemat memori** (tanpa jendela CMD hitam, 0 model preload, *lazy import*).

**Menu Klik Kanan System Tray:**
- **Buka OnlyMage (Browser)** *(atau klik kiri ikon tray)*
- **Server ON / OFF** — matikan server kapan saja untuk melepas port & RAM total
- **Auto-Startup ON / OFF** — sinkron dengan Registry `HKCU\Run` & tab **Doctor & Privasi**
- **Kosongkan RAM Model** — buang sesi ONNX & worker idle seketika
- **Buka Folder Hasil** / **Buka File Log**
- **Quit** — hentikan semua worker & server dengan bersih

### 1B. Installer Universal Semua Windows 10/11 (2× Klik dari Folder ZIP — Paling Mudah!)
Jika Anda mengunduh source/ZIP OnlyMage, cukup ekstrak lalu **klik 2× `INSTALL_WINDOWS.bat`** di folder utama:
- **Otomatis untuk semua Windows 10/11 (tanpa hak Admin):** otomatis mendeteksi & memasang **Python (`uv` / sistem)** dan **Node.js LTS (via `winget`)** bila belum terpasang.
- **Pilihan Profil Interaktif:** pilih langsung `[1] Ringan RAM 4–8 GB`, `[2] Tajam Pro 1024px (Direkomendasikan)`, atau `[3] Lengkap (Full)`.
- **Auto-Rebuild UI Terbaru:** otomatis mendeteksi pembaruan kode React (`frontend/src`) dan membangun `frontend/dist` agar tab baru (*Sentuh Akhir* & *Vector Playground*) langsung tampil tanpa masalah cache lama.
- **Shortcut Desktop Otomatis:** membuat shortcut **`OnlyMage Studio`** di Desktop dan menyiapkan **`START_ONLYMAGE.bat`** untuk sekali klik langsung jalan.

### 2. Install dari Source — Windows
```bat
git clone https://github.com/Roryrockinland/OnlyMage.git
cd OnlyMage
scripts\install.bat
scripts\start_tray.bat
```
- `scripts\install.bat` otomatis memakai `uv` atau fallback ke `python -m venv` + `pip --prefer-binary`, membangun `frontend\dist` jika Node.js tersedia, dan memasang model profil `lite` (`u2netp` ~4.6 MB).
- **Tips kualitas remove background jauh lebih bersih (rambut/produk/latar putih):**
  ```bat
  scripts\install.bat --standard
  ```
  *(atau download **`IS-Net General Use`** / **`BiRefNet General Lite`** dari tab **Model & Tools**).*
- **Auto-Startup Windows manual:** `scripts\enable_autostart.bat` (nonaktifkan: `scripts\disable_autostart.bat`).
- **Mode terminal klasik:** `scripts\start.bat` (bisa ganti port: `scripts\start.bat 8001`).

### 3. macOS / Linux
```bash
git clone https://github.com/Roryrockinland/OnlyMage.git
cd OnlyMage
chmod +x scripts/install.sh scripts/start.sh scripts/clone_and_install.sh scripts/enable_autostart.sh scripts/disable_autostart.sh
./scripts/install.sh
./scripts/start.sh
```
*(Gunakan `./scripts/install.sh --standard` untuk kualitas cutout lebih tajam, dan `./scripts/enable_autostart.sh` untuk auto-startup.)*

### 4. Manual dengan `pip` & Docker
```bash
pip install -r requirements.txt
cd backend && python -m app.cli doctor && python -m app.cli tray --open-browser
```
```bash
docker compose up --build
```

### Proteksi Anti-Hang & Performa Cepat
- **Isolated Worker Subprocess + Windows Job Object:** setiap job berjalan di proses terpisah dengan batas keras RAM & watchdog timeout (`150 dtk`), sehingga Windows Explorer, mouse, dan Task Manager **tidak pernah hang**. Setelah job selesai, worker langsung keluar & mengembalikan 100% RAM ke OS.
- **CPU Anti-Freeze:** `BELOW_NORMAL_PRIORITY_CLASS`, `allow_spinning=0`, batas `OMP/OPENBLAS/MKL` otomatis, dan *DirectML* iGPU dijadikan opt-in (`ONLYMAGE_USE_DIRECTML=1`) agar tidak memicu *GPU TDR freeze*.
- **Auto-Profile `Eco / Balanced / Pro`:** batas thread & resolusi menyesuaikan RAM komputer; `pymatting` dijadikan opsional (`pip install ".[matting]"` / `ONLYMAGE_ENABLE_PYMATTING=1`).
- **Hard Guard RAM & VRAM GPU + Loading Responsif:** batas keras VRAM CUDA (`gpu_mem_limit`) + otomatis *fallback* ke CPU bila OOM, *concurrency lock* anti-tabrakan job, Kaiming He *Fast Guided Filter* (puncak RAM foto 6MP turun 69%), indikator status RAM/GPU + tombol **Bebaskan RAM** di Studio, serta overlay loading persentase, durasi detik berjalan, tombol **Batal**, dan *HTTP polling fallback* 1 detik.
- **Cepat & Bersih Total:** *Fast Guided Filter* (O(N)), **Alpha Floor**, **Un-White / Defringe**, **Edge Choke**, **Disk Mask Cache LRU** (edit lanjutan tidak re-run AI), **Idle Auto-Unload**, dan **Progress WebSocket + tombol Batal**.

Buka **`http://127.0.0.1:8000`** → semua status RAM, profil, auto-startup, dan model terverifikasi di tab **Doctor & Privasi**.

---

## Integrasi AI (MCP Server)

Cukup salin prompt ini ke **Antigravity, Claude Code, atau Cursor** Anda:
```text
Tolong baca file AI_INSTALL.md di project OnlyMage ini, cek OS & GPU komputer saya,
install semua penunjang dari requirements.txt secara otomatis, daftarkan server MCP
OnlyMage ke client AI saya, dan jalankan test doctor.
```

Config lokal (`stdio`):
```json
{
  "mcpServers": {
    "onlymage": {
      "command": "/PATH/KE/OnlyMage/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/PATH/KE/OnlyMage/backend"
    }
  }
}
```

---

## ⚠️ PERINGATAN HUKUM KERAS — DILARANG MEMALSUKAN DOKUMEN

> **STOP — BACA DENGAN SEKSAMA SEBELUM MENGGUNAKAN ONLYMAGE:**
>
> **DILARANG KERAS** menggunakan **OnlyMage** (termasuk fitur *Scan Dokumen*, *Hapus Background*, *Pas Foto*, *Tanda Tangan*, *Auto-Layout KTP*, *Vectorize*, maupun *Editor Gambar*) untuk **memalsukan, memanipulasi, merekayasa, mengubah isi, atau membuat dokumen palsu dalam bentuk apa pun**, termasuk namun tidak terbatas pada **KTP, SIM, Paspor, KK, Ijazah, Surat Keterangan, Kontrak, Invoice, Bukti Transfer, Stempel, Tanda Tangan orang lain, atau Dokumen Resmi/Pemerintah/Hukum lainnya**.
>
> **Segala tindakan ilegal, penipuan, pencurian identitas, pelanggaran hak cipta, pemalsuan tanda tangan, maupun penyalahgunaan perangkat lunak ini sepenuhnya DILARANG** dan merupakan **tindak pidana berat** yang dapat dijerat **hukum pidana & perdata yang berlaku** (termasuk ketentuan pemalsuan surat/dokumen dalam **KUHP** dan **UU ITE** di Indonesia maupun hukum internasional terkait).
>
> **OnlyMage** hanya diperbolehkan untuk **pengolahan dokumen & gambar milik Anda sendiri yang sah** atau yang memiliki **izin resmi pemiliknya**. **Segala risiko, dampak, dan konsekuensi hukum sepenuhnya merupakan tanggung jawab pribadi pengguna — BUKAN tanggung jawab pembuat maupun developer software ini** (Rory Prayana / RORYROCKINLAND). Pengembang tidak mendukung, tidak mengizinkan, dan dibebaskan sepenuhnya dari segala tuntutan hukum atas penyalahgunaan oleh pengguna mana pun.

---

## Credits & Lisensi

- **Project:** **OnlyMage v1.1.0**
- **Creator & Designer:** **Rory Prayana** (**RORYROCKINLAND**)
- **Instagram:** [@roryrockinland](https://instagram.com/roryrockinland)
- **Email:** [roryjnr181@gmail.com](mailto:roryjnr181@gmail.com)
- **Lisensi:** [MIT License](LICENSE) — Copyright © 2026 Rory Prayana (RORYROCKINLAND)
- **Lisensi Model AI:** Default aman komersial (**MIT / Apache-2.0**: `BiRefNet`, `BEN2`, `IS-Net`, `Silueta`, `U²-Netp`). Model opsional non-komersial (`Bria RMBG 2.0`, CC-BY-NC 4.0) tidak dipasang default dan diberi label peringatan jelas.

Jika **OnlyMage** membantu kerja Anda, jangan lupa kasih **Star ⭐** di GitHub!
