#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
echo "=================================================="
echo "  OnlyMage Auto-Installer (MIT License)"
echo "  By Rory Prayana (RORYROCKINLAND)"
echo "  Instagram: @roryrockinland"
echo "=================================================="

# 1. Check Git
if command -v git >/dev/null 2>&1; then
  echo "[1/6] $(git --version) detected."
else
  echo "[1/6] Git not found (optional for updates): https://git-scm.com/"
fi

# 2. Check / Install uv
if ! command -v uv >/dev/null 2>&1; then
  echo "[2/6] Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
else
  echo "[2/6] uv already installed."
fi

# 3. Create isolated Python 3.12 virtualenv
echo "[3/6] Creating Python 3.12 virtualenv (.venv)..."
if [ ! -x ".venv/bin/python" ]; then
  uv venv .venv --python 3.12
fi

# 4. Install dependencies from requirements.txt (including pymatting & onnxruntime)
echo "[4/6] Installing Python dependencies from requirements.txt..."
uv pip install --python .venv/bin/python -r requirements.txt

# 5. Fetch optional portable binaries & lite MIT model
echo "[5/6] Fetching optional portable binaries & lite MIT model..."
.venv/bin/python scripts/fetch_binaries.py --optional || true
.venv/bin/python scripts/download_models.py --profile lite || true

# 6. Verify with OnlyMage Doctor
echo "[6/6] Running OnlyMage Doctor..."
(cd backend && ../.venv/bin/python -m app.cli doctor)

echo "Selesai! Jalankan ./scripts/start.sh untuk membuka OnlyMage."
