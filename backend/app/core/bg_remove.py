from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.config import CUSTOM_MODELS_DIR, MODELS_DIR
from app.core.models_catalog import get_model_entry

_SESSION_CACHE: dict[str, Any] = {}


def _resolve_model_path(model_id: str) -> tuple[Path | None, int]:
    if model_id.startswith("custom/"):
        p = CUSTOM_MODELS_DIR / f"{model_id.removeprefix('custom/')}.onnx"
        return (p if p.exists() else None), 1024

    entry = get_model_entry(model_id)
    if entry:
        p = MODELS_DIR / entry["filename"]
        if p.exists():
            return p, int(entry["input_size"])

    # Auto fallback to any installed local model (prefer MIT BiRefNet-lite / BEN2 / isnet / u2netp).
    for preferred in ("birefnet-general-lite", "ben2-base", "isnet-general-use", "birefnet-general", "silueta", "u2netp"):
        e = get_model_entry(preferred)
        if e:
            p = MODELS_DIR / e["filename"]
            if p.exists():
                return p, int(e["input_size"])
    return None, 320


def _get_onnx_session(model_path: Path):
    key = str(model_path)
    if key in _SESSION_CACHE:
        return _SESSION_CACHE[key]
    import onnxruntime as ort

    available = ort.get_available_providers()
    providers = []
    for cand in ("CUDAExecutionProvider", "DmlExecutionProvider", "CoreMLExecutionProvider", "CPUExecutionProvider"):
        if cand in available:
            providers.append(cand)
    sess = ort.InferenceSession(str(model_path), providers=providers or ["CPUExecutionProvider"])
    _SESSION_CACHE[key] = sess
    return sess


