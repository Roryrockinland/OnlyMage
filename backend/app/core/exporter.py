from __future__ import annotations

import io
import json
import os
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from app.core.recolor import extract_palette


def atomic_write_bytes(target: Path, data: bytes) -> None:
    """Crash-safe atomic write: write .tmp -> flush -> fsync -> os.replace()."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, target)


def atomic_write_text(target: Path, text: str, encoding: str = "utf-8") -> None:
    atomic_write_bytes(target, text.encode(encoding))


def save_png_bytes(rgba: np.ndarray, dpi: int = 300, strip_exif: bool = True) -> bytes:
    img = Image.fromarray(rgba, mode="RGBA")
    buf = io.BytesIO()
    img.save(buf, format="PNG", dpi=(dpi, dpi), optimize=False)
    return buf.getvalue()


def save_webp_bytes(rgba: np.ndarray, quality: int = 92) -> bytes:
    img = Image.fromarray(rgba, mode="RGBA")
    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=quality, lossless=False)
    return buf.getvalue()


def save_jpg_bytes(
    rgba: np.ndarray,
    bg_rgb: tuple[int, int, int] = (255, 255, 255),
    dpi: int = 300,
    target_kb: int = 0,
) -> bytes:
    bg = Image.new("RGBA", (rgba.shape[1], rgba.shape[0]), (*bg_rgb, 255))
    comp = Image.alpha_composite(bg, Image.fromarray(rgba, mode="RGBA")).convert("RGB")
    if target_kb and target_kb > 0:
        max_bytes = int(target_kb) * 1024
        # Binary-search highest JPEG quality that fits under target_kb (CPNS/SSCASN/VISA ready!)
        work = comp
        for _ in range(4):
            lo, hi = 18, 95
            best: bytes | None = None
            while lo <= hi:
                mid = (lo + hi) // 2
                buf = io.BytesIO()
                work.save(buf, format="JPEG", quality=mid, optimize=True, dpi=(dpi, dpi))
                data = buf.getvalue()
                if len(data) <= max_bytes:
                    best = data
                    lo = mid + 1
                else:
                    hi = mid - 1
            if best is not None:
                return best
            # Still too large -> gently downscale 82% and retry
            work = work.resize((max(16, int(work.width * 0.82)), max(16, int(work.height * 0.82))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        work.save(buf, format="JPEG", quality=20, optimize=True, dpi=(dpi, dpi))
        return buf.getvalue()

    buf = io.BytesIO()
    comp.save(buf, format="JPEG", quality=94, dpi=(dpi, dpi))
    return buf.getvalue()


def save_multipage_pdf_bytes(images: list[np.ndarray], dpi: int = 300, title: str = "OnlyMage Multi-Page PDF") -> bytes:
    """Combine multiple scanned/arranged pages into one crisp multi-page PDF."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas as pdf_canvas

    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf)
    c.setTitle(title)
    for arr in images:
        h, w = arr.shape[:2]
        pt_w = (w / max(dpi, 72)) * 72.0
        pt_h = (h / max(dpi, 72)) * 72.0
        c.setPageSize((pt_w, pt_h))
        png_bytes = save_png_bytes(arr, dpi=dpi)
        c.drawImage(ImageReader(io.BytesIO(png_bytes)), 0, 0, width=pt_w, height=pt_h, mask="auto")
        c.showPage()
    c.save()
    return buf.getvalue()


def save_tiff_bytes(rgba: np.ndarray, dpi: int = 300, cmyk: bool = False) -> bytes:
    img = Image.fromarray(rgba, mode="RGBA")
    if cmyk:
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, img).convert("CMYK")
    buf = io.BytesIO()
    img.save(buf, format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi))
    return buf.getvalue()


