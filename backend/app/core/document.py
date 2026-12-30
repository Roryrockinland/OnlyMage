from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.core.prefix import perspective_deskew


def _fit_page_canvas(rgb: np.ndarray, paper: str = "original", dpi: int = 300) -> np.ndarray:
    """Fit flattened scan cleanly onto standard paper sizes at requested DPI (capped safely for RAM)."""
    if not paper or paper == "original":
        return rgb
    scale = min(1.0, 300.0 / max(dpi, 72))
    # Ratios in pixels at 300 DPI (or scaled proportionally)
    targets = {
        "A4": (int(2480 * (dpi / 300.0)), int(3508 * (dpi / 300.0))),
        "F4": (int(2550 * (dpi / 300.0)), int(3900 * (dpi / 300.0))),
        "Letter": (int(2550 * (dpi / 300.0)), int(3300 * (dpi / 300.0))),
        "KTP": (int(1011 * (dpi / 300.0)), int(638 * (dpi / 300.0))),  # 85.6 x 54 mm
    }
    if paper not in targets:
        return rgb
    tw, th = targets[paper]
    # Hard cap to avoid blowing memory on 600 DPI huge sheets
    max_side = 4200
    if max(tw, th) > max_side:
        f = max_side / max(tw, th)
        tw, th = int(tw * f), int(th * f)

    h, w = rgb.shape[:2]
    # Rotate page to match orientation if needed
    if (w > h) != (tw > th) and paper != "KTP":
        tw, th = th, tw
    margin = int(min(tw, th) * (0.02 if paper == "KTP" else 0.04))
    sc = min((tw - 2 * margin) / max(w, 1), (th - 2 * margin) / max(h, 1))
    nw, nh = max(1, int(w * sc)), max(1, int(h * sc))
    resized = np.array(Image.fromarray(rgb, "RGB").resize((nw, nh), Image.Resampling.LANCZOS))
    canvas = np.full((th, tw, 3), 255, dtype=np.uint8)
    ox = (tw - nw) // 2
    oy = (th - nh) // 2
    canvas[oy : oy + nh, ox : ox + nw] = resized
    return canvas


def _estimate_background_fast(gray_or_l: np.ndarray, ksize: int) -> np.ndarray:
    """Estimate uneven illumination on a downsampled copy (100x faster, identical smooth lighting map)."""
    h, w = gray_or_l.shape[:2]
    max_bg_side = 512
    if max(h, w) <= max_bg_side:
        k = max(25, ksize | 1)
        return cv2.GaussianBlur(gray_or_l, (k, k), 0)
    sc = max_bg_side / max(h, w)
    sw, sh = max(32, int(round(w * sc))), max(32, int(round(h * sc)))
    small = cv2.resize(gray_or_l, (sw, sh), interpolation=cv2.INTER_AREA)
    sk = max(15, (int(round(ksize * sc))) | 1)
    bg_small = cv2.GaussianBlur(small, (sk, sk), 0)
    return cv2.resize(bg_small, (w, h), interpolation=cv2.INTER_LINEAR)


