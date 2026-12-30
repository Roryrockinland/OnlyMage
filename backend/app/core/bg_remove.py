from __future__ import annotations

from collections import OrderedDict
import gc
import hashlib
import os
from pathlib import Path
import threading
import time
from typing import Any

import cv2
import numpy as np

from app.config import CUSTOM_MODELS_DIR, MODELS_DIR
from app.core.hardware import get_hardware_profile, get_safe_onnx_threads, get_system_memory_mb, is_valid_onnx_file
from app.core.models_catalog import get_model_entry
from app.core.win_guard import trim_working_set

_SESSION_LOCK = threading.Lock()
_SESSION_CACHE: OrderedDict[str, Any] = OrderedDict()
_MASK_LOCK = threading.Lock()
_MASK_CACHE: OrderedDict[str, tuple[np.ndarray, str, bool]] = OrderedDict()
_LAST_USED_TS = 0.0
_IDLE_TIMER: threading.Timer | None = None


def _schedule_idle_unload() -> None:
    global _IDLE_TIMER, _LAST_USED_TS
    _LAST_USED_TS = time.monotonic()
    idle_sec = int(get_hardware_profile().get("idle_unload_sec", 180))
    if _IDLE_TIMER is not None:
        try:
            _IDLE_TIMER.cancel()
        except Exception:
            pass

    def _check_and_unload() -> None:
        if time.monotonic() - _LAST_USED_TS >= idle_sec - 1:
            clear_all_caches()

    t = threading.Timer(float(idle_sec), _check_and_unload)
    t.daemon = True
    _IDLE_TIMER = t
    t.start()


def clear_session_cache(model_path: Path | None = None) -> None:
    """Release cached ONNX sessions to free RAM immediately."""
    with _SESSION_LOCK:
        if model_path is None:
            _SESSION_CACHE.clear()
        else:
            _SESSION_CACHE.pop(str(model_path), None)
    trim_working_set()


def clear_all_caches() -> None:
    """Release both ONNX sessions and cached cutout masks and trim Windows working set."""
    with _SESSION_LOCK:
        _SESSION_CACHE.clear()
    with _MASK_LOCK:
        _MASK_CACHE.clear()
    trim_working_set()


def _max_cached_sessions() -> int:
    total_mb, _ = get_system_memory_mb()
    return 2 if total_mb >= 16384 else 1


def _has_gpu_provider() -> bool:
    try:
        import onnxruntime as ort

        avail = ort.get_available_providers()
        if "CUDAExecutionProvider" in avail or "CoreMLExecutionProvider" in avail:
            return True
        if os.environ.get("ONLYMAGE_USE_DIRECTML") == "1" and "DmlExecutionProvider" in avail:
            return True
        return False
    except Exception:
        return False


def _resolve_model_path(model_id: str) -> tuple[Path | None, int, str]:
    if model_id.startswith("custom/"):
        p = CUSTOM_MODELS_DIR / f"{model_id.removeprefix('custom/')}.onnx"
        return (p if is_valid_onnx_file(p) else None), 1024, model_id

    if model_id != "auto":
        entry = get_model_entry(model_id)
        if entry:
            p = MODELS_DIR / entry["filename"]
            if is_valid_onnx_file(p):
                return p, int(entry["input_size"]), entry["id"]

    # Hardware-aware auto fallback: because jobs run in an isolated Job Object worker,
    # RAM >= 6GB can safely use crisp 1024px models when installed!
    total_mb, _ = get_system_memory_mb()
    if _has_gpu_provider():
        priority = ("birefnet-general-lite", "ben2-base", "isnet-general-use", "birefnet-general", "silueta", "u2netp")
    elif total_mb >= 12288:
        priority = ("birefnet-general-lite", "isnet-general-use", "ben2-base", "silueta", "u2netp", "birefnet-general")
    elif total_mb >= 6144:
        priority = ("isnet-general-use", "birefnet-general-lite", "silueta", "u2netp", "ben2-base", "birefnet-general")
    else:
        priority = ("silueta", "u2netp", "isnet-general-use", "birefnet-general-lite", "ben2-base", "birefnet-general")

    for preferred in priority:
        e = get_model_entry(preferred)
        if e:
            p = MODELS_DIR / e["filename"]
            if is_valid_onnx_file(p):
                return p, int(e["input_size"]), e["id"]
    return None, 320, "fallback"