def save_ico_bytes(rgba: np.ndarray) -> bytes:
    img = Image.fromarray(rgba, mode="RGBA")
    buf = io.BytesIO()
    img.save(buf, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return buf.getvalue()


def save_psd_bytes(
    layers: list[tuple[str, np.ndarray, bool]],
    dpi: int = 300,
) -> bytes:
    """
    Build a genuine multi-layer Adobe Photoshop .PSD file using pytoshop (no Photoshop needed!).
    Each item in layers: (layer_name, rgba_array, visible)
    """
    from pytoshop import codecs
    from pytoshop.enums import BlendMode, ColorMode, Compression
    from pytoshop.user import nested_layers

    if not layers:
        raise ValueError("No layers provided for PSD export.")

    max_h = max(arr.shape[0] for _, arr, _ in layers)
    max_w = max(arr.shape[1] for _, arr, _ in layers)

    psd_layers = []
    # pytoshop orders bottom-to-top; keep passed order bottom-to-top.
    for name, arr, visible in layers:
        h, w = arr.shape[:2]
        if (h, w) != (max_h, max_w):
            canvas = np.zeros((max_h, max_w, 4), dtype=np.uint8)
            oy = (max_h - h) // 2
            ox = (max_w - w) // 2
            canvas[oy : oy + h, ox : ox + w] = arr
            arr = canvas

        channels = {
            -1: arr[:, :, 3].copy(),
            0: arr[:, :, 0].copy(),
            1: arr[:, :, 1].copy(),
            2: arr[:, :, 2].copy(),
        }
        psd_layers.append(
            nested_layers.Image(
                name=name[:60],
                visible=bool(visible),
                opacity=255,
                blend_mode=BlendMode.normal,
                channels=channels,
            )
        )

    for comp in (Compression.rle, Compression.raw):
        try:
            psd = nested_layers.nested_layers_to_psd(
                psd_layers,
                color_mode=ColorMode.rgb,
                size=(max_h, max_w),
                compression=comp,
            )
            buf = io.BytesIO()
            psd.write(buf)
            return buf.getvalue()
        except Exception:
            if comp == Compression.raw:
                raise
    raise RuntimeError("PSD export failed")


def save_pdf_bytes(rgba: np.ndarray, dpi: int = 300, title: str = "OnlyMage Print Export") -> bytes:
    """Export print-accurate PDF sized directly from pixel dimensions & DPI."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas as pdf_canvas

    h, w = rgba.shape[:2]
    pt_w = (w / max(dpi, 72)) * 72.0
    pt_h = (h / max(dpi, 72)) * 72.0

    png_bytes = save_png_bytes(rgba, dpi=dpi)
    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=(pt_w, pt_h))
    c.setTitle(title)
    c.drawImage(ImageReader(io.BytesIO(png_bytes)), 0, 0, width=pt_w, height=pt_h, mask="auto")
    c.showPage()
    c.save()
    return buf.getvalue()


def save_dxf_bytes(rgba: np.ndarray) -> bytes:
    """Export outer contour vector paths as DXF for laser cutting / CNC / plotters."""
    import cv2
    import ezdxf

    h, w = rgba.shape[:2]
    alpha = (rgba[:, :, 3] > 80).astype(np.uint8) * 255
    contours, _ = cv2.findContours(alpha, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_TC89_KCOS)

    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    for cnt in contours:
        if cv2.contourArea(cnt) < 30:
            continue
        eps = 0.002 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, eps, True).reshape(-1, 2)
        if len(approx) < 3:
            continue
        pts = [(float(x), float(h - y)) for x, y in approx]
        msp.add_lwpolyline(pts, close=True)

    sbuf = io.StringIO()
    doc.write(sbuf)
    return sbuf.getvalue().encode("utf-8")


def save_palette_json_bytes(rgba: np.ndarray, n_colors: int = 6) -> bytes:
    pal = extract_palette(rgba, n_colors=n_colors)
    return json.dumps({"brand_palette": pal}, indent=2).encode("utf-8")


def save_palette_card_png(rgba: np.ndarray, n_colors: int = 6) -> bytes:
    pal = extract_palette(rgba, n_colors=n_colors)
    sw = 180
    sh = 220
    w = max(sw * len(pal), 360)
    card = Image.new("RGBA", (w, sh), (255, 255, 255, 255))
    d = ImageDraw.Draw(card)
    for i, item in enumerate(pal):
        r, g, b = item["rgb"]
        x0 = i * sw
        d.rectangle((x0 + 12, 16, x0 + sw - 12, 145), fill=(r, g, b, 255), outline=(220, 224, 230, 255))
        d.text((x0 + 16, 158), item["hex"], fill=(15, 23, 42, 255))
        c, m, y, k = item["cmyk"]
        d.text((x0 + 16, 178), f"CMYK {c},{m},{y},{k}", fill=(100, 116, 139, 255))
    buf = io.BytesIO()
    card.save(buf, format="PNG")
    return buf.getvalue()


def save_before_after_gif(orig_rgba: np.ndarray, out_rgba: np.ndarray) -> bytes:
    """Tiny animated Before/After comparison GIF for GitHub/portfolio showcase."""
    size = 480
    f1 = Image.new("RGB", (size, size), (245, 247, 250))
    im1 = Image.fromarray(orig_rgba, "RGBA").convert("RGB")
    im1.thumbnail((size - 24, size - 24))
    f1.paste(im1, ((size - im1.width) // 2, (size - im1.height) // 2))

    # Draw subtle checkerboard behind cutout.
    f2 = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    d = ImageDraw.Draw(f2)
    step = 20
    for y in range(0, size, step):
        for x in range(0, size, step):
            if (x // step + y // step) % 2 == 1:
                d.rectangle((x, y, x + step, y + step), fill=(228, 232, 238, 255))
    im2 = Image.fromarray(out_rgba, "RGBA")
    im2.thumbnail((size - 24, size - 24))
    f2.alpha_composite(im2, ((size - im2.width) // 2, (size - im2.height) // 2))

    buf = io.BytesIO()
    f1.save(
        buf,
        format="GIF",
        save_all=True,
        append_images=[f2.convert("RGB")],
        duration=1100,
        loop=0,
    )
    return buf.getvalue()


def create_zip_from_files(file_paths: list[tuple[str, Path]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arc_name, path in file_paths:
            if path.exists():
                zf.write(path, arcname=arc_name)
    return buf.getvalue()
