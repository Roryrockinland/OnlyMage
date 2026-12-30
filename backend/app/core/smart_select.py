from __future__ import annotations

import base64
import gc
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.config import CUSTOM_MODELS_DIR, MODELS_DIR
from app.core.bg_remove import _fast_guided_filter
from app.core.hardware import get_hardware_profile, get_safe_onnx_threads, get_system_memory_mb, is_valid_onnx_file
from app.core.win_guard import trim_working_set

_SAM_LOCK = threading.Lock()
_SAM_SESSIONS: dict[str, Any] = {}
_SAM_LAST_USED = 0.0
_SAM_IDLE_TIMER: threading.Timer | None = None

_SAM_MODEL_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("sam2-tiny", "sam2_tiny_encoder.onnx", "sam2_tiny_decoder.onnx"),
    ("mobilesam", "mobilesam_encoder.onnx", "mobilesam_decoder.onnx"),
)


def _find_installed_sam() -> tuple[str, Path, Path] | None:
    """Locate optional local MobileSAM / SAM2 Tiny ONNX encoder+decoder pairs without auto-downloading."""
    for base_dir in (MODELS_DIR, CUSTOM_MODELS_DIR):
        if not base_dir.exists():
            continue
        for name, enc_name, dec_name in _SAM_MODEL_PAIRS:
            enc_p = base_dir / enc_name
            dec_p = base_dir / dec_name
            if is_valid_onnx_file(enc_p) and is_valid_onnx_file(dec_p):
                return name, enc_p, dec_p
    return None


def get_smart_select_status() -> dict[str, Any]:
    found = _find_installed_sam()
    return {
        "available": True,
        "engine": found[0] if found else "local_smart_grabcut",
        "onnx_ready": found is not None,
        "model_files": [found[1].name, found[2].name] if found else [],
        "supported_optional_onnx": [
            {"id": name, "encoder": enc, "decoder": dec}
            for name, enc, dec in _SAM_MODEL_PAIRS
        ],
    }


def unload_smart_select_cache() -> None:
    """Release any lazily loaded SAM ONNX sessions and trim working set."""
    with _SAM_LOCK:
        _SAM_SESSIONS.clear()
    gc.collect()
    trim_working_set()


def _schedule_sam_unload() -> None:
    global _SAM_IDLE_TIMER, _SAM_LAST_USED
    _SAM_LAST_USED = time.monotonic()
    idle_sec = int(get_hardware_profile().get("idle_unload_sec", 180))
    if _SAM_IDLE_TIMER is not None:
        try:
            _SAM_IDLE_TIMER.cancel()
        except Exception:
            pass

    def _check() -> None:
        if time.monotonic() - _SAM_LAST_USED >= idle_sec - 1:
            unload_smart_select_cache()

    t = threading.Timer(float(idle_sec), _check)
    t.daemon = True
    _SAM_IDLE_TIMER = t
    t.start()


