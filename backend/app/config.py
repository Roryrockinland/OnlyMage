from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = ROOT_DIR / "workspace"
INPUT_DIR = WORKSPACE_DIR / "input"
OUTPUT_DIR = WORKSPACE_DIR / "output"
TRASH_DIR = WORKSPACE_DIR / "trash"
TEMP_DIR = WORKSPACE_DIR / "temp"
MODELS_DIR = ROOT_DIR / "models"
CUSTOM_MODELS_DIR = MODELS_DIR / "custom"
BIN_DIR = ROOT_DIR / "bin"
VAULT_DB_PATH = WORKSPACE_DIR / "vault.db"
BRANDING_PATH = ROOT_DIR / "BRANDING.json"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"


def ensure_dirs() -> None:
    for d in (
        WORKSPACE_DIR,
        INPUT_DIR,
        INPUT_DIR / "_umum",
        OUTPUT_DIR,
        TRASH_DIR,
        TEMP_DIR,
        MODELS_DIR,
        CUSTOM_MODELS_DIR,
        BIN_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)


def get_branding() -> dict[str, Any]:
    if BRANDING_PATH.exists():
        try:
            return json.loads(BRANDING_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "appName": "OnlyMage",
        "taglineId": "Studio Lokal AI Remove Background, Anti-Checkerboard, Make HD & Vector SVG",
        "taglineEn": "Local-First AI Background Remover, Anti-Checkerboard, Make HD & Vector SVG Studio",
        "version": "1.0.0",
        "studio": "RORYROCKINLAND",
        "author": "Rory Prayana",
        "instagramHandle": "@roryrockinland",
        "instagramUrl": "https://instagram.com/roryrockinland",
        "email": "roryrockinland@your-email.com",
        "emailNote": "Ganti alamat email ini di BRANDING.json dengan email resmi Anda.",
        "license": "MIT",
        "repository": "https://github.com/roryrockinland/OnlyMage",
    }
