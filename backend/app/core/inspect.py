from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core.checkerboard import detect_checkerboard


def _estimate_category(rgba: np.ndarray, checker_info: dict[str, Any]) -> str:
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    h, w = rgb.shape[:2]

    if checker_info.get("detected"):
        return "checkerboard"

    # Downsample for fast color & edge stats.
    scale = min(1.0, 256.0 / max(h, w))
    small = cv2.resize(rgb, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)

    # Neon / Glow light art on dark backdrop (dark low-luminance border + vivid bright core)
    c_sz = max(4, min(20, min(h, w) // 10))
    corners = np.concatenate(
        [
            small[:c_sz, :c_sz].reshape(-1, 3),
            small[:c_sz, -c_sz:].reshape(-1, 3),
            small[-c_sz:, :c_sz].reshape(-1, 3),
            small[-c_sz:, -c_sz:].reshape(-1, 3),
        ],
        axis=0,
    )
    corner_lum = float(np.median(np.max(corners, axis=1)))
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    bright_vivid_ratio = float(np.mean((hsv[:, :, 2] > 180) & (hsv[:, :, 1] > 90)))
    if corner_lum < 65 and bright_vivid_ratio > 0.015:
        return "neon_glow"

    # Signature / stamp on bright paper: mostly bright background + sparse dark strokes.
    bright_ratio = float(np.mean(gray > 210))
    dark_ratio = float(np.mean(gray < 110))
    sat = hsv[:, :, 1]
    low_sat_ratio = float(np.mean(sat < 35))
    if bright_ratio > 0.72 and 0.005 < dark_ratio < 0.25 and low_sat_ratio > 0.85:
        return "signature"

    # Document photo (moderate bright neutral paper region + visible text edge density)
    edges = cv2.Canny(gray, 80, 180)
    edge_ratio = float(np.mean(edges > 0))
    if low_sat_ratio > 0.65 and float(np.mean(gray > 140)) > 0.45 and edge_ratio > 0.03:
        return "document"

    # Count distinct quantized colors to differentiate flat logos from natural photos.
    quant = (small // 32) * 32
    unique_colors = len(np.unique(quant.reshape(-1, 3), axis=0))
    if unique_colors < 36:
        return "logo"

    # Check if already transparent with multiple separated objects.
    if float(np.mean(alpha < 20)) > 0.15:
        fg = (alpha > 30).astype(np.uint8)
        n, _, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
        big = sum(1 for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > (h * w * 0.015))
        if big >= 2:
            return "multi_object"

    return "photo"


def inspect_image(img: Image.Image, file_size_bytes: int = 0) -> dict[str, Any]:
    dpi = img.info.get("dpi", (72, 72))
    dpi_val = int(round(dpi[0])) if isinstance(dpi, (tuple, list)) and dpi else 72
    rgba = np.array(img.convert("RGBA"))
    h, w = rgba.shape[:2]

    has_alpha = bool(np.any(rgba[:, :, 3] < 250))
    transparent_ratio = round(float(np.mean(rgba[:, :, 3] < 20)), 4)

    checker_info = detect_checkerboard(rgba)
    category = _estimate_category(rgba, checker_info)

    # Detect bright/white studio backdrop or white-bordered logo/sticker so Studio offers 1-click removal.
    b_px = max(4, min(20, min(h, w) // 16))
    border_rgb = np.concatenate(
        [
            rgba[:b_px, :, :3].reshape(-1, 3),
            rgba[-b_px:, :, :3].reshape(-1, 3),
            rgba[:, :b_px, :3].reshape(-1, 3),
            rgba[:, -b_px:, :3].reshape(-1, 3),
        ],
        axis=0,
    ).astype(np.float32)
    b_lum = border_rgb.mean(axis=1)
    b_sat = border_rgb.max(axis=1) - border_rgb.min(axis=1)
    white_border_ratio = round(float(np.mean((b_lum >= 220.0) & (b_sat <= 26.0))), 4)

    rgb_f = rgba[:, :, :3].astype(np.float32)
    small_w = cv2.resize(rgb_f, (min(w, 256), min(h, 256)), interpolation=cv2.INTER_AREA)
    s_lum = small_w.mean(axis=2)
    s_sat = small_w.max(axis=2) - small_w.min(axis=2)
    white_total_ratio = round(float(np.mean((s_lum >= 225.0) & (s_sat <= 24.0))), 4)
    white_logo_detected = bool(
        (category == "logo" and white_total_ratio >= 0.08)
        or (white_border_ratio >= 0.55 and white_total_ratio >= 0.14 and category not in ("document", "signature"))
    )

    # Recommend smart defaults for Dropdown + Checkbox!
    recommended: dict[str, Any] = {
        "mode": category,
        "anti_checkerboard": bool(checker_info["detected"]),
        "ai_cutout": category in ("photo", "portrait") or (not has_alpha and category != "signature"),
        "make_hd": max(w, h) < 900,
        "vectorize": category in ("logo", "signature"),
        "signature_mode": category == "signature",
        "auto_trim": True,
        "defringe": True,
        "white_remove_mode": "outer_and_gaps" if white_logo_detected else "off",
    }
    if category == "logo":
        recommended["vectorize_engine"] = "vtracer"
        recommended["vectorize_preset"] = "logo_flat"
    elif category == "signature":
        recommended["vectorize_engine"] = "potrace"
        recommended["vectorize_preset"] = "bw_sketch"
        recommended["ai_cutout"] = False
    elif category == "checkerboard":
        recommended["ai_cutout"] = False
        recommended["vectorize"] = False
    elif category == "neon_glow":
        recommended["anti_checkerboard"] = False
        recommended["ai_cutout"] = False
        recommended["neon_glow"] = True
        recommended["auto_trim"] = False
    elif category == "document":
        recommended["anti_checkerboard"] = False
        recommended["ai_cutout"] = False
        recommended["doc_scan"] = True
        recommended["auto_trim"] = False

    return {
        "image_info": {
            "width": w,
            "height": h,
            "dpi": dpi_val,
            "mode": img.mode,
            "has_alpha": has_alpha,
            "transparent_ratio": transparent_ratio,
            "file_size_bytes": file_size_bytes,
            "is_low_res": max(w, h) < 900,
        },
        "detection": {
            "fake_checkerboard": checker_info,
            "category": category,
            "white_logo_detected": white_logo_detected,
            "white_border_ratio": white_border_ratio,
            "white_total_ratio": white_total_ratio,
        },
        "recommended": recommended,
    }
