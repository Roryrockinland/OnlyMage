#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x ".venv/bin/python" ]; then
  echo "[ERROR] .venv belum ada. Jalankan ./scripts/install.sh dulu."
  exit 1
fi

(cd backend && ../.venv/bin/python -m app.cli autostart --disable)
