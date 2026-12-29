"""Download OnlyMage AI models locally by profile: lite (~5MB), standard (~390MB MIT), or full."""
from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import MODELS_DIR
from app.core.models_catalog import MODEL_CATALOG


def download_profile(profile: str) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    allowed = {
        "lite": {"lite"},
        "standard": {"lite", "standard"},
        "full": {"lite", "standard", "full"},
    }.get(profile, {"lite"})

    for m in MODEL_CATALOG:
        if m["profile"] not in allowed or not m["commercial_safe"]:
            continue
        dest = MODELS_DIR / m["filename"]
        if dest.exists():
            print(f"[models] Sudah ada: {m['filename']}")
            continue
        tmp = dest.with_suffix(".onnx.tmp")
        print(f"[models] Mengunduh {m['name']} ({m['size_mb']} MB, {m['license']})...")
        try:
            urllib.request.urlretrieve(m["url"], tmp)
            tmp.replace(dest)
            print(f"[models] ✓ Tersimpan: {dest}")
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            print(f"[models] Gagal mengunduh {m['id']}: {exc}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--profile", default="lite", choices=["lite", "standard", "full"])
    args = p.parse_args()
    download_profile(args.profile)
