<div align="center">

[![Bahasa Indonesia](https://img.shields.io/badge/🇮🇩_Bahasa_Indonesia-AKTIF-00E65A?style=for-the-badge)](README.md)
[![English](https://img.shields.io/badge/🇬🇧_Read_in_English-Switch-B026FF?style=for-the-badge)](README.en.md)

<br />

<img src="docs/assets/hero-banner-v1.1.jpg" alt="OnlyMage v1.1 by RORYROCKINLAND" width="100%" />

<br />

# OnlyMage v1.1

**Local-First AI Remove Background • Anti Fake-Checkerboard • Neon Glow Extract • Document Scanner • Pas Foto Studio • Make HD • Vector SVG & Print Suite**

*100% Lokal • Tanpa API Berbayar • Privasi Penuh • Web UI Panel + MCP Server + CLI + PWA • **Lisensi MIT***

[![Version](https://img.shields.io/badge/Version-1.1.0-00E65A.svg?style=for-the-badge)](BRANDING.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-B026FF.svg?style=for-the-badge)](LICENSE)
[![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10--3.12-00E65A.svg?style=for-the-badge&logo=python&logoColor=black)](https://www.python.org/)
[![React + Vite](https://img.shields.io/badge/React-Vite%20%2B%20TS-B026FF.svg?style=for-the-badge&logo=react&logoColor=white)](frontend/)
[![MCP Ready](https://img.shields.io/badge/MCP-Ready-00E65A.svg?style=for-the-badge)](backend/app/mcp_server.py)
[![Zero API Cost](https://img.shields.io/badge/API%20Cost-Rp%200%20%2F%20Offline-B026FF.svg?style=for-the-badge)](#fitur-lengkap-v11)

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

## Fitur Lengkap v1.1

| Kategori | Fitur & Keunggulan |
|---|---|
| **Cutout & Anti-Checkerboard** | **`BiRefNet Lite` (MIT)**, **`BEN2 Base` (MIT — rambut/bulu)**, `IS-Net`, `U²-Netp`, `PyMatting`, Chroma Key, Defringe anti-halo, & **Anti Fake-Checkerboard 4 Lapis + Hole Hunter** |
| **Neon / Glow Extract *(Baru!)*** | Fisika cahaya aditif (*Unscreen / Unmultiply*): hapus latar hitam/marun sambil menyimpan **inti garis neon + pendaran glow semi-transparan**, slider *Cutoff/Aura/Boost*, + **`.PSD` 2 layer (`Neon Core` + `Neon Glow Aura`)** |
| **Scan Dokumen Lokal *(Baru!)*** | Ala *CamScanner* tanpa upload cloud: auto perspective flatten, hapus bayangan HP & kertas kuning, preset **`Color Scan` / `Grayscale` / `B&W Ultra-Crisp`**, fit **`A4 / F4 / Letter / KTP`** |
| **Pas Foto & Ganti Warna *(Baru!)*** | 1-klik warna resmi **Merah (`#DB1514`)**, **Biru (`#0B5ED7`)**, **Putih**, **Abu-Abu**, Color Picker bebas, **Gradient Studio**, & lembar cetak **`4R` (`2×3`, `3×4`, `4×6`)** |
| **Tata Ulang & Multi-Page *(Baru!)*** | Susun **KTP depan/belakang ukuran asli (`85.6×54mm`)** di A4, Grid `2/4/6/9`, **Gabung `PDF Multi-Page`**, & Gang-Sheet **`A4/A3/DTF`** |
| **Make HD & Vector SVG** | `Real-ESRGAN ncnn-vulkan` + `Lanczos4/Unsharp`, *Un-JPEG*, *Anti-Moiré*, **Corner Auto-Clean (`cv2.inpaint`)**, **`VTracer`** Bézier warna, **`Potrace`/OpenCV** mono, *Sharp Typography*, *Recolor SVG*, & *Line-Art / Laser DXF* |
| **Raster / Halftone DPI *(Baru!)*** | Saat mencentang **Halftone / Raster Sablon**, langsung muncul pilihan **DPI Raster (`72 / 150 / 300 / 600 DPI`)** & ukuran titik! |
| **Kompres CPNS & Privasi *(Baru!)*** | **Target JPG `< 100KB / < 200KB (CPNS) / < 500KB / < 1MB / < 2MB`**, **Watermark Keamanan KTP**, **Sensor Data Sensitif / Censor Box (`Default: NONAKTIF [ ]`, Manual Drag-Box Blur/Pixelate/Hitam)**, & **Panic Clean** |
| **Admin/User Panel & Tahan Mati Listrik** | Direktori nyata `input/` (*Sebelum Edit*), `output/` (*Sesudah Edit*), `trash/` (*Restore aman*), **tombol `Buka di Explorer / Reveal`**, **SQLite `WAL` + `IndexedDB` (`Dexie.js`)** auto-save draft & crash recovery |
| **UX Dual Neon & PWA** | **Light (Putih + Hijau Neon `#00E65A`)** ↔ **Dark (Obsidian + Ungu Neon `#B026FF`)**, **efek seleksi teks glow neon**, **Contextual Mini-Sliders**, **Snapshot `v1/v2/v3`**, **Auto-Detect 6 Skenario**, **Help & Tutorial**, & **PWA Installable** |

---

## Format Export Lengkap (Termasuk `.PSD` & Solusi `.CDR`)

- **Raster:** `PNG` (`72/150/300/600 DPI`), `WebP`, `JPG` (+ **Target KB** CPNS/VISA), `TIFF` (opsi CMYK), `ICO` Favicon
- **Vektor & Percetakan:** `SVG` ber-layer + `_CUTLINE.svg`, **`PDF` Vektor & Multi-Page**, `DXF` (Laser/CNC)
- **Adobe Photoshop:** **`.PSD` Multi-Layer** native tanpa Photoshop (`Original`, `Background Warna`, `Shadow`, `Neon Core` + `Neon Glow Aura`, `Cutout Subject`, `Sticker Border`, `White Underbase`)
- **CorelDRAW:** Import langsung **`SVG` ber-layer / `PDF` Vektor** (100% kompatibel CorelDRAW X7–terbaru karena `.cdr` bersifat proprietary tertutup)
- **Paket & Dev:** `ZIP`, `Palette JSON + PNG Card`, `GIF Showcase`

---

## Instalasi Otomatis (Git & `requirements.txt`)

### 1 Klik Clone + Auto-Install (Windows)
```bat
scripts\clone_and_install.bat
```
Atau lewat terminal:
```bat
git clone https://github.com/roryrockinland/OnlyMage.git
cd OnlyMage
scripts\install.bat
scripts\start.bat
```

### macOS / Linux
```bash
git clone https://github.com/roryrockinland/OnlyMage.git
cd OnlyMage
chmod +x scripts/install.sh scripts/start.sh scripts/clone_and_install.sh
./scripts/install.sh
./scripts/start.sh
```

### Manual dengan `pip` & Docker
```bash
pip install -r requirements.txt
cd backend && python -m app.cli doctor && python -m app.cli serve --host 127.0.0.1 --port 8000 --open-browser
```
```bash
docker compose up --build
```

Buka **`http://127.0.0.1:8000`** → semua dependensi inti (termasuk **`pymatting`** & **`onnxruntime`**) sudah otomatis terpasang & terverifikasi hijau di tab **Doctor & Privasi**.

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
