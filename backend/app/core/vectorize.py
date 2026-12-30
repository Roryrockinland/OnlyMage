from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core.hardware import _find_binary


def _quantize_lab(rgba: np.ndarray, n_colors: int = 8) -> np.ndarray:
    """Reduce flat logo noise in Lab color space while keeping alpha intact."""
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    opaque = alpha > 64
    if np.sum(opaque) < 32:
        return rgba

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    pix = lab[opaque]
    if len(pix) > 12000:
        idx = np.linspace(0, len(pix) - 1, 12000, dtype=int)
        sample = pix[idx]
    else:
        sample = pix

    k = max(2, min(n_colors, len(np.unique(sample.astype(np.uint8), axis=0))))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, _, centers = cv2.kmeans(sample, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)

    # Map every opaque pixel to its closest cluster center.
    diff = pix[:, None, :] - centers[None, :, :]
    nearest = np.argmin(np.sum(diff * diff, axis=2), axis=1)
    quant_lab = lab.copy()
    quant_lab[opaque] = centers[nearest]
    quant_rgb = cv2.cvtColor(np.clip(quant_lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)

    out = rgba.copy()
    out[:, :, :3] = quant_rgb
    return out


def _optimize_svg(svg_text: str) -> str:
    try:
        from scour import scour

        opts = scour.parse_args(
            [
                "--enable-viewboxing",
                "--enable-id-stripping",
                "--enable-comment-stripping",
                "--shorten-ids",
                "--indent=none",
            ]
        )
        return scour.scourString(svg_text, options=opts)
    except Exception:
        return svg_text


def _count_svg_paths(svg_text: str) -> int:
    return len(re.findall(r"<path\b", svg_text))


def _vectorize_potrace_or_contour(rgba: np.ndarray, threshold: int = 160) -> tuple[str, str]:
    """Use portable potrace binary for monochrome ultra-sharp tracing, or clean OpenCV SVG contour fallback."""
    h, w = rgba.shape[:2]
    # Composite onto white for clean luminance extraction.
    alpha = rgba[:, :, 3:4].astype(np.float32) / 255.0
    comp = (rgba[:, :, :3].astype(np.float32) * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
    gray = cv2.cvtColor(comp, cv2.COLOR_RGB2GRAY)
    _, bw = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)

    potrace_bin = _find_binary("potrace")
    if potrace_bin:
        try:
            with tempfile.TemporaryDirectory(prefix="onlymage_ptr_") as tmp:
                bmp = Path(tmp) / "in.bmp"
                svg_p = Path(tmp) / "out.svg"
                Image.fromarray(bw, mode="L").save(bmp)
                subprocess.run([potrace_bin, str(bmp), "-s", "-o", str(svg_p)], check=True, timeout=60)
                return svg_p.read_text(encoding="utf-8"), "potrace"
        except Exception:
            pass

    # Fallback: clean OpenCV hierarchical contours → valid SVG paths with holes!
    fg = (255 - bw)
    contours, hierarchy = cv2.findContours(fg, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_TC89_KCOS)
    d_parts: list[str] = []
    if hierarchy is not None:
        for i, cnt in enumerate(contours):
            if cv2.contourArea(cnt) < 8:
                continue
            eps = 0.002 * cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, eps, True)
            if len(approx) < 3:
                continue
            pts = approx.reshape(-1, 2)
            seg = f"M {pts[0][0]} {pts[0][1]} " + " ".join(f"L {x} {y}" for x, y in pts[1:]) + " Z"
            d_parts.append(seg)
    d_attr = " ".join(d_parts)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        f'<path fill="#000000" fill-rule="evenodd" d="{d_attr}"/>'
        f"</svg>"
    )
    return svg, "opencv_mono_vector"


