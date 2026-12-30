# AI_INSTALL.md — Panduan Instalasi Otomatis untuk AI Agent

Jika pengguna meminta Anda memasang **OnlyMage**, ikuti langkah berikut secara berurutan:

1. **Deteksi OS, Python, `uv`, dan GPU:**
   - Cek `uv --version` (jika belum ada, install dari `https://astral.sh/uv/install.ps1` di Windows atau `https://astral.sh/uv/install.sh` di macOS/Linux).
   - Cek `nvidia-smi` untuk mengetahui apakah GPU NVIDIA tersedia.
2. **Buat Virtual Environment Python 3.12 & Install Dependensi:**
   - Jalankan `scripts/install.bat` (Windows) atau `scripts/install.sh` (macOS/Linux) — otomatis memakai `uv` atau fallback `python -m venv` + `pip --prefer-binary`, membangun `frontend/dist` bila `npm` ada, dan memasang dependensi ringan dari `requirements.txt` (`pymatting` opsional via `.[matting]` agar tidak gagal/hang di Windows).
   - Untuk hasil remove background jauh lebih bersih: tambahkan `--standard` (`scripts/install.bat --standard` atau `./scripts/install.sh --standard`).
   - Alternatif manual: `pip install --prefer-binary -r requirements.txt` lalu `cd frontend && npm ci && npm run build`.
3. **Verifikasi Kesehatan Sistem:**
   - Jalankan `cd backend && ../.venv/Scripts/python.exe -m app.cli doctor` (Windows) atau `../.venv/bin/python -m app.cli doctor` (macOS/Linux).
4. **Daftarkan MCP Server OnlyMage (Mode `stdio`):**
   Tambahkan ke konfigurasi MCP client pengguna (contoh):
   ```json
   {
     "mcpServers": {
       "onlymage": {
         "command": "<PATH_TO_REPO>/.venv/Scripts/python.exe",
         "args": ["-m", "app.mcp_server"],
         "cwd": "<PATH_TO_REPO>/backend"
       }
     }
   }
   ```
5. **Konfirmasi ke Pengguna:**
   - Sebutkan status RAM/profil (`Eco`/`Balanced`/`Pro`), GPU/model, cara membuka System Tray (`scripts/start_tray.bat` → `http://127.0.0.1:8000` tanpa jendela CMD), opsi auto-startup (`scripts/enable_autostart.bat`), dan daftar tool MCP yang aktif.
