from __future__ import annotations

import re
from typing import Any

import cv2
import numpy as np


def _rgb_to_cmyk(r: int, g: int, b: int) -> tuple[int, int, int, int]:
    if (r, g, b) == (0, 0, 0):
        return 0, 0, 0, 100
    rp, gp, bp = r / 255.0, g / 255.0, b / 255.0
    k = 1.0 - max(rp, gp, bp)
    c = (1.0 - rp - k) / (1.0 - k)
    m = (1.0 - gp - k) / (1.0 - k)
    y = (1.0 - bp - k) / (1.0 - k)
    return int(round(c * 100)), int(round(m * 100)), int(round(y * 100)), int(round(k * 100))


def extract_palette(rgba: np.ndarray, n_colors: int = 6) -> list[dict[str, Any]]:
    """Extract dominant opaque brand colors as HEX, RGB, CMYK and share percentage."""
    alpha = rgba[:, :, 3]
    pix = rgba[:, :, :3][alpha > 128]
    if len(pix) < 16:
        pix = rgba[:, :, :3].reshape(-1, 3)

    sample = pix.astype(np.float32)
    if len(sample) > 10000:
        idx = np.linspace(0, len(sample) - 1, 10000, dtype=int)
        sample = sample[idx]

    k = max(1, min(n_colors, len(np.unique(sample.astype(np.uint8), axis=0))))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 25, 1.0)
    _, labels, centers = cv2.kmeans(sample, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)

    counts = np.bincount(labels.ravel(), minlength=k)
    order = np.argsort(-counts)
    total = float(len(labels))

    palette: list[dict[str, Any]] = []
    for i in order:
        r, g, b = [int(np.clip(round(v), 0, 255)) for v in centers[i]]
        c, m, y, kk = _rgb_to_cmyk(r, g, b)
        palette.append(
            {
                "hex": f"#{r:02X}{g:02X}{b:02X}",
                "rgb": [r, g, b],
                "cmyk": [c, m, y, kk],
                "ratio": round(float(counts[i]) / max(total, 1.0), 4),
            }
        )
    return palette


def extract_svg_colors(svg_text: str) -> list[str]:
    matches = re.findall(r'fill="(#[0-9A-Fa-f]{6})"', svg_text)
    seen: dict[str, int] = {}
    for m in matches:
        key = m.upper()
        seen[key] = seen.get(key, 0) + 1
    return [k for k, _ in sorted(seen.items(), key=lambda kv: -kv[1])]


def recolor_svg(svg_text: str, color_map: dict[str, str]) -> str:
    """Replace hex colors inside SVG cleanly (case-insensitive)."""
    norm_map = {k.strip().upper(): v.strip().upper() for k, v in color_map.items()}

    def repl(match: re.Match[str]) -> str:
        val = match.group(1).upper()
        if val in norm_map:
            return f'fill="{norm_map[val]}"'
        return match.group(0)

    out = re.sub(r'fill="(#[0-9A-Fa-f]{6})"', repl, svg_text, flags=re.IGNORECASE)

    def repl_style(match: re.Match[str]) -> str:
        val = match.group(1).upper()
        if val in norm_map:
            return f"fill:{norm_map[val]}"
        return match.group(0)

    out = re.sub(r"fill:(#[0-9A-Fa-f]{6})", repl_style, out, flags=re.IGNORECASE)
    return out
