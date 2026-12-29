# AI_INSTALL.md — Panduan Instalasi Otomatis untuk AI Agent

Jika pengguna meminta Anda memasang **OnlyMage**, ikuti langkah berikut secara berurutan:

1. **Deteksi OS, Python, `uv`, dan GPU:**
   - Cek `uv --version` (jika belum ada, install dari `https://astral.sh/uv/install.ps1` di Windows atau `https://astral.sh/uv/install.sh` di macOS/Linux).
   - Cek `nvidia-smi` untuk mengetahui apakah GPU NVIDIA tersedia.
2. **Buat Virtual Environment Python 3.12 & Install Dependensi:**
   - Jalankan `scripts/install.bat` (Windows) atau `scripts/install.sh` (macOS/Linux) — ini otomatis menginstall seluruh paket dari `requirements.txt` (termasuk `pymatting` dan `onnxruntime`).
   - Alternatif manual: `uv pip install --python .venv/Scripts/python.exe -r requirements.txt` (Windows) atau `pip install -r requirements.txt`.
   - Untuk membangun ulang frontend React (opsional jika `frontend/dist` belum ada): jalankan `npm install && npm run build` di folder `frontend/`.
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
   - Sebutkan status GPU/model, cara membuka Web UI (`scripts/start.bat` → `http://127.0.0.1:8000`), dan daftar tool MCP yang aktif.
