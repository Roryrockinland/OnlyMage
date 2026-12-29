<div align="center">

[![Bahasa Indonesia](https://img.shields.io/badge/🇮🇩_Baca_Bahasa_Indonesia-Switch-B026FF?style=for-the-badge)](README.md)
[![English](https://img.shields.io/badge/🇬🇧_English-ACTIVE-00E65A?style=for-the-badge)](README.en.md)

<br />

<img src="docs/assets/hero-banner-v1.1.jpg" alt="OnlyMage v1.1 by RORYROCKINLAND" width="100%" />

<br />

# OnlyMage v1.1

**Local-First AI Background Remover • Anti Fake-Checkerboard • Neon Glow Extract • Document Scanner • ID Photo Studio • Make HD • Vector SVG & Print Suite**

*100% Local • Zero API Fees • Complete Privacy • Web UI Panel + MCP Server + CLI + PWA • **MIT License***

[![Version](https://img.shields.io/badge/Version-1.1.0-00E65A.svg?style=for-the-badge)](BRANDING.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-B026FF.svg?style=for-the-badge)](LICENSE)
[![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10--3.12-00E65A.svg?style=for-the-badge&logo=python&logoColor=black)](https://www.python.org/)
[![React + Vite](https://img.shields.io/badge/React-Vite%20%2B%20TS-B026FF.svg?style=for-the-badge&logo=react&logoColor=white)](frontend/)
[![MCP Ready](https://img.shields.io/badge/MCP-Ready-00E65A.svg?style=for-the-badge)](backend/app/mcp_server.py)
[![Zero API Cost](https://img.shields.io/badge/API%20Cost-Free%20%2F%20Offline-B026FF.svg?style=for-the-badge)](#full-features-v11)

Designed & built by **RORYROCKINLAND** — **Rory Prayana**  
[Instagram @roryrockinland](https://instagram.com/roryrockinland) • [Auto Install](#-automated-installation-git--requirements) • [Quick Guide](#-quick-workflow) • [AI Integration (MCP)](#-ai-integration-mcp-server)

</div>

---

<p align="center">
  <img src="docs/assets/features-showcase.jpg" alt="OnlyMage 4-in-1 Showcase: Anti-Checkerboard, Make HD, Vector SVG & Die-Cut Sticker" width="100%" />
</p>

## Why OnlyMage v1.1?

Stop jumping between **remove.bg**, **Vectorizer.ai**, **Upscayl/Remini**, **CamScanner**, **Photoshop**, and **CorelDRAW**. **OnlyMage** brings every essential image, vector, document, and print workflow into **one fast local studio — free forever, zero watermarks, zero cloud uploads**:

> **Upload → Auto-Detect / Dropdown & Checkboxes → `APPLY` → Preview + Snapshots `v1/v2/v3` → `DOWNLOAD`**

---

## Real Engine Proof: Anti Fake-Checkerboard

Standard AI cutout models often fail on "fake PNG" images where gray/white checkerboard squares are baked right into the pixels. **OnlyMage** runs a surgical 4-stage pipeline (*autocorrelation grid detection → border flood fill → Interior Hole Hunter → edge defringing*):

<p align="center">
  <img src="docs/assets/checkerboard-proof.png" alt="Real OnlyMage Engine Proof: Anti Fake-Checkerboard + Hole Hunter" width="100%" />
</p>

*Enclosed checkerboard holes are cleaned completely while solid white rings/subjects inside remain **fully protected**!*

---

## Full Features (v1.1)

| Category | Capabilities |
|---|---|
| **Cutout & Anti-Checkerboard** | **`BiRefNet Lite` (MIT)**, **`BEN2 Base` (MIT — hair/fur)**, `IS-Net`, `U²-Netp`, `PyMatting`, Chroma Key, Edge Defringe, & **4-stage Anti Fake-Checkerboard + Hole Hunter** |
| **Neon / Glow Extract *(New!)*** | Additive light physics (*Unscreen / Unmultiply*): removes dark/maroon backdrops while preserving **bright neon cores + smooth semi-transparent glow auras**, *Cutoff / Aura / Boost* sliders, & **2-layer `.PSD` (`Neon Core` + `Neon Glow Aura`)** |
| **Local Document Scanner *(New!)*** | *CamScanner*-style offline scanner: auto perspective flatten, shadow & yellow-paper removal, **`Color Scan` / `Grayscale` / `B&W Ultra-Crisp`** presets, fit **`A4 / F4 / Letter / ID Card`** |
| **ID Photo & Color Swap *(New!)*** | 1-click official backdrops (**Red `#DB1514`**, **Blue `#0B5ED7`**, **White**, **Gray**), custom HEX color picker, **soft studio gradient**, & printable **`4R` sheets (`2×3`, `3×4`, `4×6`)** |
| **Auto-Layout & Multi-Page *(New!)*** | Arrange **ID card front/back at true physical size (`85.6×54mm`)** on A4, `2/4/6/9` grids, **merge Multi-Page PDF**, & **Gang-Sheet (`A4/A3/DTF`)** |
| **Make HD & Vector SVG** | `Real-ESRGAN ncnn-vulkan` + `Lanczos4/Unsharp`, *Un-JPEG*, *Anti-Moiré*, **Corner Icon Inpaint (`cv2.inpaint`)**, **`VTracer`** color Bézier, **`Potrace`/OpenCV** mono, *Sharp Typography*, *Interactive SVG Recolor*, & *Line-Art / Laser DXF* |
| **Selectable Raster / Halftone DPI *(New!)*** | Checking **Halftone / Screen Raster** reveals a **Raster DPI selector (`72 / 150 / 300 / 600 DPI`)** & base dot-size slider |
| **Target File Size & Privacy *(New!)*** | **Target JPG compressor (`< 100KB / < 200KB / < 500KB / < 1MB / < 2MB`)** for strict upload portals, diagonal **Security ID Watermark**, **Sensitive Data Censor Box (`Strictly OFF by default`, manual drag-box Blur/Pixelate/Black)**, & **Panic Clean** |
| **Admin/User Panel & Crash-Safe Vault** | Real disk folders: `input/` (*Before Edit*), `output/` (*After Edit*), `trash/` (*Safe Restore*), **Reveal in Explorer / Finder** button, **SQLite `WAL` + `IndexedDB` (`Dexie.js`)** auto-save draft & crash recovery |
| **Dual Neon UI & PWA** | **Light (White + Neon Green `#00E65A`)** ↔ **Dark (Obsidian + Neon Purple `#B026FF`)**, **neon-glow text selection (`::selection`)**, full **EN / ID** toggle, **contextual mini-sliders**, **Snapshots `v1/v2/v3`**, **6-scenario Auto-Detect**, **Help & Tutorials**, & **installable PWA** |

---

## Export Formats (Including `.PSD` & `.CDR` Solution)

- **Raster:** `PNG` (`72/150/300/600 DPI`), `WebP`, `JPG` (+ **Target KB** limiter), `TIFF` (optional CMYK), `ICO` Favicon
- **Vector & Print:** Layered `SVG` + `_CUTLINE.svg`, **Vector & Multi-Page `PDF`**, `DXF` (Laser/CNC)
- **Adobe Photoshop:** **Genuine Multi-Layer `.PSD`** without Photoshop (`Original`, `Background Color`, `Shadow`, `Neon Core` + `Neon Glow Aura`, `Cutout Subject`, `Sticker Border`, `White Underbase`)
- **CorelDRAW:** Import layered **`SVG` / Vector `PDF`** directly (100% compatible with CorelDRAW X7–latest; `.cdr` is a closed proprietary format)
- **Bundles & Dev:** `ZIP`, `Palette JSON + PNG Card`, `GIF Showcase`

---

## Automated Installation (Git & `requirements.txt`)

### 1-Click Clone + Install (Windows)
```bat
scripts\clone_and_install.bat
```
Or via terminal:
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

### Manual (`pip`) & Docker
```bash
pip install -r requirements.txt
cd backend && python -m app.cli doctor && python -m app.cli serve --host 127.0.0.1 --port 8000 --open-browser
```
```bash
docker compose up --build
```

Open **`http://127.0.0.1:8000`** — all core packages (including **`pymatting`** & **`onnxruntime`**) install automatically and verify green in **Doctor & Privacy**.

---

## AI Integration (MCP Server)

Paste this prompt into **Antigravity, Claude Code, or Cursor** to let your AI install everything automatically:
```text
Please read AI_INSTALL.md in this OnlyMage project, detect my OS & GPU,
automatically install all dependencies from requirements.txt, register the OnlyMage
MCP server in my AI client, and run the doctor self-test.
```

Local `stdio` config:
```json
{
  "mcpServers": {
    "onlymage": {
      "command": "/PATH/TO/OnlyMage/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/PATH/TO/OnlyMage/backend"
    }
  }
}
```

Available MCP tools: `doctor`, `inspect_local_image`, `remove_checkerboard_tool`, `remove_background_tool`, `upscale_image_hd`, `vectorize_image_svg`, `add_sticker_outline`, `recolor_svg_file`, `run_recipe_tool`, and `batch_process_folder`.

---

## Quick Workflow

1. **Upload** an image in **Studio Editor** (or organize client folders inside **Before Edit `input/`**).
2. Click **`Use Suggestion`** or pick a **Quick Mode** from the dropdown.
3. Check the exact functions you want (contextual sliders appear only when checked).
4. Click **`APPLY PIPELINE`**, inspect with the Before/After slider (up to **800% zoom**), **5 preview backgrounds**, **Arena 2×2**, **Live Mockup**, or **Snapshots `v1/v2/v3`**.
5. Check your desired export formats (+ optional **Target JPG KB** limit) and click **`DOWNLOAD RESULT`** (or **`Copy PNG`** to paste directly with `Ctrl+V`).

> Complete step-by-step tutorials are built right inside the app under **Help & Tutorial** (available in both English & Indonesian).

---

## Model License Transparency

- **Default Commercial-Safe Models:** `BiRefNet Lite` (**MIT**), `BiRefNet General` (**MIT**), `BEN2 Base` (**MIT**), `IS-Net General` (**Apache-2.0**), `Silueta` (**Apache-2.0**), `U²-Netp` (**Apache-2.0**).
- **Optional Non-Commercial Model:** `Bria RMBG 2.0` (**CC-BY-NC 4.0**) — *not installed by default* and clearly labeled inside **Models & Tools**.

---

## ⚠️ STRICT LEGAL WARNING — DOCUMENT FORGERY IS STRICTLY PROHIBITED

> **STOP — READ CAREFULLY BEFORE USING ONLYMAGE:**
>
> It is **STRICTLY PROHIBITED** to use **OnlyMage** (including *Document Scan*, *Background Removal*, *ID Photo*, *Signature Extraction*, *ID Card Auto-Layout*, *Vectorization*, or any image-editing feature) to **forge, fabricate, alter, manipulate, counterfeit, or falsify any document**, including but not limited to **national IDs, driver's licenses, passports, family records, diplomas, certificates, contracts, invoices, bank/payment receipts, official stamps, another person's signature, or any government, financial, or legal record**.
>
> **All illegal activities—including fraud, identity theft, signature forgery, counterfeiting, copyright infringement, and any unlawful misuse of this software—are strictly forbidden** and constitute **serious criminal offenses** punishable under applicable **criminal and civil laws** (including the Indonesian Criminal Code/KUHP, ITE Law, and equivalent international statutes).
>
> **OnlyMage** may ONLY be used for **lawful processing of your own documents and images** or materials for which you hold **explicit legal authorization**. **ALL risks, damages, and legal consequences are 100% the sole responsibility of the user — NOT the creator or developer of this software** (Rory Prayana / RORYROCKINLAND). The creator does not condone, permit, or accept any legal liability whatsoever for any misuse by any user.

---

## Credits & License

- **Project:** **OnlyMage v1.1.0**
- **Creator & Designer:** **Rory Prayana** (**RORYROCKINLAND**)
- **Instagram:** [@roryrockinland](https://instagram.com/roryrockinland)
- **Email:** [roryjnr181@gmail.com](mailto:roryjnr181@gmail.com)
- **License:** [MIT License](LICENSE) — Copyright © 2026 Rory Prayana (RORYROCKINLAND)

If **OnlyMage** saves you time or subscription fees, consider giving the repository a **Star ⭐** on GitHub!