def _get_onnx_session(model_path: Path):
    key = str(model_path)
    with _SESSION_LOCK:
        if key in _SESSION_CACHE:
            _SESSION_CACHE.move_to_end(key)
            return _SESSION_CACHE[key]
        # Free existing session BEFORE allocating a new large model to avoid double peak RAM!
        max_keep = _max_cached_sessions()
        while len(_SESSION_CACHE) >= max_keep:
            _SESSION_CACHE.popitem(last=False)
        gc.collect()

    import onnxruntime as ort

    total_mb, _ = get_system_memory_mb()
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC if total_mb < 8500 else ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.intra_op_num_threads = get_safe_onnx_threads()
    opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    # CRITICAL Windows anti-freeze: disable thread busy-spinning so CPU doesn't starve OS / Task Manager!
    try:
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        opts.add_session_config_entry("session.inter_op.allow_spinning", "0")
    except Exception:
        pass
    # Disable greedy CPU memory arena on <16GB RAM so Windows never pagefile-thrashes.
    if total_mb < 16384:
        opts.enable_cpu_mem_arena = False
        opts.enable_mem_pattern = False

    available = ort.get_available_providers()
    providers = []
    # Do NOT auto-enable DirectML by default because Intel/AMD iGPUs can trigger Windows TDR hard freezes.
    allowed_order = ["CUDAExecutionProvider", "CoreMLExecutionProvider", "CPUExecutionProvider"]
    if os.environ.get("ONLYMAGE_USE_DIRECTML") == "1":
        allowed_order.insert(1, "DmlExecutionProvider")
    for cand in allowed_order:
        if cand in available:
            providers.append(cand)

    sess = ort.InferenceSession(str(model_path), sess_options=opts, providers=providers or ["CPUExecutionProvider"])

    with _SESSION_LOCK:
        _SESSION_CACHE[key] = sess
    return sess


def _preprocess_for_model(rgb: np.ndarray, target_w: int, target_h: int, model_key: str) -> np.ndarray:
    """Apply the exact normalization expected by each cutout model family."""
    resized = cv2.resize(rgb, (target_w, target_h), interpolation=cv2.INTER_AREA).astype(np.float32)
    key = model_key.lower()

    if "isnet" in key or "dis" in key:
        # IS-Net (DIS) expects [-0.5, 0.5] scaling, NOT ImageNet mean/std!
        norm = (resized / 255.0) - 0.5
    elif "u2net" in key or "silueta" in key:
        # U²-Net / Silueta normalize by max pixel value before ImageNet mean/std.
        mx = float(resized.max())
        scaled = resized / mx if mx > 1e-6 else resized / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        norm = (scaled - mean) / std
    else:
        # BiRefNet / BEN2 / RMBG-2.0 expect standard ImageNet normalization.
        scaled = resized / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        norm = (scaled - mean) / std

    return np.transpose(norm, (2, 0, 1))[None, :, :, :].astype(np.float32)


def _predict_mask_onnx(rgb: np.ndarray, model_path: Path, input_size: int, model_key: str = "") -> np.ndarray:
    h, w = rgb.shape[:2]
    sess = _get_onnx_session(model_path)
    inp = sess.get_inputs()[0]
    shape = inp.shape

    # Infer spatial size if model fixes it.
    if len(shape) == 4 and isinstance(shape[2], int) and isinstance(shape[3], int):
        target_h, target_w = shape[2], shape[3]
    else:
        target_h = target_w = input_size

    tensor = _preprocess_for_model(rgb, target_w, target_h, model_key or model_path.stem)
    outputs = sess.run(None, {inp.name: tensor})

    # Some multi-output exports (e.g., BiRefNet / BEN2) put alpha matte in last or first tensor.
    pred = np.asarray(outputs[0], dtype=np.float32)
    if len(outputs) > 1 and pred.ndim == 4 and pred.shape[1] == 3:
        # Foreground RGB came first; pick the single-channel mask output.
        for o in outputs[1:]:
            arr = np.asarray(o, dtype=np.float32)
            if arr.squeeze().ndim == 2:
                pred = arr
                break

    pred = np.squeeze(pred)
    if pred.ndim == 3:
        pred = pred[0]

    # Apply sigmoid only if model outputs raw logits outside [0, 1].
    pmin, pmax = float(pred.min()), float(pred.max())
    if pmin < -0.05 or pmax > 1.05:
        pred = 1.0 / (1.0 + np.exp(-np.clip(pred, -20.0, 20.0)))
    else:
        pred = np.clip(pred, 0.0, 1.0)
        # Only normalize U²-Net-like probability maps whose dynamic range is compressed.
        if ("u2net" in (model_key or model_path.stem).lower() or "silueta" in (model_key or model_path.stem).lower()) and (pmax - pmin > 0.15):
            pred = (pred - pmin) / (pmax - pmin)

    interp = cv2.INTER_AREA if (target_h > h or target_w > w) else cv2.INTER_LINEAR
    mask = cv2.resize(pred, (w, h), interpolation=interp)
    return np.clip(mask * 255.0, 0, 255).astype(np.uint8)