def _run_sam_onnx(
    rgb: np.ndarray,
    points: list[dict[str, float]],
    enc_path: Path,
    dec_path: Path,
) -> np.ndarray | None:
    """Lazy-load MobileSAM/SAM2 ONNX pair and predict a 0..255 object mask for clicked points."""
    try:
        import onnxruntime as ort
    except Exception:
        return None

    h, w = rgb.shape[:2]
    key = f"{enc_path}|{dec_path}"
    with _SAM_LOCK:
        pair = _SAM_SESSIONS.get(key)
        if pair is None:
            _SAM_SESSIONS.clear()
            gc.collect()
            total_mb, _ = get_system_memory_mb()
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = get_safe_onnx_threads()
            opts.inter_op_num_threads = 1
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            if total_mb < 16384:
                opts.enable_cpu_mem_arena = False
                opts.enable_mem_pattern = False
            enc_sess = ort.InferenceSession(str(enc_path), sess_options=opts, providers=["CPUExecutionProvider"])
            dec_sess = ort.InferenceSession(str(dec_path), sess_options=opts, providers=["CPUExecutionProvider"])
            pair = (enc_sess, dec_sess)
            _SAM_SESSIONS[key] = pair

    enc_sess, dec_sess = pair
    _schedule_sam_unload()

    # Standard 1024 longest-side SAM preprocessing.
    target = 1024
    scale = target / float(max(h, w))
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    resized = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    mean = np.array([123.675, 116.28, 103.53], dtype=np.float32)
    std = np.array([58.395, 57.12, 57.375], dtype=np.float32)
    norm = (resized - mean) / std
    padded = np.zeros((target, target, 3), dtype=np.float32)
    padded[:nh, :nw, :] = norm
    inp_tensor = np.transpose(padded, (2, 0, 1))[None, :, :, :]

    enc_inp = enc_sess.get_inputs()[0].name
    embeddings = enc_sess.run(None, {enc_inp: inp_tensor})[0]

    coords = [[float(pt["x"]) * w * scale, float(pt["y"]) * h * scale] for pt in points]
    labels = [float(1 if int(pt.get("label", 1)) > 0 else 0) for pt in points]
    # Append SAM padding point (0, 0) with label -1.
    coords.append([0.0, 0.0])
    labels.append(-1.0)

    point_coords = np.array([coords], dtype=np.float32)
    point_labels = np.array([labels], dtype=np.float32)
    mask_input = np.zeros((1, 1, 256, 256), dtype=np.float32)
    has_mask_input = np.zeros((1,), dtype=np.float32)
    orig_im_size = np.array([float(h), float(w)], dtype=np.float32)

    dec_feeds: dict[str, Any] = {}
    for inp in dec_sess.get_inputs():
        n = inp.name
        if "embed" in n:
            dec_feeds[n] = embeddings
        elif "coord" in n:
            dec_feeds[n] = point_coords
        elif "label" in n:
            dec_feeds[n] = point_labels
        elif "mask_input" in n and "has" not in n:
            dec_feeds[n] = mask_input
        elif "has_mask" in n:
            dec_feeds[n] = has_mask_input
        elif "size" in n:
            dec_feeds[n] = orig_im_size

    outs = dec_sess.run(None, dec_feeds)
    masks = np.asarray(outs[0], dtype=np.float32)
    # Choose highest IoU mask if scores are provided.
    best_idx = 0
    if len(outs) > 1:
        scores = np.squeeze(np.asarray(outs[1], dtype=np.float32))
        if scores.ndim == 1 and len(scores) > 1:
            best_idx = int(np.argmax(scores))
    sq = np.squeeze(masks)
    pred = sq[best_idx] if sq.ndim == 3 else sq
    prob = 1.0 / (1.0 + np.exp(-np.clip(pred, -20.0, 20.0)))
    if prob.shape[:2] != (h, w):
        prob = cv2.resize(prob, (w, h), interpolation=cv2.INTER_LINEAR)
    return np.clip(prob * 255.0, 0, 255).astype(np.uint8)


