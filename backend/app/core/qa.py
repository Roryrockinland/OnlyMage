from __future__ import annotations

from typing import Any

import cv2
import numpy as np


def evaluate_qa(
    original_rgba: np.ndarray,
    result_rgba: np.ndarray,
    svg_info: dict[str, Any] | None = None,
    dpi: int = 300,
) -> tuple[dict[str, Any], np.ndarray]:
    """
    Compute Auto-QA score (0-100), actionable warnings, and a visual Artifact Heatmap RGBA image.
    """
    h, w = result_rgba.shape[:2]
    alpha = result_rgba[:, :, 3]
    rgb = result_rgba[:, :, :3].astype(np.float32)

    score = 98
    warnings: list[str] = []
    heatmap = np.zeros((h, w, 4), dtype=np.uint8)

    # Check semi-transparent halo fringe near border.
    semi = (alpha > 15) & (alpha < 210)
    semi_ratio = float(np.mean(semi))
    if semi_ratio > 0.14:
        score -= 10
        warnings.append("Terdapat cukup banyak pixel semi-transparan di tepi; aktifkan Defringe jika terlihat halo.")
        heatmap[semi] = [255, 165, 0, 120]

    # Check tiny stray dust specks floating outside subject (vectorized LUT — instant even with 50k specks).
    fg = (alpha > 20).astype(np.uint8)
    nl, cl, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    dust = 0
    if nl > 1:
        dust_lut = stats[:, cv2.CC_STAT_AREA] <= 12
        dust_lut[0] = False
        dust = int(np.sum(dust_lut))
        if dust > 0:
            heatmap[dust_lut[cl]] = [255, 40, 80, 180]
    if dust > 15:
        score -= 8
        warnings.append(f"Terdeteksi {dust} bintik kecil sisa latar.")

    # Check print resolution warning for 300 DPI.
    if dpi >= 300 and max(w, h) < 1200:
        score -= 12
        warnings.append(f"Resolusi ({w}×{h}px) agak rendah untuk cetak 300 DPI; disarankan aktifkan Make HD.")

    # Check vector path complexity & backdrop cleanliness if SVG generated.
    svg_metrics: dict[str, Any] = {}
    if svg_info:
        pc = int(svg_info.get("path_count", 0))
        nc = int(svg_info.get("node_count", 0))
        svg_metrics["svg_path_count"] = pc
        svg_metrics["svg_node_count"] = nc
        svg_metrics["svg_size_bytes"] = int(svg_info.get("size_bytes", 0))
        if pc > 1200:
            score -= 8
            warnings.append(f"Jumlah path SVG cukup padat ({pc} path); gunakan preset Logo/Flat agar ringan di CorelDRAW/plotter.")
        elif pc == 0:
            score -= 15
            warnings.append("SVG tidak menghasilkan path; coba turunkan threshold atau cek transparansi.")
        if nc > 12000:
            score -= 6
            warnings.append(f"Jumlah node kurva SVG tinggi ({nc} node); naikkan Despeckle atau pakai preset Logo/Flat.")
        if svg_info.get("backdrop_detected") and not svg_info.get("backdrop_stripped"):
            score -= 5
            warnings.append("Terdeteksi path latar putih besar di dalam SVG; aktifkan Remove Background untuk SVG transparan penuh.")

    # Check accidental total erase.
    fg_ratio = float(np.mean(alpha > 20))
    if fg_ratio < 0.005:
        score = min(score, 25)
        warnings.append("Hampir seluruh gambar menjadi transparan! Turunkan toleransi atau gunakan Brush Restore.")
    elif fg_ratio > 0.99 and np.mean(original_rgba[:, :, 3] < 20) < 0.01:
        score -= 6
        warnings.append("Background belum terdeteksi terhapus; coba pilih model AI atau aktifkan Anti-Checkerboard.")

    # Subtle neutral-gray / white halo edge check on transparent boundary.
    white_edge_ratio = 0.0
    edge = cv2.dilate((alpha < 30).astype(np.uint8), np.ones((7, 7), np.uint8), iterations=1) == 1
    edge_fg = edge & (alpha > 140)
    if np.any(edge_fg):
        pix = rgb[edge_fg]
        lum = pix.mean(axis=1)
        sat = np.max(pix, axis=1) - np.min(pix, axis=1)
        white_edge_ratio = float(np.mean((sat <= 34.0) & (lum >= 210.0)))
        if white_edge_ratio > 0.28:
            score -= 8
            warnings.append(f"Terdeteksi sisa tepi/halo putih ({round(white_edge_ratio * 100)}%); gunakan Hapus Putih atau Bersihkan Halo.")
            ys, xs = np.where(edge_fg)
            heatmap[ys, xs] = [176, 38, 255, 110]

    score = max(0, min(100, int(score)))
    return (
        {
            "score": score,
            "grade": "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 55 else "D",
            "warnings": warnings,
            "metrics": {
                "foreground_ratio": round(fg_ratio, 4),
                "semi_transparent_ratio": round(semi_ratio, 4),
                "white_edge_ratio": round(white_edge_ratio, 4),
                "dust_specks": dust,
                **svg_metrics,
            },
        },
        heatmap,
    )
