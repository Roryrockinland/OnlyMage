from __future__ import annotations

import cv2
import numpy as np


def split_multiple_objects(
    rgba: np.ndarray,
    min_area_ratio: float = 0.004,
    padding_px: int = 10,
) -> list[np.ndarray]:
    """Detect separate objects/stickers on a transparent canvas and crop each cleanly."""
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3]
    fg = (alpha > 20).astype(np.uint8)

    # Merge very close sub-parts (e.g., dot on letter 'i') slightly.
    kernel = np.ones((5, 5), np.uint8)
    grouped = cv2.dilate(fg, kernel, iterations=2)
    nl, labels, stats, _ = cv2.connectedComponentsWithStats(grouped, connectivity=8)

    min_area = max(64, int(h * w * min_area_ratio))
    boxes: list[tuple[int, int, int, int, int]] = []
    for i in range(1, nl):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        x = int(stats[i, cv2.CC_STAT_LEFT])
        y = int(stats[i, cv2.CC_STAT_TOP])
        bw = int(stats[i, cv2.CC_STAT_WIDTH])
        bh = int(stats[i, cv2.CC_STAT_HEIGHT])
        boxes.append((y, x, bw, bh, i))

    if len(boxes) <= 1:
        return [rgba]

    # Sort left-to-right, top-to-bottom.
    boxes.sort(key=lambda b: (b[0] // max(h // 6, 32), b[1]))
    results: list[np.ndarray] = []

    for y, x, bw, bh, lbl in boxes:
        x0 = max(0, x - padding_px)
        y0 = max(0, y - padding_px)
        x1 = min(w, x + bw + padding_px)
        y1 = min(h, y + bh + padding_px)

        crop = rgba[y0:y1, x0:x1].copy()
        obj_mask = (labels[y0:y1, x0:x1] == lbl)
        crop[:, :, 3] = np.where(obj_mask, crop[:, :, 3], 0)
        results.append(crop)

    return results if results else [rgba]