def _predict_mask_onnx(rgb: np.ndarray, model_path: Path, input_size: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    sess = _get_onnx_session(model_path)
    inp = sess.get_inputs()[0]
    shape = inp.shape

    # Infer spatial size if model fixes it.
    if len(shape) == 4 and isinstance(shape[2], int) and isinstance(shape[3], int):
        target_h, target_w = shape[2], shape[3]
    else:
        target_h = target_w = input_size

    resized = cv2.resize(rgb, (target_w, target_h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    norm = (resized - mean) / std
    tensor = np.transpose(norm, (2, 0, 1))[None, :, :, :].astype(np.float32)

    outputs = sess.run(None, {inp.name: tensor})
    pred = np.array(outputs[0], dtype=np.float32)
    pred = np.squeeze(pred)
    if pred.ndim == 3:
        pred = pred[0]

    # Apply sigmoid if logits range outside [0, 1].
    pmin, pmax = float(pred.min()), float(pred.max())
    if pmin < -0.05 or pmax > 1.05:
        pred = 1.0 / (1.0 + np.exp(-np.clip(pred, -20.0, 20.0)))

    # Normalize safely.
    pmin, pmax = float(pred.min()), float(pred.max())
    if pmax - pmin > 1e-6:
        pred = (pred - pmin) / (pmax - pmin)
    else:
        pred = np.ones_like(pred)

    mask = cv2.resize(pred, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.clip(mask * 255.0, 0, 255).astype(np.uint8)


def _fallback_smart_cutout(rgb: np.ndarray) -> np.ndarray:
    """
    Zero-download local fallback when no ONNX model is downloaded yet:
    Uses border-color flood segmentation + GrabCut refinement so first-run testing never crashes.
    """
    h, w = rgb.shape[:2]
    # Sample border pixels to check if background is fairly uniform.
    band = max(4, min(18, min(h, w) // 16))
    border = np.concatenate(
        [
            rgb[:band, :, :].reshape(-1, 3),
            rgb[-band:, :, :].reshape(-1, 3),
            rgb[:, :band, :].reshape(-1, 3),
            rgb[:, -band:, :].reshape(-1, 3),
        ],
        axis=0,
    ).astype(np.float32)
    med = np.median(border, axis=0)
    spread = float(np.median(np.linalg.norm(border - med[None, :], axis=1)))

    if spread < 26.0:
        # Uniform-ish background → precise flood fill from border.
        rf = rgb.astype(np.float32)
        dist = np.linalg.norm(rf - med[None, None, :], axis=2)
        tol = max(22.0, min(58.0, spread * 2.2 + 20.0))
        cand = (dist <= tol).astype(np.uint8)
        _, labels = cv2.connectedComponents(cand, connectivity=8)
        border_lbls = set(np.unique(labels[0, :])) | set(np.unique(labels[-1, :])) | set(np.unique(labels[:, 0])) | set(np.unique(labels[:, -1]))
        border_lbls.discard(0)
        bg_mask = np.isin(labels, list(border_lbls))
        alpha = np.where(bg_mask, 0, 255).astype(np.uint8)
        # Soft anti-aliased edge smoothing.
        alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
        return alpha

    # Busy background → GrabCut centered rectangle fallback.
    try:
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        gc_mask = np.zeros((h, w), np.uint8)
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        margin_x = max(2, int(w * 0.06))
        margin_y = max(2, int(h * 0.06))
        rect = (margin_x, margin_y, max(4, w - 2 * margin_x), max(4, h - 2 * margin_y))
        cv2.grabCut(bgr, gc_mask, rect, bgd_model, fgd_model, 4, cv2.GC_INIT_WITH_RECT)
        fg = np.where((gc_mask == 2) | (gc_mask == 0), 0, 255).astype(np.uint8)
        return cv2.GaussianBlur(fg, (3, 3), 0)
    except Exception:
        return np.full((h, w), 255, dtype=np.uint8)


def defringe_edges(rgba: np.ndarray, strength: float = 0.7) -> np.ndarray:
    """Color decontamination to reduce bright/gray/green halo along semi-transparent edges."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    alpha = out[:, :, 3]

    edge = (alpha > 8) & (alpha < 240)
    if not np.any(edge):
        return out

    # Inpaint/diffuse solid interior colors outward onto edge pixels.
    fg_solid = (alpha >= 235).astype(np.uint8)
    if not np.any(fg_solid):
        return out

    blurred_rgb = cv2.GaussianBlur(rgb * fg_solid[:, :, None], (7, 7), 0)
    blurred_w = cv2.GaussianBlur(fg_solid.astype(np.float32), (7, 7), 0)
    valid = blurred_w > 0.05
    est_fg = rgb.copy()
    est_fg[valid] = blurred_rgb[valid] / blurred_w[valid, None]

    out_rgb = rgb.copy()
    out_rgb[edge] = rgb[edge] * (1.0 - strength) + est_fg[edge] * strength
    out[:, :, :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    return out


def remove_chroma_key(
    rgba: np.ndarray,
    colors: list[str] | None = None,
    tolerance: float = 48.0,
    spill_suppress: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Remove green/blue screen or custom multi-color background with spill suppression."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    alpha = out[:, :, 3].astype(np.float32)

    if not colors:
        # Auto-detect dominant border color.
        h, w = rgb.shape[:2]
        border = np.concatenate([rgb[0, :, :], rgb[-1, :, :], rgb[:, 0, :], rgb[:, -1, :]], axis=0)
        med = np.median(border, axis=0)
        target_colors = [med]
        used_hex = [f"#{int(med[0]):02X}{int(med[1]):02X}{int(med[2]):02X}"]
    else:
        target_colors = []
        used_hex = []
        for hx in colors:
            s = hx.strip().lstrip("#")
            if len(s) == 6:
                arr = np.array([int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)], dtype=np.float32)
                target_colors.append(arr)
                used_hex.append(f"#{s.upper()}")

    soft = max(12.0, tolerance * 0.45)
    min_dist = np.full(rgb.shape[:2], 1e9, dtype=np.float32)
    for c in target_colors:
        d = np.linalg.norm(rgb - c[None, None, :], axis=2)
        min_dist = np.minimum(min_dist, d)

    key_alpha = np.clip((min_dist - (tolerance - soft)) / soft, 0.0, 1.0)
    new_alpha = np.minimum(alpha, key_alpha * 255.0).astype(np.uint8)

    if spill_suppress and target_colors:
        dom = target_colors[0]
        if dom[1] > dom[0] + 25 and dom[1] > dom[2] + 25:
            # Green spill suppression
            avg_rb = (rgb[:, :, 0] + rgb[:, :, 2]) * 0.5
            spill = np.maximum(0.0, rgb[:, :, 1] - avg_rb)
            rgb[:, :, 1] = rgb[:, :, 1] - spill * 0.75
        elif dom[2] > dom[0] + 25 and dom[2] > dom[1] + 25:
            # Blue spill suppression
            avg_rg = (rgb[:, :, 0] + rgb[:, :, 1]) * 0.5
            spill = np.maximum(0.0, rgb[:, :, 2] - avg_rg)
            rgb[:, :, 2] = rgb[:, :, 2] - spill * 0.75

    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = new_alpha
    return out, {"applied": True, "colors": used_hex, "tolerance": tolerance}


def remove_background(
    rgba: np.ndarray,
    model_id: str = "auto",
    defringe: bool = True,
    alpha_matting: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    rgb = rgba[:, :, :3]
    req_model = "birefnet-general-lite" if model_id == "auto" else model_id
    model_path, input_size = _resolve_model_path(req_model)

    used_engine = "fallback_local_grabcut"
    if model_path is not None:
        try:
            alpha = _predict_mask_onnx(rgb, model_path, input_size)
            used_engine = model_path.stem
        except Exception as exc:
            alpha = _fallback_smart_cutout(rgb)
            used_engine = f"fallback_local ({type(exc).__name__})"
    else:
        alpha = _fallback_smart_cutout(rgb)

    out = rgba.copy()
    out[:, :, 3] = np.minimum(out[:, :, 3], alpha)

    if alpha_matting:
        # Lightweight guided edge refinement (works everywhere without heavy RAM spikes).
        a_f = out[:, :, 3].astype(np.float32) / 255.0
        a_smooth = cv2.bilateralFilter(a_f, 5, 0.08, 5)
        edge = (out[:, :, 3] > 10) & (out[:, :, 3] < 245)
        blended = np.where(edge, a_smooth, a_f)
        out[:, :, 3] = np.clip(blended * 255.0, 0, 255).astype(np.uint8)

    if defringe:
        out = defringe_edges(out, strength=0.7)

    return out, {
        "engine_used": used_engine,
        "onnx_model_loaded": model_path is not None and "fallback" not in used_engine,
        "defringe": defringe,
        "transparent_ratio": round(float(np.mean(out[:, :, 3] < 20)), 4),
    }
