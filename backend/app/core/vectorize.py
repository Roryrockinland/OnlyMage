from __future__ import annotations

import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core.hardware import _find_binary, get_safe_max_side
from app.core.svg_geometry import (
    apply_seam_seal,
    crop_svg_tight_viewbox,
    extract_svg_palette,
    refine_svg_geometry,
)

_SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", _SVG_NS)


def _quantize_lab(rgba: np.ndarray, n_colors: int = 8, chunk_size: int = 65536, edge_snap: bool = True) -> np.ndarray:
    """Reduce flat logo noise in Lab color space using chunked assignment to prevent RAM spikes."""
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    opaque = alpha > 64
    n_opaque = int(np.sum(opaque))
    if n_opaque < 32:
        return rgba

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    pix = lab[opaque]
    if n_opaque > 12000:
        idx = np.linspace(0, n_opaque - 1, 12000, dtype=int)
        sample = pix[idx]
    else:
        sample = pix

    k = max(2, min(n_colors, len(np.unique(sample.astype(np.uint8), axis=0))))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, _, centers = cv2.kmeans(sample, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)

    # Chunked nearest-center assignment keeps peak RAM tiny even on high-res images.
    nearest = np.empty(n_opaque, dtype=np.int32)
    c_sq = np.sum(centers * centers, axis=1)  # (k,)
    for start in range(0, n_opaque, chunk_size):
        end = min(n_opaque, start + chunk_size)
        chunk = pix[start:end]  # (m, 3)
        # ||x - c||^2 = ||x||^2 + ||c||^2 - 2 x.c (avoids (m, k, 3) 3D broadcast!)
        dists = c_sq[None, :] - 2.0 * (chunk @ centers.T)
        nearest[start:end] = np.argmin(dists, axis=1)

    # Optional fast exact mode/majority filter on cluster labels: snaps fuzzy anti-aliased JPEG edges
    # cleanly onto the dominant neighboring flat color so VTracer produces razor-sharp Vectorizer.ai-like edges.
    if edge_snap and k <= 24:
        h, w = rgba.shape[:2]
        lbl_map = np.full((h, w), -1, dtype=np.int16)
        lbl_map[opaque] = nearest.astype(np.int16)
        best_count = np.zeros((h, w), dtype=np.float32)
        best_lbl = lbl_map.copy()
        ksize = (3, 3)
        for ci in range(k):
            mask_c = (lbl_map == ci).astype(np.float32)
            cnt = cv2.boxFilter(mask_c, cv2.CV_32F, ksize, normalize=False)
            better = opaque & (cnt > best_count)
            best_count[better] = cnt[better]
            best_lbl[better] = ci
        snapped = best_lbl[opaque]
        valid = snapped >= 0
        nearest = np.where(valid, snapped, nearest)

    quant_lab = lab.copy()
    quant_lab[opaque] = centers[nearest]
    quant_rgb = cv2.cvtColor(np.clip(quant_lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)

    out = rgba.copy()
    out[:, :, :3] = quant_rgb
    return out


def _supersample_palette_locked(
    rgba: np.ndarray,
    max_side_cap: int,
    n_colors: int = 8,
    chunk_size: int = 65536,
) -> tuple[np.ndarray, bool]:
    """
    2x Palette-Locked Supersampling:
    1. Upscale already-quantized image 2x with INTER_CUBIC for smooth sub-pixel diagonal/curve geometry.
    2. Immediately re-snap every opaque pixel back to the exact original LAB palette colors (chunked).
    Produces 2x sharper, smoother curves with ZERO anti-aliasing halo and strict RAM cap.
    """
    h, w = rgba.shape[:2]
    if max(h, w) * 2 > max_side_cap or max(h, w) < 24:
        return rgba, False

    alpha0 = rgba[:, :, 3]
    opaque0 = alpha0 > 64
    if int(np.sum(opaque0)) < 32:
        return rgba, False

    # Extract exact palette colors from the quantized 1x image in LAB space
    rgb0 = rgba[:, :, :3]
    lab0 = cv2.cvtColor(rgb0, cv2.COLOR_RGB2LAB).astype(np.float32)
    sample_u8 = lab0[opaque0].astype(np.uint8)
    uniq = np.unique(sample_u8, axis=0)
    if len(uniq) < 2 or len(uniq) > max(32, n_colors + 4):
        # Fallback: compute compact k-means palette centers
        pix0 = lab0[opaque0]
        if len(pix0) > 8000:
            pix0 = pix0[np.linspace(0, len(pix0) - 1, 8000, dtype=int)]
        k = max(2, min(n_colors, len(uniq) if len(uniq) >= 2 else 2))
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 1.0)
        _, _, centers = cv2.kmeans(pix0, k, None, criteria, 2, cv2.KMEANS_PP_CENTERS)
    else:
        centers = uniq.astype(np.float32)

    # 2x cubic upscale for smooth sub-pixel boundary interpolation
    up_w, up_h = w * 2, h * 2
    up_rgb = cv2.resize(rgb0, (up_w, up_h), interpolation=cv2.INTER_CUBIC)
    up_a = cv2.resize(alpha0, (up_w, up_h), interpolation=cv2.INTER_CUBIC)
    # Crisp alpha edge after 2x cubic interpolation
    up_a = np.where(up_a >= 128, 255, 0).astype(np.uint8)
    opaque_up = up_a > 64
    n_up = int(np.sum(opaque_up))
    if n_up < 32:
        return rgba, False

    up_lab = cv2.cvtColor(up_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    pix_up = up_lab[opaque_up]
    nearest = np.empty(n_up, dtype=np.int32)
    c_sq = np.sum(centers * centers, axis=1)
    for start in range(0, n_up, chunk_size):
        end = min(n_up, start + chunk_size)
        chunk = pix_up[start:end]
        dists = c_sq[None, :] - 2.0 * (chunk @ centers.T)
        nearest[start:end] = np.argmin(dists, axis=1)

    up_lab[opaque_up] = centers[nearest]
    snapped_rgb = cv2.cvtColor(np.clip(up_lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    out = np.empty((up_h, up_w, 4), dtype=np.uint8)
    out[:, :, :3] = snapped_rgb
    out[:, :, 3] = up_a
    return out, True


def _pre_clean_raster(rgba: np.ndarray, despeckle_px: int = 8, sharp_typography: bool = True) -> np.ndarray:
    """Light edge-preserving smoothing and isolated alpha dust removal before tracing."""
    out = rgba.copy()
    alpha = out[:, :, 3]

    # Remove tiny isolated transparent dust specks so VTracer doesn't create noisy micro-paths.
    min_speck = max(2, min(24, int(despeckle_px)))
    fg = (alpha > 20).astype(np.uint8)
    n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    if n_lbl > 1:
        dust_lut = stats[:, cv2.CC_STAT_AREA] <= min_speck
        dust_lut[0] = False
        if np.any(dust_lut):
            alpha[dust_lut[labels]] = 0
            out[:, :, 3] = alpha

    if sharp_typography:
        # YCrCb chroma-only 3x3 median wipes out WhatsApp/JPEG 4:2:0 color bleed around text
        # while keeping luminance (Y) edges razor-sharp (~5ms CPU, near-zero RAM).
        ycrcb = cv2.cvtColor(out[:, :, :3], cv2.COLOR_RGB2YCrCb)
        ycrcb[:, :, 1] = cv2.medianBlur(ycrcb[:, :, 1], 3)
        ycrcb[:, :, 2] = cv2.medianBlur(ycrcb[:, :, 2], 3)
        out[:, :, :3] = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2RGB)
        out[:, :, :3] = cv2.bilateralFilter(out[:, :, :3], 5, 22, 22)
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


def _count_svg_nodes(svg_text: str) -> int:
    """Estimate total path command/anchor nodes across all <path d='...'> elements."""
    total = 0
    for m in re.finditer(r'\bd="([^"]+)"', svg_text):
        total += len(re.findall(r"[MmLlHhVvCcSsQqTtAa]", m.group(1)))
    return total


def _is_near_white_fill(fill_val: str) -> bool:
    s = (fill_val or "").strip().lower()
    if s in ("white", "#fff", "#ffffff", "#fefefe", "#fdfdfd", "#fcfcfc", "#fbfbfb", "#fafafa"):
        return True
    if s.startswith("#") and len(s) == 7:
        try:
            r, g, b = int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16)
            return r >= 248 and g >= 248 and b >= 248
        except ValueError:
            return False
    m = re.match(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", s)
    if m:
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return r >= 248 and g >= 248 and b >= 248
    return False


def _estimate_path_bbox(d_attr: str, transform: str = "") -> tuple[float, float, float, float] | None:
    """Estimate (min_x, min_y, max_x, max_y) of an SVG path using absolute/relative token scan."""
    if not d_attr:
        return None
    tx, ty = 0.0, 0.0
    if transform:
        tm = re.search(r"translate\(\s*([+-]?[\d.]+)(?:[\s,]+([+-]?[\d.]+))?\s*\)", transform)
        if tm:
            tx = float(tm.group(1))
            ty = float(tm.group(2) or 0.0)

    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", d_attr)
    if not tokens:
        return None

    xs: list[float] = []
    ys: list[float] = []
    cx, cy = 0.0, 0.0
    cmd = ""
    i = 0
    n = len(tokens)

    def _next_f() -> float | None:
        nonlocal i
        if i < n and not tokens[i].isalpha():
            val = float(tokens[i])
            i += 1
            return val
        return None

    while i < n:
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                continue
        if not cmd:
            i += 1
            continue

        if cmd in ("M", "L", "T"):
            x, y = _next_f(), _next_f()
            if x is None or y is None:
                break
            cx, cy = x, y
            xs.append(cx + tx)
            ys.append(cy + ty)
            if cmd == "M":
                cmd = "L"
        elif cmd in ("m", "l", "t"):
            dx, dy = _next_f(), _next_f()
            if dx is None or dy is None:
                break
            cx += dx
            cy += dy
            xs.append(cx + tx)
            ys.append(cy + ty)
            if cmd == "m":
                cmd = "l"
        elif cmd == "H":
            x = _next_f()
            if x is None:
                break
            cx = x
            xs.append(cx + tx)
            ys.append(cy + ty)
        elif cmd == "h":
            dx = _next_f()
            if dx is None:
                break
            cx += dx
            xs.append(cx + tx)
            ys.append(cy + ty)
        elif cmd == "V":
            y = _next_f()
            if y is None:
                break
            cy = y
            xs.append(cx + tx)
            ys.append(cy + ty)
        elif cmd == "v":
            dy = _next_f()
            if dy is None:
                break
            cy += dy
            xs.append(cx + tx)
            ys.append(cy + ty)
        elif cmd == "C":
            vals = [_next_f() for _ in range(6)]
            if any(v is None for v in vals):
                break
            for k in (0, 2, 4):
                xs.append(vals[k] + tx)  # type: ignore[operator]
                ys.append(vals[k + 1] + ty)  # type: ignore[operator]
            cx, cy = vals[4], vals[5]  # type: ignore[assignment]
        elif cmd == "c":
            vals = [_next_f() for _ in range(6)]
            if any(v is None for v in vals):
                break
            for k in (0, 2, 4):
                xs.append(cx + vals[k] + tx)  # type: ignore[operator]
                ys.append(cy + vals[k + 1] + ty)  # type: ignore[operator]
            cx += vals[4]  # type: ignore[operator]
            cy += vals[5]  # type: ignore[operator]
        elif cmd in ("S", "Q"):
            vals = [_next_f() for _ in range(4)]
            if any(v is None for v in vals):
                break
            for k in (0, 2):
                xs.append(vals[k] + tx)  # type: ignore[operator]
                ys.append(vals[k + 1] + ty)  # type: ignore[operator]
            cx, cy = vals[2], vals[3]  # type: ignore[assignment]
        elif cmd in ("s", "q"):
            vals = [_next_f() for _ in range(4)]
            if any(v is None for v in vals):
                break
            for k in (0, 2):
                xs.append(cx + vals[k] + tx)  # type: ignore[operator]
                ys.append(cy + vals[k + 1] + ty)  # type: ignore[operator]
            cx += vals[2]  # type: ignore[operator]
            cy += vals[3]  # type: ignore[operator]
        elif cmd in ("A", "a"):
            vals = [_next_f() for _ in range(7)]
            if any(v is None for v in vals):
                break
            if cmd == "A":
                cx, cy = vals[5], vals[6]  # type: ignore[assignment]
            else:
                cx += vals[5]  # type: ignore[operator]
                cy += vals[6]  # type: ignore[operator]
            xs.append(cx + tx)
            ys.append(cy + ty)
        else:
            i += 1

    if not xs or not ys:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _postprocess_svg(
    svg_text: str,
    canvas_w: int,
    canvas_h: int,
    orig_w: int,
    orig_h: int,
    strip_white_backdrop: bool = False,
    min_dim_px: float = 0.75,
) -> tuple[str, dict[str, Any]]:
    """
    Clean and normalize SVG for production (CorelDRAW / Illustrator / plotters):
    - Strips huge opaque white backdrop paths when input had transparency.
    - Prunes empty or microscopic degenerate paths.
    - Guarantees clean viewBox, width, and height attributes.
    """
    backdrop_detected = False
    backdrop_stripped = False
    pruned_tiny = 0

    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text, {
            "backdrop_detected": False,
            "backdrop_stripped": False,
            "pruned_tiny_paths": 0,
        }

    # Ensure clean viewBox matching traced coordinates and width/height matching original dimensions.
    if not root.get("viewBox"):
        root.set("viewBox", f"0 0 {canvas_w} {canvas_h}")
    root.set("width", str(orig_w))
    root.set("height", str(orig_h))

    parent_map = {child: parent for parent in root.iter() for child in parent}
    to_remove: list[ET.Element] = []

    for elem in list(root.iter()):
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag != "path":
            continue
        d_attr = (elem.get("d") or "").strip()
        if not d_attr:
            to_remove.append(elem)
            pruned_tiny += 1
            continue

        fill = elem.get("fill") or ""
        if not fill and elem.get("style"):
            m_fill = re.search(r"fill\s*:\s*([^;]+)", elem.get("style") or "")
            if m_fill:
                fill = m_fill.group(1)

        bbox = _estimate_path_bbox(d_attr, elem.get("transform") or "")
        if bbox is not None:
            min_x, min_y, max_x, max_y = bbox
            bw = max_x - min_x
            bh = max_y - min_y

            # Prune microscopic degenerate dots/zero-area paths.
            if bw < min_dim_px and bh < min_dim_px:
                to_remove.append(elem)
                pruned_tiny += 1
                continue

            # Detect huge canvas backdrop path: near-white (>= 85%) OR any solid color wrapper (>= 94% full canvas).
            is_full_wrapper = bw >= canvas_w * 0.94 and bh >= canvas_h * 0.94
            if (_is_near_white_fill(fill) and bw >= canvas_w * 0.85 and bh >= canvas_h * 0.85) or (strip_white_backdrop and is_full_wrapper):
                backdrop_detected = True
                if strip_white_backdrop:
                    to_remove.append(elem)
                    backdrop_stripped = True
                    continue

    for elem in to_remove:
        parent = parent_map.get(elem)
        if parent is not None:
            parent.remove(elem)

    cleaned_svg = ET.tostring(root, encoding="unicode")
    return cleaned_svg, {
        "backdrop_detected": backdrop_detected,
        "backdrop_stripped": backdrop_stripped,
        "pruned_tiny_paths": pruned_tiny,
    }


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
    fg = 255 - bw
    contours, hierarchy = cv2.findContours(fg, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_TC89_KCOS)
    d_parts: list[str] = []
    if hierarchy is not None:
        for cnt in contours:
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
    hierarchical: str = "stacked",
    pre_clean: bool = True,
    upscale_small: bool = True,
    edge_snap: bool = True,
    n_colors: int | None = None,
    color_precision: int | None = None,
    layer_difference: int | None = None,
    corner_threshold: int | None = None,
    length_threshold: float | None = None,
    splice_threshold: int | None = None,
    curve_mode: str | None = None,
    max_work_side: int | None = None,
    geometric_snap: bool = True,
    supersample_2x: bool = True,
    group_by_color: bool = True,
    seam_seal: bool = False,
    tight_crop: bool = False,
) -> tuple[str, dict[str, Any]]:
    """
    Convert raster RGBA to crisp production-grade SVG vector curves.
    Engines: vtracer (color Bézier spline), potrace (mono ultra-sharp), line_art (vinyl/laser outline).
    """
    orig_h, orig_w = rgba.shape[:2]
    had_transparency = bool(np.mean(rgba[:, :, 3] < 20) > 0.01)

    work = rgba.copy()

    # Adaptive working resolution for potato PCs (prevent RAM spikes) + smooth 2x upscale for tiny logos.
    safe_cap = min(int(max_work_side or 2048), 2048, get_safe_max_side(for_upscale=False))
    h, w = work.shape[:2]
    if max(h, w) > safe_cap:
        sc = safe_cap / float(max(h, w))
        nw, nh = max(32, int(round(w * sc))), max(32, int(round(h * sc)))
        work = cv2.resize(work, (nw, nh), interpolation=cv2.INTER_AREA)
    elif upscale_small and not line_art_mode and max(h, w) < 560:
        nw, nh = min(safe_cap, w * 2), min(safe_cap, h * 2)
        work = cv2.resize(work, (nw, nh), interpolation=cv2.INTER_CUBIC)

    h, w = work.shape[:2]

    # Pre-trace raster cleanup (despeckle + edge-preserving smooth).
    if pre_clean:
        work = _pre_clean_raster(work, despeckle_px=despeckle_px, sharp_typography=sharp_typography)
    elif sharp_typography:
        work[:, :, :3] = cv2.bilateralFilter(work[:, :, :3], 5, 22, 22)

    if line_art_mode:
        alpha = work[:, :, 3:4].astype(np.float32) / 255.0
        comp = (work[:, :, :3].astype(np.float32) * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
        gray = cv2.GaussianBlur(cv2.cvtColor(comp, cv2.COLOR_RGB2GRAY), (3, 3), 0)
        edges = cv2.Canny(gray, 65, 165)
        svg, eng = _vectorize_potrace_or_contour(
            np.dstack([255 - edges, 255 - edges, 255 - edges, np.full((h, w), 255, np.uint8)]),
            threshold=200,
        )
        svg, post_info = _postprocess_svg(svg, w, h, orig_w, orig_h, strip_white_backdrop=False)
        if optimize:
            svg = _optimize_svg(svg)
        return svg, {
            "engine_used": f"line_art_{eng}",
            "path_count": _count_svg_paths(svg),
            "node_count": _count_svg_nodes(svg),
            "size_bytes": len(svg.encode("utf-8")),
            "preset": "line_art",
            "hierarchical": "cutout",
            **post_info,
        }

    if engine == "potrace" or preset == "bw_sketch":
        svg, eng = _vectorize_potrace_or_contour(work)
        svg, post_info = _postprocess_svg(svg, w, h, orig_w, orig_h, strip_white_backdrop=False)
        geo_stats: dict[str, Any] = {}
        if geometric_snap:
            svg, geo_stats = refine_svg_geometry(
                svg,
                flatten_lines=True,
                unbevel_corners=True,
                snap_axes=True,
                fit_circles=True,
                group_by_color=group_by_color,
            )
        cropped_tight = False
        if tight_crop:
            svg, cropped_tight = crop_svg_tight_viewbox(svg, pad_px=2.0)
        if seam_seal:
            svg = apply_seam_seal(svg, stroke_width=0.25)
        if optimize:
            svg = _optimize_svg(svg)
        return svg, {
            "engine_used": eng,
            "path_count": _count_svg_paths(svg),
            "node_count": _count_svg_nodes(svg),
            "size_bytes": len(svg.encode("utf-8")),
            "preset": preset,
            "hierarchical": "cutout",
            "supersampled_2x": False,
            "cropped_tight": cropped_tight,
            "palette": extract_svg_palette(svg),
            **post_info,
            **geo_stats,
        }

    hier_mode = "cutout" if str(hierarchical or "stacked").strip().lower() == "cutout" else "stacked"

    # Color preset tuning for VTracer (with optional Vector Playground slider overrides).
    q_used = 8
    if preset == "geometric_logo":
        q_colors = int(n_colors) if n_colors is not None else 6
        q_used = max(2, min(32, q_colors)) if q_colors > 0 else 8
        if q_colors > 0:
            work = _quantize_lab(work, n_colors=q_used, edge_snap=edge_snap)
        cp = 6
        ld = 28
        ct = 45
        lt = 4.0
        st = 45
        mode = "spline"
    elif preset == "logo_flat":
        q_colors = int(n_colors) if n_colors is not None else 8
        q_used = max(2, min(32, q_colors)) if q_colors > 0 else 8
        if q_colors > 0:
            work = _quantize_lab(work, n_colors=q_used, edge_snap=edge_snap)
        cp = 6
        ld = 24
        ct = 55 if sharp_typography else 65
        lt = 4.0
        st = 45
        mode = "spline"
    elif preset == "illustration":
        q_colors = int(n_colors) if n_colors is not None else 16
        if q_colors > 0:
            work = _quantize_lab(work, n_colors=max(2, min(32, q_colors)), edge_snap=edge_snap)
        cp = 7
        ld = 16
        ct = 60
        lt = 4.0
        st = 45
        mode = "spline"
    else:  # high_detail / poster
        if n_colors is not None and int(n_colors) > 0:
            work = _quantize_lab(work, n_colors=max(2, min(32, int(n_colors))), edge_snap=edge_snap)
        cp = 8
        ld = 10
        ct = 60
        lt = 3.5
        st = 40
        mode = "spline"

    color_precision = max(1, min(8, int(color_precision))) if color_precision is not None else cp
    layer_difference = max(1, min(128, int(layer_difference))) if layer_difference is not None else ld
    corner_threshold = max(10, min(120, int(corner_threshold))) if corner_threshold is not None else ct
    length_threshold = max(3.5, min(10.0, float(length_threshold))) if length_threshold is not None else lt
    splice_threshold = max(10, min(120, int(splice_threshold))) if splice_threshold is not None else st
    if curve_mode in ("spline", "polygon", "none"):
        mode = curve_mode

    # Optional 2x Palette-Locked Supersampling for sub-pixel sharp curves without color halo
    supersampled_2x = False
    if supersample_2x and preset in ("geometric_logo", "logo_flat", "illustration"):
        work, supersampled_2x = _supersample_palette_locked(work, max_side_cap=safe_cap, n_colors=q_used)
        h, w = work.shape[:2]

    # Zero-Residue Alpha Sanitization: strip faint semi-transparent background fog & 1px spurs before VTracer
    if had_transparency:
        a_v = work[:, :, 3]
        a_v = np.where(a_v < 96, 0, 255).astype(np.uint8)
        # Light morphological open removes isolated 1px jagged alpha dust while preserving crisp strokes
        k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        fg_clean = cv2.morphologyEx(a_v, cv2.MORPH_OPEN, k3)
        # Only adopt opened mask if it doesn't erase thin line-art (>70% foreground preserved)
        if int(np.sum(fg_clean > 0)) >= int(np.sum(a_v > 0) * 0.70):
            a_v = fg_clean
        work[:, :, 3] = a_v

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
                hierarchical=hier_mode,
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
                hierarchical=hier_mode,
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

    # Strip huge opaque white canvas backdrop path if input originally had transparency,
    # prune degenerate tiny paths, and normalize viewBox/dimensions.
    svg, post_info = _postprocess_svg(
        svg,
        canvas_w=w,
        canvas_h=h,
        orig_w=orig_w,
        orig_h=orig_h,
        strip_white_backdrop=had_transparency,
    )
    geo_stats: dict[str, Any] = {}
    if geometric_snap:
        svg, geo_stats = refine_svg_geometry(
            svg,
            flatten_lines=True,
            unbevel_corners=True,
            snap_axes=True,
            fit_circles=True,
            group_by_color=group_by_color,
            bevel_max_px=3.2 if supersampled_2x else 2.4,
            flatten_tol=0.6 if supersampled_2x else 0.42,
        )
    cropped_tight = False
    if tight_crop:
        svg, cropped_tight = crop_svg_tight_viewbox(svg, pad_px=2.0)
    if seam_seal:
        svg = apply_seam_seal(svg, stroke_width=0.25)
    if optimize:
        svg = _optimize_svg(svg)

    return svg, {
        "engine_used": "vtracer",
        "preset": preset,
        "hierarchical": hier_mode,
        "path_count": _count_svg_paths(svg),
        "node_count": _count_svg_nodes(svg),
        "size_bytes": len(svg.encode("utf-8")),
        "supersampled_2x": supersampled_2x,
        "cropped_tight": cropped_tight,
        "palette": extract_svg_palette(svg),
        **post_info,
        **geo_stats,
    }
