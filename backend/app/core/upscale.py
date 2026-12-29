from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core.hardware import _find_binary


def _upscale_lanczos_enhance(rgba: np.ndarray, scale: int = 2) -> np.ndarray:
    h, w = rgba.shape[:2]
    new_w, new_h = max(1, w * scale), max(1, h * scale)

    rgb = cv2.resize(rgba[:, :, :3], (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)
    alpha = cv2.resize(rgba[:, :, 3], (new_w, new_h), interpolation=cv2.INTER_CUBIC)

    # Edge-preserving denoise + crisp unsharp mask so result looks noticeably sharper & cleaner.
    den = cv2.bilateralFilter(rgb, 5, 16, 16)
    blur = cv2.GaussianBlur(den, (0, 0), 1.1)
    sharp = cv2.addWeighted(den, 1.45, blur, -0.45, 0)

    out = np.zeros((new_h, new_w, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(sharp, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return out


def upscale_image(
    rgba: np.ndarray,
    engine: str = "auto",
    scale: int = 2,
    face_restore: bool = False,
) -> tuple[np.ndarray, dict[str, Any]]:
    """
    Make HD engine:
    Uses portable `realesrgan-ncnn-vulkan` in bin/ when available (NVIDIA/AMD/Intel GPU),
    or clean Lanczos + bilateral denoise + unsharp enhancement fallback with zero errors.
    """
    scale = 4 if scale >= 4 else 2
    bin_path = _find_binary("realesrgan-ncnn-vulkan") if engine in ("auto", "realesrgan-vulkan", "realesrgan") else None

    if bin_path:
        try:
            with tempfile.TemporaryDirectory(prefix="onlymage_hd_") as tmp:
                inp = Path(tmp) / "in.png"
                outp = Path(tmp) / "out.png"
                Image.fromarray(rgba, mode="RGBA").save(inp)
                cmd = [
                    bin_path,
                    "-i",
                    str(inp),
                    "-o",
                    str(outp),
                    "-s",
                    str(scale),
                    "-f",
                    "png",
                ]
                subprocess.run(cmd, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if outp.exists():
                    up = np.array(Image.open(outp).convert("RGBA"))
                    return up, {
                        "engine_used": "realesrgan-ncnn-vulkan",
                        "scale": scale,
                        "face_restore_applied": False,
                        "size_before": [int(rgba.shape[1]), int(rgba.shape[0])],
                        "size_after": [int(up.shape[1]), int(up.shape[0])],
                    }
        except Exception:
            pass

    up = _upscale_lanczos_enhance(rgba, scale=scale)
    note = "Enhanced Lanczos4 + Bilateral + Unsharp (install Real-ESRGAN di Model Manager untuk AI super-resolution penuh)"
    return up, {
        "engine_used": "lanczos_detail_enhance",
        "scale": scale,
        "face_restore_applied": False,
        "note": note if not face_restore else note + " • Face restore AI membutuhkan paket Full Studio",
        "size_before": [int(rgba.shape[1]), int(rgba.shape[0])],
        "size_after": [int(up.shape[1]), int(up.shape[0])],
    }
