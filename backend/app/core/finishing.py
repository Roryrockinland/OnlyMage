from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def hex_to_rgb(hx: str) -> tuple[int, int, int]:
    s = hx.strip().lstrip("#")
    if len(s) != 6:
        return (255, 255, 255)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def auto_trim(rgba: np.ndarray, padding_px: int = 0) -> np.ndarray:
    alpha = rgba[:, :, 3]
    ys, xs = np.where(alpha > 12)
    if len(ys) == 0:
        return rgba
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop = rgba[y0:y1, x0:x1]
    if padding_px > 0:
        return np.pad(crop, ((padding_px, padding_px), (padding_px, padding_px), (0, 0)), mode="constant", constant_values=0)
    return crop


def resize_aspect_canvas(rgba: np.ndarray, ratio: str = "original", dpi: int = 300) -> np.ndarray:
    if ratio in ("original", "", None):
        return rgba
    h, w = rgba.shape[:2]
    targets = {
        "1:1": (1, 1),
        "4:5": (4, 5),
        "16:9": (16, 9),
        "A4": (2480, 3508) if dpi >= 300 else (1240, 1754),
        "A3": (3508, 4961) if dpi >= 300 else (1754, 2480),
        "DTF": (2362, 3543),  # scaled portrait aspect (~58x100cm manageable memory)
    }
    if ratio not in targets:
        return rgba
    tw, th = targets[ratio]
    if ratio in ("1:1", "4:5", "16:9"):
        # Preserve original longest edge cleanly.
        base = max(w, h)
        if tw >= th:
            cw, ch = base, int(round(base * th / tw))
        else:
            ch, cw = base, int(round(base * tw / th))
    else:
        cw, ch = tw, th

    scale = min((cw * 0.88) / max(w, 1), (ch * 0.88) / max(h, 1))
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    resized = np.array(Image.fromarray(rgba, mode="RGBA").resize((nw, nh), Image.Resampling.LANCZOS))
    canvas = np.zeros((ch, cw, 4), dtype=np.uint8)
    ox = (cw - nw) // 2
    oy = (ch - nh) // 2
    canvas[oy : oy + nh, ox : ox + nw] = resized
    return canvas


def build_sticker_border(
    rgba: np.ndarray,
    width_px: int = 18,
    color_hex: str = "#FFFFFF",
    include_cutline_svg: bool = True,
) -> tuple[np.ndarray, np.ndarray, str | None]:
    """
    Returns (combined_rgba, border_only_rgba, cutline_svg_or_None)
    so PSD export can place Sticker Border on its own layer and SVG has a magenta CUTLINE!
    """
    pad = max(4, width_px + 6)
    padded = np.pad(rgba, ((pad, pad), (pad, pad), (0, 0)), mode="constant", constant_values=0)
    alpha = padded[:, :, 3]
    fg = (alpha > 30).astype(np.uint8)

    # Fast O(H*W) Euclidean distance transform regardless of border width (smooth rounded corners!).
    dist_out = cv2.distanceTransform((1 - fg).astype(np.uint8), cv2.DIST_L2, 5)
    # Anti-aliased 1.5px soft transition at exact radius `width_px`.
    border_alpha = np.clip((float(width_px) + 0.75 - dist_out) / 1.5, 0.0, 1.0)
    border_alpha = (border_alpha * 255.0).astype(np.uint8)
    border_alpha[fg == 1] = 255

    r, g, b = hex_to_rgb(color_hex)
    border_layer = np.zeros_like(padded)
    border_layer[:, :, 0] = r
    border_layer[:, :, 1] = g
    border_layer[:, :, 2] = b
    border_layer[:, :, 3] = border_alpha

    # Composite subject on top of sticker border.
    b_img = Image.fromarray(border_layer, mode="RGBA")
    s_img = Image.fromarray(padded, mode="RGBA")
    combined = np.array(Image.alpha_composite(b_img, s_img))

    cutline_svg = None
    if include_cutline_svg:
        h, w = padded.shape[:2]
        contours, _ = cv2.findContours((border_alpha > 120).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_TC89_KCOS)
        d_list = []
        for cnt in contours:
            if cv2.contourArea(cnt) < 60:
                continue
            eps = 0.0025 * cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, eps, True).reshape(-1, 2)
            if len(approx) >= 3:
                d_list.append(
                    f"M {approx[0][0]} {approx[0][1]} " + " ".join(f"L {x} {y}" for x, y in approx[1:]) + " Z"
                )
        d_attr = " ".join(d_list)
        cutline_svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<g id="CUTLINE"><path d="{d_attr}" fill="none" stroke="#FF00AA" stroke-width="2"/></g>'
            f"</svg>"
        )

    return combined, border_layer, cutline_svg


