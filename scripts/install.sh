#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

MODEL_PROFILE="lite"
SKIP_MODELS=0
for arg in "$@"; do
  case "$arg" in
    --standard) MODEL_PROFILE="standard" ;;
    --full) MODEL_PROFILE="full" ;;
    --lite) MODEL_PROFILE="lite" ;;
    --skip-models) SKIP_MODELS=1 ;;
  esac
done

echo "=================================================="
echo "  OnlyMage Auto-Installer (Ringan & Stabil)"
echo "  By Rory Prayana (RORYROCKINLAND) - MIT License"
echo "  Profil model: ${MODEL_PROFILE}"
echo "=================================================="

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

# 1. Pick uv or Python venv fallback
USE_UV=0
if command -v uv >/dev/null 2>&1; then
  USE_UV=1
  echo "[1/6] uv detected."
else
  echo "[1/6] uv not found, checking Python 3..."
fi

# 2. Create virtualenv
if [ ! -x ".venv/bin/python" ]; then
  if [ "$USE_UV" -eq 1 ]; then
    echo "[2/6] Creating Python 3.12 virtualenv with uv..."
    if ! uv venv .venv --python 3.12; then
      echo "[WARN] uv venv failed, falling back to system python3..."
      USE_UV=0
    fi
  fi
  if [ ! -x ".venv/bin/python" ]; then
    PY_BIN=""
    for cand in python3.12 python3.11 python3.10 python3 python; do
      if command -v "$cand" >/dev/null 2>&1; then
        PY_BIN="$cand"
        break
      fi
    done
    if [ -z "$PY_BIN" ]; then
      echo "[ERROR] Python 3.10-3.12 tidak ditemukan. Install Python 3.12 lalu jalankan ulang."
      exit 1
    fi
    echo "[2/6] Creating .venv with $PY_BIN..."
    "$PY_BIN" -m venv .venv
  fi
else
  echo "[2/6] Virtualenv .venv already exists."
fi

# 3. Install dependencies
echo "[3/6] Installing Python dependencies from requirements.txt..."
if [ "$USE_UV" -eq 1 ]; then
  uv pip install --python .venv/bin/python -r requirements.txt || {
    echo "[WARN] uv pip failed, falling back to pip --prefer-binary..."
    .venv/bin/python -m pip install --upgrade pip --quiet || true
    .venv/bin/python -m pip install --prefer-binary -r requirements.txt
  }
else
  .venv/bin/python -m pip install --upgrade pip --quiet || true
  .venv/bin/python -m pip install --prefer-binary -r requirements.txt
fi

# 4. Build frontend/dist if missing
echo "[4/6] Checking Web UI (frontend/dist)..."
if [ ! -f "frontend/dist/index.html" ]; then
  if command -v npm >/dev/null 2>&1; then
    echo "[INFO] Building React Web UI..."
    (cd frontend && (npm ci --no-audit --no-fund || npm install --no-audit --no-fund) && npm run build)
  else
    echo "[WARN] Node.js / npm belum terpasang. Install Node.js LTS agar Web UI bisa dibangun."
  fi
else
  echo "[OK] frontend/dist ready."
fi

# 5. Download models (lightweight default)
echo "[5/6] Preparing AI model profile '${MODEL_PROFILE}'..."
if [ "$SKIP_MODELS" -eq 1 ]; then
  echo "[INFO] Skipped (--skip-models)."
else
  .venv/bin/python scripts/download_models.py --profile "$MODEL_PROFILE" || true
  if [ "$MODEL_PROFILE" = "full" ]; then
    .venv/bin/python scripts/fetch_binaries.py --optional || true
  else
    echo "[INFO] Skipping Real-ESRGAN binary for lightweight install (pass --full to include)."
  fi
fi

# 6. Verify with OnlyMage Doctor
echo "[6/6] Running OnlyMage Doctor..."
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  bash -c 'cd backend && ../.venv/bin/python -m app.cli doctor'

echo "Selesai! Jalankan ./scripts/start.sh untuk membuka OnlyMage."
echo "(Tips kualitas lebih tajam: ./scripts/install.sh --standard)"
