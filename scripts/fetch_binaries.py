"""Download portable local helper binaries (Real-ESRGAN ncnn-vulkan) into ./bin with timeout & chmod +x."""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import stat
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN_DIR = ROOT / "bin"

REALESRGAN_URLS = {
    "windows": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip",
    "linux": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
    "darwin": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-macos.zip",
}


def _download_with_progress(url: str, dest: Path, retries: int = 2) -> None:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "OnlyMage/1.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                last_print = 0.0
                with open(dest, "wb") as f:
                    while True:
                        chunk = resp.read(256 * 1024)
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
                                print(f"\r    {mb:.1f} MB", end="", flush=True)
            print()
            return
        except Exception as exc:
            last_err = exc
            dest.unlink(missing_ok=True)
            if attempt < retries:
                print(f"\n[fetch_binaries] Percobaan {attempt}/{retries} gagal: {exc}, mengulang...")
                time.sleep(2)
    raise RuntimeError(str(last_err))


def _ensure_executable(path: Path) -> None:
    if platform.system().lower() != "windows" and path.is_file():
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--optional", action="store_true", help="Do not fail if offline or skipped")
    args = parser.parse_args()

    BIN_DIR.mkdir(parents=True, exist_ok=True)
    os_key = platform.system().lower()
    url = REALESRGAN_URLS.get(os_key)
    if not url:
        print(f"[fetch_binaries] OS {os_key} tidak memiliki bundle otomatis.")
        return

    exe_name = "realesrgan-ncnn-vulkan.exe" if os_key == "windows" else "realesrgan-ncnn-vulkan"
    exe = BIN_DIR / exe_name
    if exe.is_file():
        _ensure_executable(exe)
        print(f"[fetch_binaries] Real-ESRGAN Vulkan sudah ada: {exe}")
        return
    for nested in BIN_DIR.glob(f"*/{exe_name}"):
        if nested.is_file():
            _ensure_executable(nested)
            print(f"[fetch_binaries] Real-ESRGAN Vulkan sudah ada: {nested}")
            return

    zip_path = BIN_DIR / "realesrgan.zip"
    print(f"[fetch_binaries] Mengunduh Real-ESRGAN ncnn-vulkan untuk {os_key}...")
    try:
        _download_with_progress(url, zip_path)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(BIN_DIR)
        zip_path.unlink(missing_ok=True)

        # Flatten single nested release directory if present.
        for nested in BIN_DIR.glob(f"*/{exe_name}"):
            if nested.is_file():
                parent = nested.parent
                for item in parent.iterdir():
                    target = BIN_DIR / item.name
                    if not target.exists():
                        shutil.move(str(item), str(target))
                if not any(parent.iterdir()):
                    parent.rmdir()
                break

        if exe.is_file():
            _ensure_executable(exe)
        print(f"[fetch_binaries] Selesai! Binary tersedia di {BIN_DIR}")
    except Exception as exc:
        zip_path.unlink(missing_ok=True)
        print(f"[fetch_binaries] Dilewati ({exc}). Make HD tetap berjalan dengan fallback Lanczos4+Unsharp.")
        if not args.optional:
            raise


if __name__ == "__main__":
    main()