def vectorize_image(
    rgba: np.ndarray,
    engine: str = "vtracer",
    preset: str = "logo_flat",
    sharp_typography: bool = True,
    line_art_mode: bool = False,
    despeckle_px: int = 8,
    optimize: bool = True,
) -> tuple[str, dict[str, Any]]:
    """
    Convert raster RGBA to crisp SVG vector curves.
    Engines: vtracer (color Bézier spline), potrace (mono ultra-sharp), line_art (vinyl/laser outline).
    """
    h, w = rgba.shape[:2]
    work = rgba.copy()

    # Pre-process gently for crisp vector shapes.
    if sharp_typography:
        rgb = cv2.bilateralFilter(work[:, :, :3], 5, 22, 22)
        work[:, :, :3] = rgb

    if line_art_mode:
        alpha = work[:, :, 3:4].astype(np.float32) / 255.0
        comp = (work[:, :, :3].astype(np.float32) * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
        gray = cv2.GaussianBlur(cv2.cvtColor(comp, cv2.COLOR_RGB2GRAY), (3, 3), 0)
        edges = cv2.Canny(gray, 65, 165)
        svg, eng = _vectorize_potrace_or_contour(
            np.dstack([255 - edges, 255 - edges, 255 - edges, np.full((h, w), 255, np.uint8)]),
            threshold=200,
        )
        if optimize:
            svg = _optimize_svg(svg)
        return svg, {
            "engine_used": f"line_art_{eng}",
            "path_count": _count_svg_paths(svg),
            "size_bytes": len(svg.encode("utf-8")),
            "preset": "line_art",
        }

    if engine == "potrace" or preset == "bw_sketch":
        svg, eng = _vectorize_potrace_or_contour(work)
        if optimize:
            svg = _optimize_svg(svg)
        return svg, {
            "engine_used": eng,
            "path_count": _count_svg_paths(svg),
            "size_bytes": len(svg.encode("utf-8")),
            "preset": preset,
        }

    # Color preset tuning for VTracer.
    if preset == "logo_flat":
        work = _quantize_lab(work, n_colors=8)
        color_precision = 6
        layer_difference = 24
        corner_threshold = 55 if sharp_typography else 65
        length_threshold = 4.0
        splice_threshold = 45
        mode = "spline"
    elif preset == "illustration":
        work = _quantize_lab(work, n_colors=16)
        color_precision = 7
        layer_difference = 16
        corner_threshold = 60
        length_threshold = 4.0
        splice_threshold = 45
        mode = "spline"
    else:  # high_detail / poster
        color_precision = 8
        layer_difference = 10
        corner_threshold = 60
        length_threshold = 3.5
        splice_threshold = 40
        mode = "spline"

    # Zero out RGB on completely transparent pixels so vtracer ignores stale halo colors.
    work[work[:, :, 3] <= 8, :3] = 255

    import vtracer

    with tempfile.TemporaryDirectory(prefix="onlymage_vt_") as tmp:
        inp = Path(tmp) / "in.png"
        out_svg = Path(tmp) / "out.svg"
        Image.fromarray(work, mode="RGBA").save(inp)
        if hasattr(vtracer, "convert_file") and hasattr(vtracer, "Config"):
            cfg = vtracer.Config(
                clustering="color-cluster",
                hierarchical="cutout",
                mode=mode,
                filter_speckle=max(0, int(despeckle_px)),
                color_precision=color_precision,
                layer_difference=layer_difference,
                corner_threshold=corner_threshold,
                length_threshold=length_threshold,
                max_iterations=10,
                splice_threshold=splice_threshold,
                path_precision=2,
            )
            vtracer.convert_file(str(inp), str(out_svg), config=cfg)
        else:
            vtracer.convert_image_to_svg_py(
                str(inp),
                str(out_svg),
                colormode="color",
                hierarchical="cutout",
                mode=mode,
                filter_speckle=max(0, int(despeckle_px)),
                color_precision=color_precision,
                layer_difference=layer_difference,
                corner_threshold=corner_threshold,
                length_threshold=length_threshold,
                max_iterations=10,
                splice_threshold=splice_threshold,
                path_precision=2,
            )
        svg = out_svg.read_text(encoding="utf-8")

    # Strip huge opaque white canvas backdrop path if input originally had transparency.
    if optimize:
        svg = _optimize_svg(svg)

    return svg, {
        "engine_used": "vtracer",
        "preset": preset,
        "path_count": _count_svg_paths(svg),
        "size_bytes": len(svg.encode("utf-8")),
    }
