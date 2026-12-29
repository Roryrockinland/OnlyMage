#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x ".venv/bin/python" ]; then
  ./scripts/install.sh
fi

cd backend
exec ../.venv/bin/python -m app.cli serve --host 127.0.0.1 --port 8000 --open-browser
