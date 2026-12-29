#!/usr/bin/env bash
set -euo pipefail

echo "=================================================="
echo "  OnlyMage Git Setup & Auto-Installer"
echo "  By Rory Prayana (RORYROCKINLAND) - MIT License"
echo "=================================================="

if ! command -v git >/dev/null 2>&1; then
  echo "[ERROR] Git belum terpasang. Install git terlebih dahulu."
  exit 1
fi

REPO_URL="${ONLYMAGE_REPO_URL:-https://github.com/roryrockinland/OnlyMage.git}"
TARGET_DIR="${ONLYMAGE_DIR:-OnlyMage}"

if [ -d "$TARGET_DIR/.git" ]; then
  echo "[INFO] Repo sudah ada, melakukan git pull..."
  git -C "$TARGET_DIR" pull
else
  echo "[INFO] Cloning $REPO_URL ..."
  git clone "$REPO_URL" "$TARGET_DIR"
fi

cd "$TARGET_DIR"
chmod +x scripts/install.sh scripts/start.sh
./scripts/install.sh
./scripts/start.sh
