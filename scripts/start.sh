#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="8000"
BACKGROUND=0
OPEN_BROWSER=1
for arg in "$@"; do
  case "$arg" in
    --background) BACKGROUND=1; OPEN_BROWSER=0 ;;
    --open-browser) OPEN_BROWSER=1 ;;
    --no-browser) OPEN_BROWSER=0 ;;
    [0-9]*) PORT="$arg" ;;
  esac
done

if [ ! -x ".venv/bin/python" ]; then
  ./scripts/install.sh
fi

if [ ! -f "frontend/dist/index.html" ] && command -v npm >/dev/null 2>&1; then
  echo "[INFO] Building React Web UI..."
  (cd frontend && (npm ci --no-audit --no-fund || npm install --no-audit --no-fund) && npm run build)
fi

export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-2}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-2}"
export NUMEXPR_NUM_THREADS="${NUMEXPR_NUM_THREADS:-2}"
export OMP_WAIT_POLICY=PASSIVE

FLAGS=(--host 127.0.0.1 --port "$PORT" --auto-port)
if [ "$OPEN_BROWSER" -eq 1 ]; then
  FLAGS+=(--open-browser)
fi
if [ "$BACKGROUND" -eq 1 ]; then
  FLAGS+=(--silent)
  mkdir -p workspace/temp
  cd backend
  nohup ../.venv/bin/python -m app.cli serve "${FLAGS[@]}" >> ../workspace/temp/server.log 2>&1 &
  exit 0
fi

cd backend
exec ../.venv/bin/python -m app.cli serve "${FLAGS[@]}"
