"""Download OnlyMage AI models locally with timeouts, retries, progress bar, and integrity checks."""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import MODELS_DIR
from app.core.hardware import is_valid_onnx_file
from app.core.models_catalog import MODEL_CATALOG


def _download_with_progress(url: str, dest_tmp: Path, expected_mb: float, retries: int = 3) -> None:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "OnlyMage/1.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                chunk_size = 256 * 1024
                last_print = 0.0
                with open(dest_tmp, "wb") as f:
                    while True:
                        chunk = resp.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        now = time.monotonic()
                        if now - last_print >= 0.4 or (total and downloaded >= total):
                            last_print = now
                            mb = downloaded / (1024 * 1024)
                            if total > 0:
                                pct = min(100.0, downloaded * 100.0 / total)
                                print(f"\r    {pct:5.1f}% ({mb:.1f}/{total / (1024 * 1024):.1f} MB)", end="", flush=True)
                            else:
                                print(f"\r    {mb:.1f} MB (~{expected_mb:.0f} MB)", end="", flush=True)
            print()
            if not is_valid_onnx_file(dest_tmp):
                raise RuntimeError("File model tidak valid / terpotong.")
            return
        except Exception as exc:
            last_err = exc
            dest_tmp.unlink(missing_ok=True)
            print(f"\n[models] Percobaan {attempt}/{retries} gagal: {exc}")
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(str(last_err))


def download_models(profile: str = "lite", only_model: str | None = None) -> int:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    allowed = {
        "lite": {"lite"},
        "standard": {"lite", "standard"},
        "full": {"lite", "standard", "full"},
    }.get(profile, {"lite"})

    targets = []
    for m in MODEL_CATALOG:
        if only_model:
            if m["id"] == only_model:
                targets.append(m)
        elif m["profile"] in allowed and m["commercial_safe"]:
            targets.append(m)

    if not targets:
        print(f"[models] Tidak ada model untuk filter profile={profile}, model={only_model}")
        return 1

    ok_count = 0
    for m in targets:
        dest = MODELS_DIR / m["filename"]
        if is_valid_onnx_file(dest):
            print(f"[models] [OK] Sudah ada & valid: {m['filename']}")
            ok_count += 1
            continue
        if dest.exists():
            print(f"[models] File lama rusak/kosong dihapus: {m['filename']}")
            dest.unlink(missing_ok=True)

        tmp = dest.with_suffix(".onnx.tmp")
        print(f"[models] Mengunduh {m['name']} (~{m['size_mb']} MB, {m['license']})...")
        try:
            _download_with_progress(m["url"], tmp, float(m["size_mb"]))
            tmp.replace(dest)
            print(f"[models] [OK] Tersimpan: {dest}")
            ok_count += 1
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            print(f"[models] Gagal mengunduh {m['id']}: {exc}")

    return 0 if ok_count > 0 else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    p = argparse.ArgumentParser()
    p.add_argument("--profile", default="lite", choices=["lite", "standard", "full"])
    p.add_argument("--model", default=None, help="Unduh 1 model spesifik (mis: isnet-general-use)")
    args = p.parse_args()
    raise SystemExit(download_models(profile=args.profile, only_model=args.model))