def scan_document(
    rgba: np.ndarray,
    preset: str = "color_scan",
    contrast: float = 1.25,
    paper: str = "original",
    dpi: int = 300,
    auto_deskew: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """
    CamScanner-style 100% local document restorer:
    1) Auto perspective flatten (deskew)
    2) Shadow & uneven illumination removal (fast downsampled background division)
    3) Preset: color_scan (keeps stamps/KTP colors vivid), grayscale, bw_crisp, or flatten_only
    4) Gentle text sharpening + optional standard paper fit (A4 / F4 / Letter / KTP)
    """
    work = rgba.copy()
    deskewed = False
    if auto_deskew:
        work, deskewed = perspective_deskew(work)

    # Composite onto white if input had transparency.
    alpha = work[:, :, 3:4].astype(np.float32) / 255.0
    rgb = (work[:, :, :3].astype(np.float32) * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
    h, w = rgb.shape[:2]
    k = max(31, (min(h, w) // 7) | 1)

    if preset == "flatten_only":
        out_rgb = rgb
    elif preset == "bw_crisp":
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        bg = _estimate_background_fast(gray, k)
        norm = np.clip((gray.astype(np.float32) / np.maximum(bg.astype(np.float32), 1.0)) * 255.0, 0, 255).astype(np.uint8)
        bw = cv2.adaptiveThreshold(norm, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 11)
        out_rgb = cv2.cvtColor(bw, cv2.COLOR_GRAY2RGB)
    elif preset == "grayscale":
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        bg = _estimate_background_fast(gray, k)
        norm = np.clip((gray.astype(np.float32) / np.maximum(bg.astype(np.float32), 1.0)) * 252.0, 0, 255)
        norm = np.clip((norm - 128.0) * contrast + 148.0, 0, 255).astype(np.uint8)
        blur = cv2.GaussianBlur(norm, (0, 0), 0.9)
        sharp = cv2.addWeighted(norm, 1.35, blur, -0.35, 0)
        out_rgb = cv2.cvtColor(np.clip(sharp, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2RGB)
    else:  # color_scan (default — preserves stamps, signatures, KTP photos & holograms!)
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        L = lab[:, :, 0]
        bg = _estimate_background_fast(L, k)
        L_norm = np.clip((L / np.maximum(bg, 1.0)) * 248.0, 0, 255)
        L_enh = np.clip((L_norm - 128.0) * contrast + 142.0, 0, 255)
        L_blur = cv2.GaussianBlur(L_enh, (0, 0), 0.9)
        lab[:, :, 0] = np.clip(L_enh * 1.28 - L_blur * 0.28, 0, 255)
        lab[:, :, 1] = np.clip((lab[:, :, 1] - 128.0) * 1.08 + 128.0, 0, 255)
        lab[:, :, 2] = np.clip((lab[:, :, 2] - 128.0) * 1.08 + 128.0, 0, 255)
        out_rgb = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2RGB)

    out_rgb = _fit_page_canvas(out_rgb, paper=paper, dpi=dpi)
    out_rgba = np.dstack([out_rgb, np.full(out_rgb.shape[:2], 255, dtype=np.uint8)])
    return out_rgba, {
        "applied": True,
        "preset": preset,
        "deskewed": deskewed,
        "paper": paper,
        "dpi": dpi,
    }


def auto_layout_sheet(
    images: list[np.ndarray],
    template: str = "grid_4",
    dpi: int = 300,
    cut_guides: bool = True,
) -> np.ndarray:
    """
    Arrange 1 or more photos/scans/KTP/pas-foto neatly onto one crisp printable sheet (A4 / 4R).
    Supported templates:
      - ktp_a4: KTP front/back exact physical size (85.6x54mm) centered vertically on A4
      - pas_foto_3x4_4r: repeat photo cleanly as 3x4 cm on 4R sheet
      - pas_foto_4x6_4r: repeat photo cleanly as 4x6 cm on 4R sheet
      - pas_foto_2x3_4r: repeat photo cleanly as 2x3 cm on 4R sheet
      - grid_2 / grid_4 / grid_6 / grid_9: uniform grid on A4
    """
    scale = min(1.0, 300.0 / max(dpi, 72))
    px_per_mm = dpi / 25.4

    def fit_cover(arr: np.ndarray, tw: int, th: int) -> np.ndarray:
        h, w = arr.shape[:2]
        sc = max(tw / max(w, 1), th / max(h, 1))
        nw, nh = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
        resized = Image.fromarray(arr, "RGBA").resize((nw, nh), Image.Resampling.LANCZOS)
        # Keep bias slightly higher for portrait faces (headroom!)
        x0 = max(0, (nw - tw) // 2)
        y0 = max(0, int((nh - th) * 0.25))
        return np.array(resized.crop((x0, y0, x0 + tw, y0 + th)))

    def fit_contain(arr: np.ndarray, tw: int, th: int) -> np.ndarray:
        h, w = arr.shape[:2]
        sc = min(tw / max(w, 1), th / max(h, 1))
        nw, nh = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
        resized = np.array(Image.fromarray(arr, "RGBA").resize((nw, nh), Image.Resampling.LANCZOS))
        cell = np.full((th, tw, 4), 255, dtype=np.uint8)
        ox = (tw - nw) // 2
        oy = (th - nh) // 2
        cell[oy : oy + nh, ox : ox + nw] = resized
        return cell

    if template.startswith("pas_foto_"):
        # 4R sheet = 102 x 152 mm
        sw, sh = int(round(102 * px_per_mm)), int(round(152 * px_per_mm))
        if max(sw, sh) > 3600:
            f = 3600 / max(sw, sh)
            sw, sh = int(sw * f), int(sh * f)
            px_per_mm *= f
        sizes_mm = {
            "pas_foto_2x3_4r": (20, 30, 4, 4),
            "pas_foto_3x4_4r": (28, 38, 3, 3),
            "pas_foto_4x6_4r": (38, 56, 2, 2),
        }
        cw_mm, ch_mm, cols, rows = sizes_mm.get(template, (28, 38, 3, 3))
        cw, ch = int(round(cw_mm * px_per_mm)), int(round(ch_mm * px_per_mm))
        gap = max(12, int(round(3.5 * px_per_mm)))
        total_w = cols * cw + (cols - 1) * gap
        total_h = rows * ch + (rows - 1) * gap
        ox0 = max(8, (sw - total_w) // 2)
        oy0 = max(8, (sh - total_h) // 2)

        sheet = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))
        draw = ImageDraw.Draw(sheet)
        idx = 0
        for r in range(rows):
            for c in range(cols):
                src = images[idx % len(images)]
                tile = fit_cover(src, cw, ch)
                x = ox0 + c * (cw + gap)
                y = oy0 + r * (ch + gap)
                sheet.alpha_composite(Image.fromarray(tile, "RGBA"), (x, y))
                if cut_guides:
                    draw.rectangle((x, y, x + cw, y + ch), outline=(180, 185, 195, 255), width=2)
                idx += 1
        return np.array(sheet)

    # A4 sheet templates
    sw, sh = int(round(210 * px_per_mm)), int(round(297 * px_per_mm))
    if max(sw, sh) > 3600:
        f = 3600 / max(sw, sh)
        sw, sh = int(sw * f), int(sh * f)
        px_per_mm *= f
    sheet = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))
    draw = ImageDraw.Draw(sheet)

    if template == "ktp_a4":
        cw, ch = int(round(85.6 * px_per_mm)), int(round(54.0 * px_per_mm))
        gap = int(round(18 * px_per_mm))
        slots = min(max(len(images), 1), 2)
        total_h = slots * ch + (slots - 1) * gap
        oy0 = (sh - total_h) // 2
        ox = (sw - cw) // 2
        for i in range(slots):
            tile = fit_contain(images[i % len(images)], cw, ch)
            y = oy0 + i * (ch + gap)
            sheet.alpha_composite(Image.fromarray(tile, "RGBA"), (ox, y))
            if cut_guides:
                draw.rectangle((ox, y, ox + cw, y + ch), outline=(170, 175, 185, 255), width=2)
        return np.array(sheet)

    grid_map = {"grid_2": (1, 2), "grid_4": (2, 2), "grid_6": (2, 3), "grid_9": (3, 3)}
    cols, rows = grid_map.get(template, (2, 2))
    margin = int(round(12 * px_per_mm))
    gap = int(round(8 * px_per_mm))
    cw = (sw - 2 * margin - (cols - 1) * gap) // cols
    ch = (sh - 2 * margin - (rows - 1) * gap) // rows
    for i in range(min(len(images), cols * rows)):
        r, c = divmod(i, cols)
        tile = fit_contain(images[i], cw, ch)
        x = margin + c * (cw + gap)
        y = margin + r * (ch + gap)
        sheet.alpha_composite(Image.fromarray(tile, "RGBA"), (x, y))
        if cut_guides:
            draw.rectangle((x, y, x + cw, y + ch), outline=(200, 205, 212, 255), width=2)
    return np.array(sheet)