def build_white_underbase(rgba: np.ndarray, choke_px: int = 2) -> np.ndarray:
    """Create choked White Ink Underbase layer for DTF / dark garment screen printing."""
    alpha = (rgba[:, :, 3] > 20).astype(np.uint8) * 255
    if choke_px > 0:
        k = max(3, (choke_px * 2 + 1) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        choked = cv2.erode(alpha, kernel, iterations=1)
    else:
        choked = alpha
    under = np.zeros_like(rgba)
    under[:, :, :3] = 255
    under[:, :, 3] = choked
    return under


def apply_halftone(rgba: np.ndarray, dot_size: int = 8, dpi: int = 300) -> np.ndarray:
    """
    Convert subject to crisp screen-print halftone dot pattern preserving alpha.
    Higher raster DPI produces finer, denser print-ready dots!
    """
    h, w = rgba.shape[:2]
    gray = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2GRAY)
    alpha = rgba[:, :, 3]
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    dpi_factor = {72: 1.5, 150: 1.15, 300: 1.0, 600: 0.7}.get(int(dpi), 1.0)
    step = max(3, int(round(max(4, int(dot_size)) * dpi_factor)))
    gh = max(1, (h + step - 1) // step)
    gw = max(1, (w + step - 1) // step)
    gray_grid = cv2.resize(gray, (gw, gh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    alpha_grid = cv2.resize(alpha, (gw, gh), interpolation=cv2.INTER_AREA)

    ys, xs = np.where(alpha_grid >= 30)
    for gy, gx in zip(ys.tolist(), xs.tolist()):
        radius = (1.0 - float(gray_grid[gy, gx])) * (step * 0.52)
        if radius > 0.5:
            cx = gx * step + step * 0.5
            cy = gy * step + step * 0.5
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=(15, 15, 20, 255))
    return np.array(canvas)


def replace_background_gradient(rgba: np.ndarray, top_hex: str = "#0B5ED7", bottom_hex: str = "#063A87") -> np.ndarray:
    """Studio vertical gradient background ideal for Pas Foto / portraits."""
    r1, g1, b1 = hex_to_rgb(top_hex)
    r2, g2, b2 = hex_to_rgb(bottom_hex)
    h, w = rgba.shape[:2]
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    bg = np.zeros((h, w, 4), dtype=np.uint8)
    bg[:, :, 0] = np.clip(r1 * (1 - t) + r2 * t, 0, 255).astype(np.uint8)
    bg[:, :, 1] = np.clip(g1 * (1 - t) + g2 * t, 0, 255).astype(np.uint8)
    bg[:, :, 2] = np.clip(b1 * (1 - t) + b2 * t, 0, 255).astype(np.uint8)
    bg[:, :, 3] = 255
    return np.array(Image.alpha_composite(Image.fromarray(bg, "RGBA"), Image.fromarray(rgba, "RGBA")))


def add_security_watermark(rgba: np.ndarray, text: str = "HANYA UNTUK VERIFIKASI") -> np.ndarray:
    """Repeating diagonal semi-transparent watermark for KTP/SIM/sensitive document protection."""
    label = (text or "").strip()
    if not label:
        return rgba
    h, w = rgba.shape[:2]
    diag = int(math.hypot(w, h)) + 64
    layer = Image.new("RGBA", (diag, diag), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    font_size = max(14, min(w, h) // 20)
    try:
        font = ImageFont.truetype("arialbd.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = max(24, bbox[2] - bbox[0]), max(16, bbox[3] - bbox[1])
    step_x = tw + max(48, font_size * 2)
    step_y = th + max(64, font_size * 3)
    for row, y in enumerate(range(0, diag, step_y)):
        off = (step_x // 2) if (row % 2 == 1) else 0
        for x in range(-off, diag, step_x):
            draw.text((x, y), label, fill=(220, 38, 38, 72), font=font)
    rot = layer.rotate(28, resample=Image.Resampling.BICUBIC)
    ox = (rot.width - w) // 2
    oy = (rot.height - h) // 2
    cropped = rot.crop((ox, oy, ox + w, oy + h))
    return np.array(Image.alpha_composite(Image.fromarray(rgba, "RGBA"), cropped))


def apply_censor_boxes(
    rgba: np.ndarray,
    boxes: list[dict[str, float]],
    mode: str = "blur",
    strength: int = 25,
) -> np.ndarray:
    """
    Opt-in non-destructive censor tool for NIK / bank numbers / signatures.
    Each box uses normalized coordinates {x, y, w, h} in [0..1].
    """
    if not boxes:
        return rgba
    out = rgba.copy()
    h, w = out.shape[:2]
    for box in boxes:
        x0 = max(0, int(round(float(box.get("x", 0)) * w)))
        y0 = max(0, int(round(float(box.get("y", 0)) * h)))
        bw = max(1, int(round(float(box.get("w", 0)) * w)))
        bh = max(1, int(round(float(box.get("h", 0)) * h)))
        x1 = min(w, x0 + bw)
        y1 = min(h, y0 + bh)
        if x1 <= x0 or y1 <= y0:
            continue
        roi = out[y0:y1, x0:x1, :3]
        if mode == "black":
            out[y0:y1, x0:x1, :3] = 0
        elif mode == "pixelate":
            px = max(4, min(40, int(strength // 2) + 4))
            rh, rw = roi.shape[:2]
            small = cv2.resize(roi, (max(1, rw // px), max(1, rh // px)), interpolation=cv2.INTER_LINEAR)
            out[y0:y1, x0:x1, :3] = cv2.resize(small, (rw, rh), interpolation=cv2.INTER_NEAREST)
        else:  # blur
            k = max(5, (int(strength) | 1))
            if k % 2 == 0:
                k += 1
            out[y0:y1, x0:x1, :3] = cv2.GaussianBlur(roi, (k, k), 0)
    return out


def apply_shadow(rgba: np.ndarray, shadow_type: str = "contact") -> tuple[np.ndarray, np.ndarray]:
    """Return (combined_rgba, shadow_only_rgba) for non-destructive PSD layers."""
    h, w = rgba.shape[:2]
    pad = max(16, min(80, max(h, w) // 12))
    padded = np.pad(rgba, ((pad, pad + pad // 2), (pad, pad), (0, 0)), mode="constant", constant_values=0)
    ph, pw = padded.shape[:2]

    shadow = np.zeros((ph, pw, 4), dtype=np.uint8)
    alpha = padded[:, :, 3]

    if shadow_type == "contact":
        ys, xs = np.where(alpha > 40)
        if len(ys) > 0:
            y_max = int(ys.max())
            x_min, x_max = int(xs.min()), int(xs.max())
            cx = (x_min + x_max) // 2
            rx = max(16, int((x_max - x_min) * 0.42))
            ry = max(8, int(max(12, ph * 0.035)))
            s_img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
            d = ImageDraw.Draw(s_img)
            d.ellipse((cx - rx, y_max - ry // 2, cx + rx, y_max + ry + ry // 2), fill=(0, 0, 0, 95))
            s_arr = np.array(s_img)
            s_arr[:, :, 3] = cv2.GaussianBlur(s_arr[:, :, 3], (0, 0), max(4.0, ry * 0.9))
            shadow = s_arr
    else:  # drop shadow
        shifted = np.zeros((ph, pw), dtype=np.uint8)
        ox, oy = max(4, pad // 6), max(6, pad // 4)
        shifted[oy:, ox:] = alpha[: ph - oy, : pw - ox]
        shadow[:, :, 3] = (cv2.GaussianBlur(shifted, (0, 0), max(6.0, pad * 0.25)) * 0.55).astype(np.uint8)

    combined = np.array(Image.alpha_composite(Image.fromarray(shadow, "RGBA"), Image.fromarray(padded, "RGBA")))
    return combined, shadow


def replace_background(rgba: np.ndarray, color_hex: str = "#FFFFFF") -> np.ndarray:
    r, g, b = hex_to_rgb(color_hex)
    h, w = rgba.shape[:2]
    bg = Image.new("RGBA", (w, h), (r, g, b, 255))
    fg = Image.fromarray(rgba, mode="RGBA")
    return np.array(Image.alpha_composite(bg, fg))


def add_watermark(rgba: np.ndarray, text: str = "OnlyMage") -> np.ndarray:
    if not text.strip():
        return rgba
    img = Image.fromarray(rgba, mode="RGBA")
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font_size = max(16, min(img.size) // 18)
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = img.size[0] - tw - max(16, font_size)
    y = img.size[1] - th - max(16, font_size)
    draw.text((x, y), text, fill=(0, 230, 90, 125), font=font)
    return np.array(Image.alpha_composite(img, overlay))


def spot_color_separation(rgba: np.ndarray, max_colors: int = 4) -> list[tuple[str, np.ndarray]]:
    """Separate multi-color artwork into 1 PNG per ink color with registration crosses for screen printing."""
    alpha = rgba[:, :, 3]
    opaque = alpha > 80
    if np.sum(opaque) < 32:
        return []

    pix = rgba[:, :, :3][opaque].astype(np.float32)
    sample = pix[:: max(1, len(pix) // 8000)]
    k = max(2, min(max_colors, len(np.unique(sample.astype(np.uint8), axis=0))))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, _, centers = cv2.kmeans(sample, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)

    h, w = rgba.shape[:2]
    all_rgb = rgba[:, :, :3].astype(np.float32)
    assign = np.zeros((h, w), dtype=np.int32)
    best_dist_sq = np.full((h, w), np.inf, dtype=np.float32)
    for idx_c, c in enumerate(centers):
        diff = all_rgb - c[None, None, :]
        dist_sq = diff[:, :, 0] * diff[:, :, 0] + diff[:, :, 1] * diff[:, :, 1] + diff[:, :, 2] * diff[:, :, 2]
        better = dist_sq < best_dist_sq
        assign[better] = idx_c
        best_dist_sq[better] = dist_sq[better]

    plates: list[tuple[str, np.ndarray]] = []
    for i, c in enumerate(centers):
        hx = f"#{int(round(c[0])):02X}{int(round(c[1])):02X}{int(round(c[2])):02X}"
        mask = opaque & (assign == i)
        if np.sum(mask) < 40:
            continue
        plate = np.zeros((h, w, 4), dtype=np.uint8)
        plate[mask, 0] = 0
        plate[mask, 1] = 0
        plate[mask, 2] = 0
        plate[mask, 3] = 255
        # Add 4 corner registration crosses (+)
        pimg = Image.fromarray(plate, mode="RGBA")
        d = ImageDraw.Draw(pimg)
        off = max(14, min(h, w) // 25)
        arm = max(8, off // 2)
        for cx, cy in ((off, off), (w - off, off), (off, h - off), (w - off, h - off)):
            d.line((cx - arm, cy, cx + arm, cy), fill=(0, 0, 0, 255), width=2)
            d.line((cx, cy - arm, cx, cy + arm), fill=(0, 0, 0, 255), width=2)
            d.ellipse((cx - arm // 2, cy - arm // 2, cx + arm // 2, cy + arm // 2), outline=(0, 0, 0, 255), width=1)
        plates.append((hx, np.array(pimg)))
    return plates


def pack_gang_sheet(images: list[np.ndarray], paper: str = "A3", gap_px: int = 24) -> np.ndarray:
    """Shelf-pack multiple transparent cutouts onto one printable sheet (A4/A3/DTF)."""
    papers = {
        "A4": (1240, 1754),
        "A3": (1754, 2480),
        "DTF": (2200, 3200),
    }
    sw, sh = papers.get(paper.upper(), (1754, 2480))
    sheet = np.zeros((sh, sw, 4), dtype=np.uint8)

    # Sort tallest first for compact shelf packing.
    items = sorted(images, key=lambda im: -im.shape[0])
    x, y, row_h = gap_px, gap_px, 0
    for im in items:
        ih, iw = im.shape[:2]
        # Scale down individual sticker if wider than sheet.
        max_item_w = sw - 2 * gap_px
        max_item_h = sh - 2 * gap_px
        if iw > max_item_w or ih > max_item_h:
            sc = min(max_item_w / iw, max_item_h / ih)
            im = np.array(Image.fromarray(im, "RGBA").resize((max(1, int(iw * sc)), max(1, int(ih * sc))), Image.Resampling.LANCZOS))
            ih, iw = im.shape[:2]
        if x + iw + gap_px > sw:
            x = gap_px
            y += row_h + gap_px
            row_h = 0
        if y + ih + gap_px > sh:
            break
        sheet[y : y + ih, x : x + iw] = im
        x += iw + gap_px
        row_h = max(row_h, ih)
    return sheet