def _fallback_smart_cutout(rgb: np.ndarray) -> np.ndarray:
    """
    Zero-download local fallback when no ONNX model is downloaded yet:
    Uses LAB+RGB border-connected flood fill for white/uniform studio backdrops,
    or downsampled GrabCut (with border pixels explicitly marked as background!) so it never hangs.
    """
    h, w = rgb.shape[:2]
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
    med_lum = float(np.mean(med))
    med_sat = float(np.max(med) - np.min(med))
    is_bright_neutral_bg = med_lum >= 210.0 and med_sat <= 30.0

    # Downsample for fast segmentation on high-res photos, then upscale mask cleanly.
    max_fb_side = 800
    sc = min(1.0, max_fb_side / max(h, w))
    if sc < 1.0:
        sw, sh = max(32, int(round(w * sc))), max(32, int(round(h * sc)))
        work = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    else:
        work = rgb
        sw, sh = w, h

    if spread < 32.0 or (is_bright_neutral_bg and spread < 48.0):
        # Use perceptual CIE LAB distance so JPEG compression & soft white shadows are removed cleanly!
        lab = cv2.cvtColor(work, cv2.COLOR_RGB2LAB).astype(np.float32)
        med_lab = np.median(
            np.concatenate([lab[0, :, :], lab[-1, :, :], lab[:, 0, :], lab[:, -1, :]], axis=0),
            axis=0,
        )
        dist_lab = np.linalg.norm(lab - med_lab[None, None, :], axis=2)
        dist_rgb = np.linalg.norm(work.astype(np.float32) - med[None, None, :], axis=2)

        if is_bright_neutral_bg:
            # Pure/off-white backdrop: also treat slightly darker soft gray shadows near borders as background.
            tol_lab = max(14.0, min(32.0, spread * 0.8 + 14.0))
            tol_rgb = max(24.0, min(68.0, spread * 1.8 + 26.0))
            lum = work.mean(axis=2)
            sat = work.max(axis=2) - work.min(axis=2)
            cand = ((dist_lab <= tol_lab) | (dist_rgb <= tol_rgb) | ((lum >= 225) & (sat <= 22))).astype(np.uint8)
        else:
            tol_lab = max(12.0, min(28.0, spread * 0.9 + 11.0))
            tol_rgb = max(20.0, min(58.0, spread * 1.9 + 18.0))
            cand = ((dist_lab <= tol_lab) | (dist_rgb <= tol_rgb)).astype(np.uint8)

        _, labels = cv2.connectedComponents(cand, connectivity=8)
        border_lbls = (
            set(np.unique(labels[0, :]))
            | set(np.unique(labels[-1, :]))
            | set(np.unique(labels[:, 0]))
            | set(np.unique(labels[:, -1]))
        )
        border_lbls.discard(0)
        bg_lut = np.zeros(int(labels.max()) + 1, dtype=bool)
        for bl in border_lbls:
            bg_lut[bl] = True
        bg_mask = bg_lut[labels]
        alpha_s = np.where(bg_mask, 0, 255).astype(np.uint8)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        alpha_s = cv2.morphologyEx(alpha_s, cv2.MORPH_OPEN, k)
        alpha_s = cv2.GaussianBlur(alpha_s, (3, 3), 0)
        return cv2.resize(alpha_s, (w, h), interpolation=cv2.INTER_LINEAR) if sc < 1.0 else alpha_s

    # Busy background -> DOWNSAMPLED GrabCut with explicit border-as-background hint!
    try:
        max_gc_side = 480
        gsc = min(1.0, max_gc_side / max(h, w))
        gw, gh = max(32, int(round(w * gsc))), max(32, int(round(h * gsc)))
        small = cv2.resize(rgb, (gw, gh), interpolation=cv2.INTER_AREA) if gsc < 1.0 else rgb
        bgr = cv2.cvtColor(small, cv2.COLOR_RGB2BGR)
        gc_mask = np.full((gh, gw), cv2.GC_PR_FGD, np.uint8)
        # Mark outer frame as definite background so GrabCut removes outer walls/white borders.
        b_px = max(2, min(12, min(gw, gh) // 16))
        gc_mask[:b_px, :] = cv2.GC_BGD
        gc_mask[-b_px:, :] = cv2.GC_BGD
        gc_mask[:, :b_px] = cv2.GC_BGD
        gc_mask[:, -b_px:] = cv2.GC_BGD
        # Soft probable-background ring inside the outer border.
        pb = max(b_px + 2, min(28, min(gw, gh) // 8))
        gc_mask[b_px:pb, b_px : gw - b_px] = cv2.GC_PR_BGD
        gc_mask[gh - pb : gh - b_px, b_px : gw - b_px] = cv2.GC_PR_BGD
        gc_mask[b_px : gh - b_px, b_px:pb] = cv2.GC_PR_BGD
        gc_mask[b_px : gh - b_px, gw - pb : gw - b_px] = cv2.GC_PR_BGD
        # Leave center as probable foreground (NOT definite GC_FGD, so white gaps can still be removed!).
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        cv2.grabCut(bgr, gc_mask, None, bgd_model, fgd_model, 3, cv2.GC_INIT_WITH_MASK)
        fg_small = np.where((gc_mask == cv2.GC_BGD) | (gc_mask == cv2.GC_PR_BGD), 0, 255).astype(np.uint8)
        fg = cv2.resize(fg_small, (w, h), interpolation=cv2.INTER_LINEAR) if gsc < 1.0 else fg_small
        return cv2.GaussianBlur(fg, (3, 3), 0)
    except Exception:
        return np.full((h, w), 255, dtype=np.uint8)


def defringe_edges(rgba: np.ndarray, strength: float = 0.75) -> np.ndarray:
    """Color decontamination to reduce bright/gray/green halo along semi-transparent edges."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    alpha = out[:, :, 3]

    edge = (alpha > 4) & (alpha < 245)
    if not np.any(edge):
        return out

    fg_solid = (alpha >= 230).astype(np.uint8)
    if not np.any(fg_solid):
        return out

    # Two-pass foreground color bleed: narrow crisp pass + slightly wider reach for thicker halos.
    fg_w = fg_solid.astype(np.float32)
    num = rgb * fg_w[:, :, None]
    est_fg = rgb.copy()
    for ksize in (5, 11):
        blur_rgb = cv2.GaussianBlur(num, (ksize, ksize), 0)
        blur_w = cv2.GaussianBlur(fg_w, (ksize, ksize), 0)
        valid = (blur_w > 0.03) & edge
        if np.any(valid):
            est_fg[valid] = blur_rgb[valid] / blur_w[valid, None]
            # Seed outer pixels so the wider pass diffuses real foreground color instead of dark background.
            num[valid] = est_fg[valid]
            fg_w[valid] = 1.0

    # Stronger decontamination on more transparent outer edge pixels.
    edge_weight = np.clip((245.0 - alpha[edge].astype(np.float32)) / 245.0, 0.25, 1.0) * float(strength)
    out_rgb = rgb.copy()
    out_rgb[edge] = rgb[edge] * (1.0 - edge_weight[:, None]) + est_fg[edge] * edge_weight[:, None]
    out[:, :, :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    return out


def _fast_guided_filter(guide_rgb: np.ndarray, alpha_f: np.ndarray, radius: int = 4, eps: float = 1e-3) -> np.ndarray:
    """O(N) edge-preserving guided filter using OpenCV boxFilter (zero Numba/RAM spike)."""
    I = cv2.cvtColor(guide_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    p = alpha_f.astype(np.float32)
    k = (radius * 2 + 1, radius * 2 + 1)
    mean_I = cv2.boxFilter(I, cv2.CV_32F, k)
    mean_p = cv2.boxFilter(p, cv2.CV_32F, k)
    mean_Ip = cv2.boxFilter(I * p, cv2.CV_32F, k)
    cov_Ip = mean_Ip - mean_I * mean_p
    mean_II = cv2.boxFilter(I * I, cv2.CV_32F, k)
    var_I = mean_II - mean_I * mean_I
    a = cov_Ip / (var_I + eps)
    b = mean_p - a * mean_I
    mean_a = cv2.boxFilter(a, cv2.CV_32F, k)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, k)
    return np.clip(mean_a * I + mean_b, 0.0, 1.0)


def _refine_alpha_edges(
    rgb: np.ndarray,
    alpha: np.ndarray,
    alpha_floor: int = 12,
    alpha_ceil: int = 242,
    edge_choke_px: float = 0.0,
) -> np.ndarray:
    """Fast guided edge refinement + alpha floor/ceil haze removal + optional white-halo choke."""
    h, w = alpha.shape[:2]
    a_f = alpha.astype(np.float32) / 255.0

    # PyMatting remains strictly opt-in only via ONLYMAGE_ENABLE_PYMATTING=1 on >= 12GB RAM.
    total_mb, _ = get_system_memory_mb()
    if os.environ.get("ONLYMAGE_ENABLE_PYMATTING") == "1" and total_mb >= 12288 and max(h, w) <= 1024:
        try:
            from pymatting import estimate_alpha_cf  # type: ignore[import-not-found]

            fg = (alpha > 235).astype(np.uint8)
            bg = (alpha < 15).astype(np.uint8)
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
            fg_e = cv2.erode(fg, k, iterations=1)
            bg_e = cv2.erode(bg, k, iterations=1)
            unknown_ratio = float(np.mean((fg_e == 0) & (bg_e == 0)))
            if 0.002 < unknown_ratio < 0.25:
                trimap = np.full((h, w), 0.5, dtype=np.float64)
                trimap[bg_e == 1] = 0.0
                trimap[fg_e == 1] = 1.0
                refined = estimate_alpha_cf(rgb.astype(np.float64) / 255.0, trimap)
                a_f = np.clip(refined.astype(np.float32), 0.0, 1.0)
        except Exception:
            pass
    else:
        edge = (alpha > 6) & (alpha < 248)
        if np.any(edge):
            guided = _fast_guided_filter(rgb, a_f, radius=4, eps=1.5e-3)
            # Only blend guided filter along transition band so solid interiors stay 100% sharp.
            soft_band = cv2.dilate(edge.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1) == 1
            a_f = np.where(soft_band, guided, a_f)

    # Alpha curve floor/ceiling clamp: removes faint white/gray fog while solidifying core subject.
    fl = float(max(0, min(100, alpha_floor))) / 255.0
    ce = float(max(150, min(255, alpha_ceil))) / 255.0
    if ce > fl + 0.05:
        a_f = np.clip((a_f - fl) / (ce - fl), 0.0, 1.0)

    out_u8 = np.clip(a_f * 255.0, 0, 255).astype(np.uint8)

    # Optional subtle edge choke (0.5 - 2.0 px) to eliminate stubborn 1px white halos.
    if edge_choke_px and float(edge_choke_px) > 0.05:
        ch = min(2.5, max(0.0, float(edge_choke_px)))
        r = max(1, int(round(ch)))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r * 2 + 1, r * 2 + 1))
        eroded = cv2.erode(out_u8, k, iterations=1)
        frac = min(1.0, ch / float(r))
        out_u8 = np.clip(out_u8.astype(np.float32) * (1.0 - frac) + eroded.astype(np.float32) * frac, 0, 255).astype(np.uint8)
        out_u8 = np.where(out_u8 < 10, 0, out_u8).astype(np.uint8)

    return out_u8


def _disk_mask_cache_dir() -> Path:
    from app.config import TEMP_DIR

    d = TEMP_DIR / "mask_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_cached_mask(cache_key: str, expected_shape: tuple[int, int]) -> np.ndarray | None:
    try:
        p = _disk_mask_cache_dir() / f"{cache_key}.png"
        if p.is_file():
            m = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
            if m is not None and m.shape[:2] == expected_shape:
                os.utime(p, None)
                return m
    except Exception:
        pass
    return None


def _save_cached_mask(cache_key: str, mask: np.ndarray, max_keep: int = 3) -> None:
    try:
        d = _disk_mask_cache_dir()
        dest = d / f"{cache_key}.png"
        tmp = dest.with_suffix(".png.tmp")
        ok, buf = cv2.imencode(".png", mask)
        if not ok:
            return
        tmp.write_bytes(buf.tobytes())
        os.replace(tmp, dest)
        # Prune oldest entries so cache stays tiny on disk.
        items = sorted(d.glob("*.png"), key=lambda x: x.stat().st_mtime, reverse=True)
        for old in items[max_keep:]:
            old.unlink(missing_ok=True)
    except Exception:
        pass


def _parse_hex_rgb(hx: str) -> np.ndarray | None:
    s = (hx or "").strip().lstrip("#")
    if len(s) != 6:
        return None
    try:
        return np.array([int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)], dtype=np.float32)
    except ValueError:
        return None


def measure_white_halo(rgba: np.ndarray) -> float:
    """Measure fraction (0..1) of visible outer edge pixels that look like leftover white/light-gray halo."""
    if rgba.ndim != 3 or rgba.shape[2] < 4:
        return 0.0
    alpha = rgba[:, :, 3]
    transparent = (alpha < 30).astype(np.uint8)
    if not np.any(transparent) or not np.any(alpha > 160):
        return 0.0
    # Inspect a 3px foreground ring hugging the transparent boundary.
    ring = (cv2.dilate(transparent, np.ones((7, 7), np.uint8), iterations=1) == 1) & (alpha > 140)
    if not np.any(ring):
        return 0.0
    pix = rgba[:, :, :3][ring].astype(np.float32)
    lum = pix.mean(axis=1)
    sat = pix.max(axis=1) - pix.min(axis=1)
    return round(float(np.mean((lum >= 210.0) & (sat <= 34.0))), 4)


def remove_solid_color_unmix(
    rgba: np.ndarray,
    target_hex: str = "#FFFFFF",
    mode: str = "outer_and_gaps",
    tolerance: float = 28.0,
    softness: float = 22.0,
    choke_px: float = 0.0,
    unmix: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """
    Studio-grade solid background removal with GIMP-style Color-to-Alpha unmixing.
    Eliminates thick white die-cut sticker borders, white gaps around text, and white edge halos
    without destroying interior vibrant colors.

    mode:
      - "outer_and_gaps": removes target-color regions connected to image borders or already-transparent
                          exterior, plus small enclosed letter-counter holes (D/O/A/B/e/o), preserving
                          larger decorative interior shapes.
      - "all":            removes ALL target-color pixels everywhere (ideal for logo/DTF/screen print).
    """
    mode = (mode or "off").strip().lower()
    if mode not in ("outer_and_gaps", "all"):
        return rgba, {"applied": False, "mode": mode}

    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    alpha_in = out[:, :, 3].astype(np.float32)
    h, w = rgb.shape[:2]

    # Auto target color if empty/auto, otherwise parse hex (defaults to pure white).
    target_rgb = _parse_hex_rgb(target_hex) if (target_hex and target_hex.lower() != "auto") else None
    if target_rgb is None:
        # Sample opaque bright border or edge ring if already AI-cutout.
        opaque_border = np.zeros((h, w), dtype=bool)
        b = max(3, min(14, min(h, w) // 20))
        opaque_border[:b, :] = True
        opaque_border[-b:, :] = True
        opaque_border[:, :b] = True
        opaque_border[:, -b:] = True
        samples = rgb[opaque_border & (alpha_in > 120)]
        if len(samples) < 32:
            ring = (cv2.dilate((alpha_in < 30).astype(np.uint8), np.ones((9, 9), np.uint8)) == 1) & (alpha_in > 180)
            samples = rgb[ring]
        target_rgb = np.median(samples, axis=0).astype(np.float32) if len(samples) >= 32 else np.array([255.0, 255.0, 255.0], dtype=np.float32)

    is_white_target = float(target_rgb.mean()) >= 220.0 and float(target_rgb.max() - target_rgb.min()) <= 25.0

    # Perceptual CIE LAB distance captures off-white JPEG artifacts & soft neutral shadows cleanly.
    lab = cv2.cvtColor(out[:, :, :3], cv2.COLOR_RGB2LAB).astype(np.float32)
    target_lab = cv2.cvtColor(target_rgb.reshape(1, 1, 3).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)[0, 0]
    d_lab = np.linalg.norm(lab - target_lab[None, None, :], axis=2)

    tol = float(max(4.0, min(95.0, tolerance)))
    soft = float(max(6.0, min(80.0, softness)))
    t_low = max(3.0, tol * 0.52)
    t_high = max(t_low + 8.0, tol + soft)

    # Extra neutral-white guard so light pastel JPEG compression around pure white gets caught accurately.
    if is_white_target:
        lum = rgb.mean(axis=2)
        sat = rgb.max(axis=2) - rgb.min(axis=2)
        # Treat very bright, near-zero-saturation pixels as pure background candidates.
        cand_mask = ((d_lab <= tol) | ((lum >= max(205.0, 255.0 - tol * 1.4)) & (sat <= max(14.0, tol * 0.7)))).astype(np.uint8)
        soft_mask = ((d_lab <= t_high) | ((lum >= max(175.0, 255.0 - t_high * 1.4)) & (sat <= max(28.0, t_high * 0.9)))).astype(np.uint8)
    else:
        cand_mask = (d_lab <= tol).astype(np.uint8)
        soft_mask = (d_lab <= t_high).astype(np.uint8)

    if mode == "outer_and_gaps":
        # Expand exterior seed = image border + already-transparent AI-cutout exterior.
        exterior_seed = (alpha_in < 30).astype(np.uint8)
        exterior_seed[0, :] = 1
        exterior_seed[-1, :] = 1
        exterior_seed[:, 0] = 1
        exterior_seed[:, -1] = 1
        exterior_adj = cv2.dilate(exterior_seed, np.ones((3, 3), np.uint8), iterations=1) == 1

        # Use soft_mask for connectivity? No, use cand_mask so thin colored strokes block leakage into subject!
        n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(cand_mask, connectivity=8)
        remove_lut = np.zeros(n_lbl, dtype=bool)
        if n_lbl > 1:
            # 1) Any white region touching the exterior (removes outer white sticker border & strips behind text).
            touch_lbls = np.unique(labels[exterior_adj])
            for tl in touch_lbls:
                if tl > 0:
                    remove_lut[tl] = True

            # 2) Enclosed small/medium letter counters (e.g. inside D, O, A, B, e, o, a) bounded by dark/saturated text.
            #    Larger enclosed graphic blocks (like wide sun stripes) are preserved in outer_and_gaps mode.
            img_area = float(h * w)
            max_hole_area = max(450.0, img_area * 0.025)
            gray = rgb.mean(axis=2)
            for lbl in range(1, n_lbl):
                if remove_lut[lbl]:
                    continue
                area = float(stats[lbl, cv2.CC_STAT_AREA])
                if area < 4.0 or area > max_hole_area:
                    continue
                x = int(stats[lbl, cv2.CC_STAT_LEFT])
                y = int(stats[lbl, cv2.CC_STAT_TOP])
                bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
                bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
                x0, y0 = max(0, x - 3), max(0, y - 3)
                x1, y1 = min(w, x + bw + 3), min(h, y + bh + 3)
                sub_mask = labels[y0:y1, x0:x1] == lbl
                ring = (cv2.dilate(sub_mask.astype(np.uint8), np.ones((5, 5), np.uint8)) == 1) & (~sub_mask)
                if np.any(ring):
                    # Use 35th percentile so anti-aliased inner pixels don't hide dark navy/black text strokes.
                    ring_lum = float(np.percentile(gray[y0:y1, x0:x1][ring], 35))
                    if ring_lum < 120.0:
                        remove_lut[lbl] = True

        removed_core = remove_lut[labels]
        # Only allow soft unmixing/transition right in a narrow 4px band hugging removed regions.
        transition_zone = (cv2.dilate(removed_core.astype(np.uint8), np.ones((9, 9), np.uint8)) == 1) & (soft_mask == 1) & (~removed_core)
        # Also catch existing white halo hugging already-transparent exterior pixels.
        outer_halo_zone = (cv2.dilate((alpha_in < 30).astype(np.uint8), np.ones((7, 7), np.uint8)) == 1) & (soft_mask == 1) & (alpha_in >= 30)
        unmix_zone = transition_zone | outer_halo_zone
    else:
        removed_core = cand_mask == 1
        unmix_zone = (soft_mask == 1) & (~removed_core)

    # Exact GIMP-style Color-to-Alpha formula to compute minimum alpha & recover pure edge color.
    out_alpha = alpha_in.copy()
    out_alpha[removed_core] = 0.0
    out_rgb = rgb.copy()

    if np.any(unmix_zone):
        c_pix = rgb[unmix_zone]
        b_vec = target_rgb[None, :]
        # Per-channel minimal alpha needed to explain c_pix as mix of foreground F in [0,255] and bg b_vec.
        a_hi = np.where(c_pix >= b_vec, (c_pix - b_vec) / np.maximum(255.0 - b_vec, 1.0), 0.0)
        a_lo = np.where(c_pix < b_vec, (b_vec - c_pix) / np.maximum(b_vec, 1.0), 0.0)
        a_c2a = np.clip(np.max(np.maximum(a_hi, a_lo), axis=1), 0.0, 1.0)

        # Ramp from LAB distance keeps solid near-white pixels clean and vivid edges solid.
        ramp = np.clip((d_lab[unmix_zone] - t_low) / max(t_high - t_low, 1.0), 0.0, 1.0)
        if unmix:
            # Take smooth conservative blend favoring crisp Color-to-Alpha along anti-aliased borders.
            new_a = np.clip(np.minimum(ramp, a_c2a * 1.15), 0.0, 1.0)
            # Recover true foreground color by unmixing target background from semi-transparent pixels!
            denom = np.maximum(new_a[:, None], 0.08)
            recovered = (c_pix - (1.0 - new_a[:, None]) * b_vec) / denom
            # Only blend recovered RGB strongly where pixel actually became partially transparent.
            mix_w = np.clip((1.0 - new_a) * 1.25, 0.0, 1.0)[:, None]
            out_rgb[unmix_zone] = np.clip(c_pix * (1.0 - mix_w) + np.clip(recovered, 0.0, 255.0) * mix_w, 0.0, 255.0)
        else:
            new_a = ramp

        # Suppress faint residual fog (< 6%) to pure transparent.
        new_a = np.where(new_a < 0.06, 0.0, new_a)
        out_alpha[unmix_zone] = np.minimum(out_alpha[unmix_zone], new_a * 255.0)

    out_a_u8 = np.clip(out_alpha, 0, 255).astype(np.uint8)

    # Purge orphaned 1px outer gray/white sticker wisps left behind after removing a white die-cut border
    # (connected components that touch the removed white border AND have very thin width or tiny area).
    if np.any(removed_core):
        fg_bin = (out_a_u8 >= 20).astype(np.uint8)
        n_fg, fg_lbl, fg_stats, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
        if n_fg > 1:
            # True text/dots like "i" or bullets are compact & solid; ghost sticker outlines are thin,
            # low-density, or very small detached islands hugging the old exterior.
            drop_lut = np.zeros(n_fg, dtype=bool)
            old_ext = (cv2.dilate((alpha_in < 30).astype(np.uint8), np.ones((7, 7), np.uint8)) == 1)
            for idx in range(1, n_fg):
                area = int(fg_stats[idx, cv2.CC_STAT_AREA])
                bw = int(fg_stats[idx, cv2.CC_STAT_WIDTH])
                bh = int(fg_stats[idx, cv2.CC_STAT_HEIGHT])
                bbox_area = max(1, bw * bh)
                fill_density = area / float(bbox_area)
                if area <= 36:
                    drop_lut[idx] = True
                    continue
                # Thin hollow ring/arc hugging the old transparent exterior (ghost 1-2px outline).
                if fill_density < 0.14 and max(bw, bh) > 30:
                    comp_mask = fg_lbl == idx
                    if float(np.mean(old_ext[comp_mask])) > 0.45:
                        drop_lut[idx] = True
            if np.any(drop_lut):
                out_a_u8[drop_lut[fg_lbl]] = 0

    # Also erase any thin bright 1-2px rim pixels that sit isolated between transparent exterior & removed white.
    if is_white_target and np.any(removed_core):
        trans_both = ((alpha_in < 30) | removed_core).astype(np.uint8)
        open_check = cv2.erode(trans_both, np.ones((3, 3), np.uint8), iterations=1)
        # Pixels sandwiched with empty space on both sides (thin 1-2px ghost border) and neutral bright color.
        dil_orig_ext = cv2.dilate((alpha_in < 30).astype(np.uint8), np.ones((5, 5), np.uint8)) == 1
        dil_rem_white = cv2.dilate(removed_core.astype(np.uint8), np.ones((5, 5), np.uint8)) == 1
        sandwiched = dil_orig_ext & dil_rem_white & (out_a_u8 > 0) & (open_check == 0)
        if np.any(sandwiched):
            s_lum = out_rgb[sandwiched].mean(axis=1)
            s_sat = out_rgb[sandwiched].max(axis=1) - out_rgb[sandwiched].min(axis=1)
            kill_pix = (s_sat <= 45.0) & (s_lum >= 90.0)
            ys, xs = np.where(sandwiched)
            out_a_u8[ys[kill_pix], xs[kill_pix]] = 0

    # Optional subtle edge choke to trim stubborn 0.5-2.0px white rims.
    if choke_px and float(choke_px) > 0.05:
        ch = min(2.5, max(0.0, float(choke_px)))
        r = max(1, int(round(ch)))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r * 2 + 1, r * 2 + 1))
        eroded = cv2.erode(out_a_u8, k, iterations=1)
        frac = min(1.0, ch / float(r))
        out_a_u8 = np.clip(out_a_u8.astype(np.float32) * (1.0 - frac) + eroded.astype(np.float32) * frac, 0, 255).astype(np.uint8)
        out_a_u8 = np.where(out_a_u8 < 12, 0, out_a_u8).astype(np.uint8)

    # Drop isolated 1-2px opaque dust left behind after white removal.
    removed_ratio = float(np.mean((alpha_in >= 20) & (out_a_u8 < 20)))
    out[:, :, :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = out_a_u8

    hex_used = f"#{int(round(target_rgb[0])):02X}{int(round(target_rgb[1])):02X}{int(round(target_rgb[2])):02X}"
    return out, {
        "applied": True,
        "mode": mode,
        "target_color": hex_used,
        "tolerance": round(tol, 1),
        "softness": round(soft, 1),
        "choke_px": round(float(choke_px or 0.0), 2),
        "unmix": bool(unmix),
        "removed_ratio": round(removed_ratio, 4),
        "white_halo_after": measure_white_halo(out),
    }


def remove_chroma_key(
    rgba: np.ndarray,
    colors: list[str] | None = None,
    tolerance: float = 48.0,
    spill_suppress: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Remove green/blue screen, white, or custom multi-color background with spill suppression & unmixing."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    alpha = out[:, :, 3].astype(np.float32)

    if not colors:
        border = np.concatenate([rgb[0, :, :], rgb[-1, :, :], rgb[:, 0, :], rgb[:, -1, :]], axis=0)
        med = np.median(border, axis=0)
        target_colors = [med]
        used_hex = [f"#{int(med[0]):02X}{int(med[1]):02X}{int(med[2]):02X}"]
    else:
        target_colors = []
        used_hex = []
        for hx in colors:
            arr = _parse_hex_rgb(hx)
            if arr is not None:
                target_colors.append(arr)
                used_hex.append(f"#{hx.strip().lstrip('#').upper()}")

    # If user picked a single neutral white/off-white chroma key, route to Color-to-Alpha unmixing for clean edges!
    if len(target_colors) == 1 and float(target_colors[0].mean()) >= 220.0 and float(target_colors[0].max() - target_colors[0].min()) <= 25.0:
        unmixed, info = remove_solid_color_unmix(
            out,
            target_hex=used_hex[0],
            mode="all",
            tolerance=max(10.0, min(85.0, tolerance * 0.72)),
            softness=20.0,
            unmix=spill_suppress,
        )
        return unmixed, {**info, "colors": used_hex}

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
            avg_rb = (rgb[:, :, 0] + rgb[:, :, 2]) * 0.5
            spill = np.maximum(0.0, rgb[:, :, 1] - avg_rb)
            rgb[:, :, 1] = rgb[:, :, 1] - spill * 0.75
        elif dom[2] > dom[0] + 25 and dom[2] > dom[1] + 25:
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
    alpha_floor: int = 12,
    alpha_ceil: int = 242,
    edge_choke_px: float = 0.0,
    unwhite: bool = True,
    cache_key: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    rgb = rgba[:, :, :3]
    h, w = rgb.shape[:2]
    model_path, input_size, resolved_key = _resolve_model_path(model_id or "auto")

    used_engine = "fallback_local_grabcut"
    cache_hit = False
    full_key = None
    if cache_key:
        sig = f"{cache_key}|{resolved_key}|{w}x{h}|{model_path.stat().st_mtime if model_path else 0}"
        full_key = hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]
        cached = _load_cached_mask(full_key, (h, w))
        if cached is not None:
            alpha = cached
            used_engine = model_path.stem if model_path is not None else "fallback_local_grabcut"
            cache_hit = True

    if not cache_hit:
        if model_path is not None:
            try:
                alpha = _predict_mask_onnx(rgb, model_path, input_size, model_key=resolved_key)
                used_engine = model_path.stem
                _schedule_idle_unload()
            except Exception as exc:
                alpha = _fallback_smart_cutout(rgb)
                used_engine = f"fallback_local ({type(exc).__name__})"
        else:
            alpha = _fallback_smart_cutout(rgb)
        if full_key:
            _save_cached_mask(full_key, alpha)

    out = rgba.copy()
    out[:, :, 3] = np.minimum(out[:, :, 3], alpha)

    if alpha_matting:
        out[:, :, 3] = _refine_alpha_edges(
            rgb,
            out[:, :, 3],
            alpha_floor=alpha_floor,
            alpha_ceil=alpha_ceil,
            edge_choke_px=edge_choke_px,
        )

    if defringe or unwhite:
        out = defringe_edges(out, strength=0.85 if unwhite else 0.7)

    return out, {
        "engine_used": used_engine,
        "onnx_model_loaded": model_path is not None and "fallback" not in used_engine,
        "cache_hit": cache_hit,
        "defringe": defringe,
        "alpha_floor": alpha_floor,
        "edge_choke_px": edge_choke_px,
        "transparent_ratio": round(float(np.mean(out[:, :, 3] < 20)), 4),
    }
