from __future__ import annotations

from typing import Any

import cv2
import numpy as np


def _dominant_pair(pixels: np.ndarray, tolerance: float = 28.0) -> tuple[np.ndarray, np.ndarray, float] | None:
    """Cluster edge pixels into 2 dominant low-saturation colors typical of fake checkerboards."""
    if len(pixels) < 64:
        return None
    sample = pixels.astype(np.float32)
    if len(sample) > 8000:
        idx = np.linspace(0, len(sample) - 1, 8000, dtype=int)
        sample = sample[idx]

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(sample, 2, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    c0, c1 = centers[0], centers[1]
    l0 = float(np.sum(labels == 0)) / len(labels)
    l1 = 1.0 - l0

    # Checkerboards have balanced presence of two distinct neutral tones.
    if min(l0, l1) < 0.22:
        return None

    dist_c0 = np.linalg.norm(sample[labels.ravel() == 0] - c0, axis=1)
    dist_c1 = np.linalg.norm(sample[labels.ravel() == 1] - c1, axis=1)
    fit_ratio = float(
        (np.sum(dist_c0 <= tolerance) + np.sum(dist_c1 <= tolerance)) / max(len(sample), 1)
    )
    pair_dist = float(np.linalg.norm(c0 - c1))
    if pair_dist < 8.0 or pair_dist > 140.0:
        return None

    # Neutrality check: fake checkerboards are usually low-saturation (white/gray/dark-gray).
    sat0 = float(np.max(c0) - np.min(c0))
    sat1 = float(np.max(c1) - np.min(c1))
    if sat0 > 38.0 or sat1 > 38.0:
        return None

    return c0, c1, fit_ratio


def _estimate_grid_period(gray_strip: np.ndarray) -> tuple[int | None, float]:
    """Estimate repeating tile period in pixels via 1D autocorrelation on alternating rows/cols."""
    if gray_strip.shape[0] < 16 or gray_strip.shape[1] < 24:
        return None, 0.0

    # Normalize strip to zero mean so alternating tiles create strong negative/positive correlation.
    row_sigs = gray_strip.astype(np.float32)
    row_sigs = row_sigs - row_sigs.mean(axis=1, keepdims=True)
    stds = row_sigs.std(axis=1)
    valid_rows = row_sigs[stds > 2.5]
    if len(valid_rows) < 2:
        return None, 0.0

    max_lag = min(64, valid_rows.shape[1] // 2)
    best_period = None
    best_score = 0.0

    # Compute average normalized autocorrelation across valid rows.
    ac = np.zeros(max_lag, dtype=np.float32)
    for r in valid_rows[:24]:
        denom = float(np.dot(r, r))
        if denom < 1e-6:
            continue
        corr = np.correlate(r, r, mode="full")[len(r) - 1 : len(r) - 1 + max_lag] / denom
        ac += corr
    ac /= max(min(len(valid_rows), 24), 1)

    for tile in range(4, max_lag // 2 + 1):
        # Checkerboard flips at +tile (negative) and repeats at +2*tile (positive).
        score = float(ac[min(2 * tile, max_lag - 1)] - ac[tile]) / 2.0
        if score > best_score:
            best_score = score
            best_period = tile

    return best_period, best_score


def detect_checkerboard(rgba: np.ndarray) -> dict[str, Any]:
    """Detect whether an image contains a baked-in fake transparent checkerboard grid."""
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    h, w = rgb.shape[:2]

    # Downsample very large images for fast detection while preserving repeating grid structure.
    inv_scale = 1.0
    if max(h, w) > 1280:
        sc = 1280.0 / max(h, w)
        inv_scale = 1.0 / sc
        nw, nh = max(32, int(round(w * sc))), max(32, int(round(h * sc)))
        rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA)
        alpha = cv2.resize(alpha, (nw, nh), interpolation=cv2.INTER_NEAREST)
        h, w = nh, nw

    # If border already has substantial true transparency, skip fake-grid detection.
    band = max(8, min(40, min(h, w) // 8))
    border_mask = np.zeros((h, w), dtype=bool)
    border_mask[:band, :] = True
    border_mask[-band:, :] = True
    border_mask[:, :band] = True
    border_mask[:, -band:] = True

    transparent_border_ratio = float(np.mean(alpha[border_mask] < 20))
    if transparent_border_ratio > 0.35:
        return {
            "detected": False,
            "confidence": 0.0,
            "grid_size_px": None,
            "colors": [],
            "reason": "already_transparent",
        }

    border_pixels = rgb[border_mask]
    pair = _dominant_pair(border_pixels, tolerance=26.0)
    if pair is None:
        return {
            "detected": False,
            "confidence": 0.0,
            "grid_size_px": None,
            "colors": [],
            "reason": "no_dual_neutral_border",
        }

    c0, c1, fit_ratio = pair
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    # Check periodicity along top, bottom, left, right strips.
    top_p, top_s = _estimate_grid_period(gray[:band, :])
    bot_p, bot_s = _estimate_grid_period(gray[-band:, :])
    left_p, left_s = _estimate_grid_period(gray[:, :band].T)
    right_p, right_s = _estimate_grid_period(gray[:, -band:].T)

    scores = [s for s in (top_s, bot_s, left_s, right_s) if s > 0]
    periods = [p for p, s in ((top_p, top_s), (bot_p, bot_s), (left_p, left_s), (right_p, right_s)) if p and s > 0.28]

    avg_score = float(np.mean(scores)) if scores else 0.0
    max_score = float(np.max(scores)) if scores else 0.0
    grid_size = int(round(float(np.median(periods)) * inv_scale)) if periods else None

    # Require both strong dual-tone neutral border AND periodic alternation.
    confidence = round(min(1.0, max(0.0, 0.45 * fit_ratio + 0.55 * max_score)), 3)
    detected = bool(fit_ratio >= 0.72 and max_score >= 0.35 and len(periods) >= 2)

    # Fallback: count checkerboard sign transitions along border edges (handles smaller strips).
    if not detected and fit_ratio >= 0.80 and avg_score >= 0.25:
        detected = True
        confidence = max(confidence, 0.65)

    def to_hex(c: np.ndarray) -> str:
        r, g, b = [int(np.clip(round(x), 0, 255)) for x in c]
        return f"#{r:02X}{g:02X}{b:02X}"

    return {
        "detected": detected,
        "confidence": confidence,
        "grid_size_px": grid_size,
        "colors": [to_hex(c0), to_hex(c1)],
        "fit_ratio": round(fit_ratio, 3),
        "period_score": round(max_score, 3),
    }


def _color_distance_mask(rgb: np.ndarray, c0: np.ndarray, c1: np.ndarray, tolerance: float) -> np.ndarray:
    rf = rgb.astype(np.float32)
    d0 = np.linalg.norm(rf - c0[None, None, :], axis=2)
    d1 = np.linalg.norm(rf - c1[None, None, :], axis=2)
    return (d0 <= tolerance) | (d1 <= tolerance)


def _is_checker_region(rgb_region: np.ndarray, mask_region: np.ndarray, c0: np.ndarray, c1: np.ndarray, tolerance: float) -> bool:
    """Confirm an interior enclosed hole actually alternates between c0 and c1 instead of being solid white shirt/text."""
    ys, xs = np.where(mask_region)
    if len(ys) < 16:
        return False
    pix = rgb_region[ys, xs].astype(np.float32)
    d0 = np.linalg.norm(pix - c0[None, :], axis=1)
    d1 = np.linalg.norm(pix - c1[None, :], axis=1)
    near0 = float(np.mean(d0 <= tolerance))
    near1 = float(np.mean(d1 <= tolerance))
    # True interior checkerboard hole must contain meaningful share of BOTH colors!
    if near0 < 0.16 or near1 < 0.16:
        return False
    # Also check spatial variance / transitions so it's a checkerboard pattern, not a smooth gradient.
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop_d0 = (np.linalg.norm(rgb_region[y0:y1, x0:x1].astype(np.float32) - c0[None, None, :], axis=2) <= tolerance).astype(np.uint8)
    transitions_x = np.sum(crop_d0[:, 1:] != crop_d0[:, :-1])
    transitions_y = np.sum(crop_d0[1:, :] != crop_d0[:-1, :])
    return bool((transitions_x + transitions_y) >= 4)


def remove_checkerboard(
    rgba: np.ndarray,
    tolerance: float = 24.0,
    remove_holes: bool = True,
    defringe: bool = True,
    custom_colors: list[str] | None = None,
    force: bool = False,
    precomputed_info: dict[str, Any] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """
    4-stage surgical fake-checkerboard removal:
    1) Detect tile grid & dual-tone colors automatically (or use custom hex colors).
    2) Border-connected flood fill (protects white/gray inside subject!).
    3) Interior Hole Hunter (cleans O/A/B/handle holes that truly alternate both grid colors).
    4) Border color unmixing / edge defringing so no gray halo remains.
    """
    out = rgba.copy()
    rgb = out[:, :, :3]
    alpha = out[:, :, 3].copy()
    h, w = rgb.shape[:2]

    info = dict(precomputed_info) if precomputed_info is not None else detect_checkerboard(rgba)
    if custom_colors and len(custom_colors) >= 2:
        def hex_to_arr(hx: str) -> np.ndarray:
            hx = hx.lstrip("#")
            return np.array([int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)], dtype=np.float32)

        c0, c1 = hex_to_arr(custom_colors[0]), hex_to_arr(custom_colors[1])
        info["colors"] = custom_colors[:2]
        info["detected"] = True
    elif info["detected"] and info["colors"]:
        def hex_to_arr(hx: str) -> np.ndarray:
            hx = hx.lstrip("#")
            return np.array([int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)], dtype=np.float32)

        c0, c1 = hex_to_arr(info["colors"][0]), hex_to_arr(info["colors"][1])
    elif force and info["colors"]:
        def hex_to_arr(hx: str) -> np.ndarray:
            hx = hx.lstrip("#")
            return np.array([int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)], dtype=np.float32)

        c0, c1 = hex_to_arr(info["colors"][0]), hex_to_arr(info["colors"][1])
    elif force:
        # Only try clustering border when user explicitly forced checkerboard mode.
        band = max(8, min(32, min(h, w) // 10))
        border_mask = np.zeros((h, w), dtype=bool)
        border_mask[:band, :] = True
        border_mask[-band:, :] = True
        border_mask[:, :band] = True
        border_mask[:, -band:] = True
        pair = _dominant_pair(rgb[border_mask], tolerance=tolerance + 10.0)
        if pair is None:
            return out, {**info, "removed_ratio": 0.0, "holes_removed": 0, "applied": False}
        c0, c1, _ = pair
    else:
        # Crucial quality guard: do NOT shred normal photos with white/gray studio backdrops!
        return out, {**info, "removed_ratio": 0.0, "holes_removed": 0, "applied": False}

    # Stage 2: candidate mask + border-connected flood fill (protects white objects inside subject)
    cand = _color_distance_mask(rgb, c0, c1, tolerance).astype(np.uint8)
    # Also allow thin anti-aliased neutral bridge pixels between the two checkerboard colors along tiles.
    mid = (c0 + c1) / 2.0
    rf = rgb.astype(np.float32)
    dist_mid = np.linalg.norm(rf - mid[None, None, :], axis=2)
    line_vec = c1 - c0
    line_len = float(np.linalg.norm(line_vec)) + 1e-6
    unit = line_vec / line_len
    delta0 = rf - c0[None, None, :]
    proj = np.sum(delta0 * unit[None, None, :], axis=2)
    perp = np.linalg.norm(delta0 - proj[:, :, None] * unit[None, None, :], axis=2)
    bridge = (proj >= -tolerance) & (proj <= line_len + tolerance) & (perp <= max(10.0, tolerance * 0.55))
    cand = np.where(bridge | (dist_mid <= tolerance * 0.65), 1, cand).astype(np.uint8)

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(cand, connectivity=8)

    # Identify labels touching image border.
    border_labels = set(np.unique(labels[0, :]))
    border_labels.update(np.unique(labels[-1, :]))
    border_labels.update(np.unique(labels[:, 0]))
    border_labels.update(np.unique(labels[:, -1]))
    border_labels.discard(0)

    border_lut = np.zeros(num_labels, dtype=bool)
    for bl in border_labels:
        border_lut[bl] = True
    remove_mask = border_lut[labels]

    # Stage 3: Interior Hole Hunter (letters O/A/B, handles, gaps)
    # Uses tight bounding-box slicing so even 50,000 tiny components run in milliseconds!
    holes_removed = 0
    if remove_holes:
        # First handle isolated dual-color interior regions.
        checked = 0
        for lbl in range(1, num_labels):
            if border_lut[lbl]:
                continue
            area = int(stats[lbl, cv2.CC_STAT_AREA])
            if area < 24:
                continue
            checked += 1
            if checked > 2000:
                break
            x = int(stats[lbl, cv2.CC_STAT_LEFT])
            y = int(stats[lbl, cv2.CC_STAT_TOP])
            bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
            bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
            comp_roi = labels[y : y + bh, x : x + bw] == lbl
            if _is_checker_region(rgb[y : y + bh, x : x + bw], comp_roi, c0, c1, tolerance):
                remove_mask[y : y + bh, x : x + bw] |= comp_roi
                holes_removed += 1

        # Second pass: find interior gray/secondary grid tiles even when touching a solid white subject region.
        lum0, lum1 = float(np.mean(c0)), float(np.mean(c1))
        dark_c, light_c = (c0, c1) if lum0 <= lum1 else (c1, c0)
        d_dark = np.linalg.norm(rf - dark_c[None, None, :], axis=2)
        d_light = np.linalg.norm(rf - light_c[None, None, :], axis=2)
        is_dark = (d_dark <= tolerance) & (~remove_mask)
        is_light = (d_light <= tolerance) & (~remove_mask)

        grid_px = int(info.get("grid_size_px") or 12)
        win = max(9, min(31, (grid_px * 2 + 1) | 1))
        near_dark = cv2.boxFilter(is_dark.astype(np.float32), -1, (win, win))
        near_light = cv2.boxFilter(is_light.astype(np.float32), -1, (win, win))
        grid_patch = (is_dark | is_light) & (near_dark > 0.14) & (near_light > 0.14)
        if np.any(grid_patch):
            n_g, g_lbl, g_stats, _ = cv2.connectedComponentsWithStats(grid_patch.astype(np.uint8), connectivity=8)
            min_patch = max(24, grid_px * grid_px // 2)
            pad_d = max(2, min(12, grid_px // 4))
            checked_g = 0
            for i in range(1, n_g):
                if int(g_stats[i, cv2.CC_STAT_AREA]) < min_patch:
                    continue
                checked_g += 1
                if checked_g > 500:
                    break
                x = int(g_stats[i, cv2.CC_STAT_LEFT])
                y = int(g_stats[i, cv2.CC_STAT_TOP])
                bw = int(g_stats[i, cv2.CC_STAT_WIDTH])
                bh = int(g_stats[i, cv2.CC_STAT_HEIGHT])
                x0, y0 = max(0, x - pad_d), max(0, y - pad_d)
                x1, y1 = min(w, x + bw + pad_d), min(h, y + bh + pad_d)
                comp_roi = g_lbl[y0:y1, x0:x1] == i
                if _is_checker_region(rgb[y0:y1, x0:x1], comp_roi, c0, c1, tolerance):
                    near_comp = cv2.dilate(comp_roi.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=pad_d) == 1
                    hole_fill = comp_roi | (near_comp & is_dark[y0:y1, x0:x1])
                    remove_mask[y0:y1, x0:x1] |= hole_fill
                    holes_removed += 1

    # Stage 4: Border color unmixing & edge defringe
    new_alpha = np.where(remove_mask, 0, alpha).astype(np.uint8)
    new_rgb = rgb.copy()

    if defringe:
        dilated = cv2.dilate(remove_mask.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=2)
        edge_ring = (dilated == 1) & (~remove_mask) & (new_alpha > 0)
        if np.any(edge_ring):
            ep = rf[edge_ring]
            d0 = np.linalg.norm(ep - c0[None, :], axis=1)
            d1 = np.linalg.norm(ep - c1[None, :], axis=1)
            dmin = np.minimum(d0, d1)
            fade_mask = dmin < (tolerance * 1.45)
            ys, xs = np.where(edge_ring)
            fy, fx = ys[fade_mask], xs[fade_mask]
            if len(fy) > 0:
                ratio = np.clip((dmin[fade_mask] - tolerance * 0.35) / (tolerance * 1.1), 0.0, 1.0)
                new_alpha[fy, fx] = np.minimum(new_alpha[fy, fx], (ratio * 255.0).astype(np.uint8))
                eroded_fg = cv2.erode((new_alpha > 200).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1)
                if np.any(eroded_fg):
                    blurred_fg = cv2.GaussianBlur(rgb, (5, 5), 0)
                    new_rgb[fy, fx] = blurred_fg[fy, fx]

    # Clean isolated 1-2px neutral dust specs using vectorized LUT.
    kept_fg = (new_alpha > 25).astype(np.uint8)
    nl, cl, stats_f, _ = cv2.connectedComponentsWithStats(kept_fg, connectivity=8)
    if nl > 1:
        dust_lut = stats_f[:, cv2.CC_STAT_AREA] <= 6
        dust_lut[0] = False
        new_alpha[dust_lut[cl]] = 0

    out[:, :, :3] = new_rgb
    out[:, :, 3] = new_alpha

    removed_ratio = float(np.mean(new_alpha < 20))
    return out, {
        **info,
        "applied": True,
        "removed_ratio": round(removed_ratio, 4),
        "holes_removed": holes_removed,
    }
