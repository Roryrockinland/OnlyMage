"""Download portable local helper binaries (Real-ESRGAN ncnn-vulkan) into ./bin without touching system PATH."""
from __future__ import annotations

import argparse
import platform
import zipfile
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BIN_DIR = ROOT / "bin"

REALESRGAN_URLS = {
    "windows": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip",
    "linux": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
    "darwin": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-macos.zip",
}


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

    exe = BIN_DIR / ("realesrgan-ncnn-vulkan.exe" if os_key == "windows" else "realesrgan-ncnn-vulkan")
    if exe.exists():
        print(f"[fetch_binaries] Real-ESRGAN Vulkan sudah ada: {exe}")
        return

    zip_path = BIN_DIR / "realesrgan.zip"
    print(f"[fetch_binaries] Mengunduh Real-ESRGAN ncnn-vulkan untuk {os_key}...")
    try:
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(BIN_DIR)
        zip_path.unlink(missing_ok=True)
        print(f"[fetch_binaries] Selesai! Binary tersedia di {BIN_DIR}")
    except Exception as exc:
        zip_path.unlink(missing_ok=True)
        print(f"[fetch_binaries] Dilewati ({exc}). Make HD tetap berjalan dengan fallback Lanczos+Unsharp.")
        if not args.optional:
            raise


if __name__ == "__main__":
    main()
