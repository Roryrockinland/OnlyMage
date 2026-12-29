from __future__ import annotations

from typing import Any

import cv2
import numpy as np


def extract_neon_glow(
    rgba: np.ndarray,
    cutoff: int = 18,
    gamma: float = 0.85,
    boost: float = 1.25,
    corner_clean: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """
    Additive light extraction (Unscreen / Unmultiply) for neon signs, glow VFX, fire & light art.
    Removes dark/maroon/black backgrounds while preserving BOTH crisp glowing core lines
    AND smooth semi-transparent neon aura/splash!

    Returns:
      (combined_rgba, core_layer_rgba, glow_layer_rgba, metadata)
    """
    rgb = rgba[:, :, :3].astype(np.float32)
    h, w = rgb.shape[:2]

    # Estimate dark background floor from corners (robust against central glow)
    c_sz = max(6, min(28, min(h, w) // 10))
    corners = np.concatenate(
        [
            rgb[:c_sz, :c_sz].reshape(-1, 3),
            rgb[:c_sz, -c_sz:].reshape(-1, 3),
            rgb[-c_sz:, :c_sz].reshape(-1, 3),
            rgb[-c_sz:, -c_sz:].reshape(-1, 3),
        ],
        axis=0,
    )
    # Use low percentile (25th) so a small corner icon does not skew the dark floor.
    floor_rgb = np.percentile(corners, 25, axis=0)
    # Clamp floor reasonably so we only subtract genuinely dark backdrops.
    floor_rgb = np.clip(floor_rgb, 0.0, 95.0)

    # Light energy above dark floor
    delta = np.maximum(0.0, rgb - floor_rgb[None, None, :])
    energy = np.max(delta, axis=2)  # peak channel intensity [0..255]

    cut = float(np.clip(cutoff, 0, 120))
    denom = max(255.0 - cut, 1.0)
    alpha_norm = np.clip((energy - cut) / denom, 0.0, 1.0)
    # Smooth gamma curve preserves delicate outer glow aura.
    g = float(np.clip(gamma, 0.35, 2.0))
    alpha_norm = np.power(alpha_norm, g)

    # Color unmixing (un-premultiply) so glow keeps pure vivid neon color on any background.
    safe_a = np.maximum(alpha_norm, 0.06)[:, :, None]
    unmixed = delta / safe_a
    # Blend slightly with boosted original delta to keep whites hot & colors vivid without clipping noise.
    b = float(np.clip(boost, 0.6, 2.5))
    pure_rgb = np.clip(unmixed * (0.72 * b) + delta * (0.48 * b), 0.0, 255.0)

    # Suppress faint residual vignette specks far from glowing core.
    alpha_u8 = np.clip(alpha_norm * 255.0, 0, 255).astype(np.uint8)
    alpha_u8 = np.where(alpha_u8 < 6, 0, alpha_u8).astype(np.uint8)

    combined = np.zeros((h, w, 4), dtype=np.uint8)
    combined[:, :, :3] = pure_rgb.astype(np.uint8)
    combined[:, :, 3] = alpha_u8

    # Optional corner icon cleanup (e.g., Google Lens badge in screenshot corner)
    if corner_clean:
        combined = clean_corner_icons(combined)

    # Split into 2 editable PSD layers: Core (crisp bright tubes) & Glow Aura (soft splash)
    core_mask = np.clip((energy - 140.0) / 85.0, 0.0, 1.0)
    core_layer = combined.copy()
    core_layer[:, :, 3] = np.clip(combined[:, :, 3].astype(np.float32) * core_mask, 0, 255).astype(np.uint8)

    glow_layer = combined.copy()
    glow_layer[:, :, 3] = np.clip(combined[:, :, 3].astype(np.float32) * (1.0 - core_mask * 0.65), 0, 255).astype(np.uint8)

    transparent_ratio = round(float(np.mean(combined[:, :, 3] < 12)), 4)
    return combined, core_layer, glow_layer, {
        "applied": True,
        "floor_rgb": [int(round(x)) for x in floor_rgb],
        "cutoff": cut,
        "gamma": g,
        "boost": b,
        "transparent_ratio": transparent_ratio,
    }


def clean_corner_icons(rgba: np.ndarray, box_ratio: float = 0.14) -> np.ndarray:
    """
    Detect & remove small disconnected opaque/bright badges sitting tightly inside the bottom corners
    (like screenshot lens/watermark icons) using local Telea inpainting.
    """
    out = rgba.copy()
    h, w = out.shape[:2]
    bw = max(24, int(w * box_ratio))
    bh = max(24, int(h * box_ratio))

    # Build mask of compact disconnected corner components that don't extend into image center.
    fg = (out[:, :, 3] > 20).astype(np.uint8)
    nl, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    inpaint_mask = np.zeros((h, w), dtype=np.uint8)
    removed = False

    corners = [
        (0, h - bh, bw, h),          # bottom-left
        (w - bw, h - bh, w, h),      # bottom-right
    ]
    for i in range(1, nl):
        x = int(stats[i, cv2.CC_STAT_LEFT])
        y = int(stats[i, cv2.CC_STAT_TOP])
        cw = int(stats[i, cv2.CC_STAT_WIDTH])
        ch = int(stats[i, cv2.CC_STAT_HEIGHT])
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < 12 or area > (bw * bh * 0.95):
            continue
        x2, y2 = x + cw, y + ch
        for cx0, cy0, cx1, cy1 in corners:
            if x >= cx0 and y >= cy0 and x2 <= cx1 and y2 <= cy1:
                comp = labels == i
                inpaint_mask[comp] = 255
                removed = True
                break

    if removed:
        dil = cv2.dilate(inpaint_mask, np.ones((5, 5), np.uint8), iterations=1)
        out[:, :, 3] = np.where(dil > 0, 0, out[:, :, 3])
        # Also inpaint RGB gracefully if any alpha remains adjacent
        rgb_in = cv2.inpaint(out[:, :, :3], dil, 5, cv2.INPAINT_TELEA)
        out[:, :, :3] = np.where(dil[:, :, None] > 0, rgb_in, out[:, :, :3])

    return out


def inpaint_corner_patch(rgba: np.ndarray, corner: str = "bottom-left", size_ratio: float = 0.14) -> np.ndarray:
    """For opaque photos/documents: smoothly remove a small corner badge/date stamp using cv2.inpaint."""
    out = rgba.copy()
    h, w = out.shape[:2]
    bw = max(20, int(w * size_ratio))
    bh = max(20, int(h * size_ratio))
    mask = np.zeros((h, w), dtype=np.uint8)
    if corner == "bottom-left":
        mask[h - bh : h, 0:bw] = 255
    elif corner == "bottom-right":
        mask[h - bh : h, w - bw : w] = 255
    elif corner == "top-left":
        mask[0:bh, 0:bw] = 255
    elif corner == "top-right":
        mask[0:bh, w - bw : w] = 255
    if np.any(mask):
        out[:, :, :3] = cv2.inpaint(out[:, :, :3], mask, 5, cv2.INPAINT_TELEA)
    return out
