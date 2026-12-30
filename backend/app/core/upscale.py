from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core.hardware import _find_binary, get_safe_max_side, get_safe_realesrgan_tile


def _upscale_lanczos_enhance(rgba: np.ndarray, scale: int = 2, max_side: int = 4096) -> np.ndarray:
    h, w = rgba.shape[:2]
    target_w, target_h = max(1, w * scale), max(1, h * scale)
    if max(target_w, target_h) > max_side:
        f = max_side / max(target_w, target_h)
        target_w = max(1, int(round(target_w * f)))
        target_h = max(1, int(round(target_h * f)))

    rgb = cv2.resize(rgba[:, :, :3], (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
    alpha = cv2.resize(rgba[:, :, 3], (target_w, target_h), interpolation=cv2.INTER_LINEAR)

    # Edge-preserving denoise + crisp unsharp mask so result looks noticeably sharper & cleaner.
    den = cv2.bilateralFilter(rgb, 5, 16, 16)
    blur = cv2.GaussianBlur(den, (0, 0), 1.1)
    sharp = cv2.addWeighted(den, 1.45, blur, -0.45, 0)

    out = np.zeros((target_h, target_w, 4), dtype=np.uint8)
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
    or clean Lanczos + bilateral denoise + unsharp enhancement fallback with safe RAM caps.
    """
    scale = 4 if scale >= 4 else 2
    max_side = get_safe_max_side(for_upscale=True)
    h, w = rgba.shape[:2]

    # Guard against exploding e.g. 3000px x 4 = 12000px (576MB RGBA -> hang/OOM).
    effective_scale = scale
    capped = False
    if max(h, w) * scale > max_side:
        capped = True
        if max(h, w) * 2 <= max_side:
            effective_scale = 2
        else:
            effective_scale = 1

    bin_path = _find_binary("realesrgan-ncnn-vulkan") if engine in ("auto", "realesrgan-vulkan", "realesrgan") else None
    if bin_path and effective_scale >= 2:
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
                    str(effective_scale),
                    "-t",
                    str(get_safe_realesrgan_tile()),
                    "-j",
                    "1:1:1",
                    "-f",
                    "png",
                ]
                models_dir = Path(bin_path).parent / "models"
                if models_dir.is_dir():
                    cmd.extend(["-m", str(models_dir)])
                subprocess.run(
                    cmd,
                    check=True,
                    timeout=180,
                    cwd=str(Path(bin_path).parent),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if outp.exists():
                    up = np.array(Image.open(outp).convert("RGBA"))
                    return up, {
                        "engine_used": "realesrgan-ncnn-vulkan",
                        "scale": effective_scale,
                        "capped": capped,
                        "face_restore_applied": False,
                        "size_before": [int(w), int(h)],
                        "size_after": [int(up.shape[1]), int(up.shape[0])],
                    }
        except Exception:
            pass

    up = _upscale_lanczos_enhance(rgba, scale=effective_scale, max_side=max_side)
    note = "Enhanced Lanczos4 + Bilateral + Unsharp (install Real-ESRGAN di Model Manager untuk AI super-resolution penuh)"
    if capped:
        note = f"Resolusi dibatasi aman ke maks {max_side}px agar RAM tidak hang • " + note
    return up, {
        "engine_used": "lanczos_detail_enhance",
        "scale": effective_scale,
        "capped": capped,
        "face_restore_applied": False,
        "note": note if not face_restore else note + " • Face restore AI membutuhkan paket Full Studio",
        "size_before": [int(w), int(h)],
        "size_after": [int(up.shape[1]), int(up.shape[0])],
    }
