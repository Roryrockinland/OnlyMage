#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x ".venv/bin/python" ]; then
  ./scripts/install.sh
fi

(cd backend && ../.venv/bin/python -m app.cli autostart --enable "$@")
