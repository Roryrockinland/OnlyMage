from __future__ import annotations

import cv2
import numpy as np


def _order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def perspective_deskew(rgba: np.ndarray) -> tuple[np.ndarray, bool]:
    """Detect dominant rectangular document/card/logo contour and warp flat."""
    rgb = rgba[:, :, :3]
    h, w = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 60, 180)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]

    min_area = h * w * 0.18
    for c in contours:
        area = cv2.contourArea(c)
        if area < min_area:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4:
            rect = _order_points(approx.reshape(4, 2).astype("float32"))
            tl, tr, br, bl = rect
            width_a = float(np.linalg.norm(br - bl))
            width_b = float(np.linalg.norm(tr - tl))
            height_a = float(np.linalg.norm(tr - br))
            height_b = float(np.linalg.norm(tl - bl))
            max_w = max(int(max(width_a, width_b)), 32)
            max_h = max(int(max(height_a, height_b)), 32)
            dst = np.array(
                [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
                dtype="float32",
            )
            M = cv2.getPerspectiveTransform(rect, dst)
            warped = cv2.warpPerspective(rgba, M, (max_w, max_h), flags=cv2.INTER_CUBIC)
            return warped, True

    return rgba, False


def un_jpeg_clean(rgba: np.ndarray, strength: int = 1) -> np.ndarray:
    """Edge-preserving bilateral denoise + subtle sharpening to clean WhatsApp/JPEG blocks."""
    out = rgba.copy()
    rgb = out[:, :, :3]
    d = 5 if strength <= 1 else 7
    sigma = 22 if strength <= 1 else 36
    cleaned = cv2.bilateralFilter(rgb, d, sigma, sigma)
    # Restore crisp edges with gentle unsharp mask.
    blur = cv2.GaussianBlur(cleaned, (0, 0), 1.0)
    sharp = cv2.addWeighted(cleaned, 1.25, blur, -0.25, 0)
    out[:, :, :3] = np.clip(sharp, 0, 255).astype(np.uint8)
    return out


def moire_clean(rgba: np.ndarray) -> np.ndarray:
    """Reduce periodic screen-photo moiré stripes using soft high-frequency FFT attenuation."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    h, w = rgb.shape[:2]
    cy, cx = h // 2, w // 2
    r_inner = max(12, min(h, w) // 6)

    for ch in range(3):
        f = np.fft.fftshift(np.fft.fft2(rgb[:, :, ch]))
        mag = np.log1p(np.abs(f))
        med = float(np.median(mag))
        std = float(np.std(mag)) + 1e-6

        yy, xx = np.ogrid[:h, :w]
        dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
        spike_mask = (dist > r_inner) & (mag > med + 4.2 * std)
        if np.any(spike_mask):
            f[spike_mask] *= 0.15
        inv = np.fft.ifft2(np.fft.ifftshift(f))
        out[:, :, ch] = np.clip(np.real(inv), 0, 255).astype(np.uint8)
    return out


def extract_signature_paper(rgba: np.ndarray, threshold_offset: int = 16) -> np.ndarray:
    """
    Scan signature/stamp from paper photo:
    Flatten uneven lighting/shadows with fast downsampled background estimation,
    remove paper background cleanly, preserve crisp ink alpha.
    """
    rgb = rgba[:, :, :3]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape[:2]

    # Estimate uneven paper illumination on a downsampled copy (fast even on 12MP photos!).
    k = max(25, (min(h, w) // 10) | 1)
    if max(h, w) > 512:
        sc = 512.0 / max(h, w)
        small = cv2.resize(gray, (max(32, int(round(w * sc))), max(32, int(round(h * sc)))), interpolation=cv2.INTER_AREA)
        sk = max(15, int(round(k * sc)) | 1)
        bg = cv2.resize(cv2.GaussianBlur(small, (sk, sk), 0), (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        bg = cv2.GaussianBlur(gray, (k, k), 0)
    normalized = np.clip((gray.astype(np.float32) / np.maximum(bg.astype(np.float32), 1.0)) * 255.0, 0, 255).astype(np.uint8)

    # Compute soft ink alpha: dark strokes become opaque, bright paper becomes transparent.
    otsu_t, _ = cv2.threshold(normalized, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    cutoff = max(120, min(235, int(otsu_t) + threshold_offset))
    soft_range = 42.0
    alpha = np.clip((cutoff - normalized.astype(np.float32)) / soft_range, 0.0, 1.0)
    alpha_u8 = (alpha * 255.0).astype(np.uint8)

    # Suppress tiny specks of paper dust via vectorized LUT.
    mask = (alpha_u8 > 25).astype(np.uint8)
    nl, cl, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if nl > 1:
        dust_lut = stats[:, cv2.CC_STAT_AREA] < 8
        dust_lut[0] = False
        alpha_u8[dust_lut[cl]] = 0

    out = np.zeros_like(rgba)
    out[:, :, :3] = rgb
    out[:, :, 3] = alpha_u8
    return out