def _run_local_smart_select(rgb: np.ndarray, alpha: np.ndarray, points: list[dict[str, float]]) -> np.ndarray:
    """
    Lightweight, low-RAM (<40MB) click-guided object selection using downsampled GrabCut
    + CIE LAB color affinity + RGB Guided Filter edge refinement.
    """
    h, w = rgb.shape[:2]
    max_side = 512
    sc = min(1.0, max_side / float(max(h, w)))
    sw = max(32, int(round(w * sc)))
    sh = max(32, int(round(h * sc)))

    small_rgb = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA) if sc < 1.0 else rgb
    small_alpha = cv2.resize(alpha, (sw, sh), interpolation=cv2.INTER_NEAREST) if sc < 1.0 else alpha
    bgr = cv2.cvtColor(small_rgb, cv2.COLOR_RGB2BGR)

    pos_pts: list[tuple[int, int]] = []
    neg_pts: list[tuple[int, int]] = []
    for pt in points:
        px = max(0, min(sw - 1, int(round(float(pt["x"]) * (sw - 1)))))
        py = max(0, min(sh - 1, int(round(float(pt["y"]) * (sh - 1)))))
        if int(pt.get("label", 1)) > 0:
            pos_pts.append((px, py))
        else:
            neg_pts.append((px, py))

    if not pos_pts:
        return np.zeros((h, w), dtype=np.uint8)

    # Seed GrabCut with LAB similarity region around positive clicks for fast, accurate object lock.
    lab = cv2.cvtColor(small_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    min_d = np.full((sh, sw), 1e9, dtype=np.float32)
    for px, py in pos_pts:
        seed_lab = lab[py, px]
        d = np.linalg.norm(lab - seed_lab[None, None, :], axis=2)
        min_d = np.minimum(min_d, d)

    gc_mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)
    gc_mask[min_d <= 22.0] = cv2.GC_PR_FGD

    # Outer 2px border defaults to probable background unless clicked.
    gc_mask[:2, :] = cv2.GC_PR_BGD
    gc_mask[-2:, :] = cv2.GC_PR_BGD
    gc_mask[:, :2] = cv2.GC_PR_BGD
    gc_mask[:, -2:] = cv2.GC_PR_BGD

    # Already-transparent pixels are definite background.
    gc_mask[small_alpha < 12] = cv2.GC_BGD

    r_pos = max(3, min(14, min(sw, sh) // 36))
    r_neg = max(3, min(14, min(sw, sh) // 36))
    for px, py in pos_pts:
        cv2.circle(gc_mask, (px, py), r_pos, int(cv2.GC_FGD), -1)
    for nx, ny in neg_pts:
        cv2.circle(gc_mask, (nx, ny), r_neg, int(cv2.GC_BGD), -1)

    has_fg = bool(np.any(gc_mask == cv2.GC_FGD))
    has_bg = bool(np.any((gc_mask == cv2.GC_BGD) | (gc_mask == cv2.GC_PR_BGD)))
    if has_fg and has_bg:
        try:
            bgd_model = np.zeros((1, 65), np.float64)
            fgd_model = np.zeros((1, 65), np.float64)
            cv2.grabCut(bgr, gc_mask, None, bgd_model, fgd_model, 3, cv2.GC_INIT_WITH_MASK)
        except Exception:
            pass

    fg_bin = ((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD)).astype(np.uint8)

    # Keep only connected components that contain at least one positive click so stray patches aren't selected.
    n_lbl, labels = cv2.connectedComponents(fg_bin, connectivity=8)
    keep_lut = np.zeros(n_lbl, dtype=bool)
    for px, py in pos_pts:
        lbl = int(labels[py, px])
        if lbl > 0:
            keep_lut[lbl] = True
    if np.any(keep_lut):
        fg_bin = keep_lut[labels].astype(np.uint8)

    # Smooth edges with Color-Aware RGB Guided Filter.
    refined_f = _fast_guided_filter(small_rgb, fg_bin.astype(np.float32), radius=3, eps=1.5e-3)
    refined_f = np.clip((refined_f - 0.12) / 0.76, 0.0, 1.0)
    mask_small = np.clip(refined_f * 255.0, 0, 255).astype(np.uint8)
    mask_full = cv2.resize(mask_small, (w, h), interpolation=cv2.INTER_LINEAR) if sc < 1.0 else mask_small
    mask_full[alpha < 8] = 0
    return mask_full


def run_smart_select(rgba: np.ndarray, points: list[dict[str, float]]) -> tuple[np.ndarray, dict[str, Any]]:
    """
    Click-guided object selection (1-click Smart Select / Magic Hand).
    Uses optional MobileSAM/SAM2 ONNX if installed, otherwise instant low-RAM local Smart Select.
    """
    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]
    engine = "local_smart_grabcut"
    mask: np.ndarray | None = None

    found = _find_installed_sam()
    if found is not None:
        name, enc_p, dec_p = found
        try:
            mask = _run_sam_onnx(rgb, points, enc_p, dec_p)
            if mask is not None:
                engine = name
        except Exception:
            mask = None

    if mask is None:
        mask = _run_local_smart_select(rgb, alpha, points)

    selected_ratio = float(np.mean(mask > 127))
    return mask, {
        "engine_used": engine,
        "onnx_used": engine != "local_smart_grabcut",
        "selected_ratio": round(selected_ratio, 4),
        "points_count": len(points),
    }


def encode_mask_png_b64(mask: np.ndarray) -> str:
    ok, buf = cv2.imencode(".png", mask)
    if not ok:
        raise RuntimeError("Gagal encode mask Smart Select.")
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
