from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app.config import BIN_DIR, CUSTOM_MODELS_DIR, MODELS_DIR, ROOT_DIR


def _detect_cuda() -> dict[str, Any]:
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
            ).strip()
            if out:
                first = out.splitlines()[0]
                parts = [p.strip() for p in first.split(",")]
                return {
                    "available": True,
                    "name": parts[0],
                    "memory": parts[1] if len(parts) > 1 else "unknown",
                }
        except Exception:
            pass
    return {"available": False, "name": None, "memory": None}


def _detect_onnx_providers() -> list[str]:
    try:
        import onnxruntime as ort

        return list(ort.get_available_providers())
    except Exception:
        return []


def _find_binary(name: str) -> str | None:
    candidates = [
        BIN_DIR / name,
        BIN_DIR / f"{name}.exe",
    ]
    for c in candidates:
        if c.exists() and c.is_file():
            return str(c)
    found = shutil.which(name)
    return found


def list_installed_models() -> list[dict[str, Any]]:
    models: list[dict[str, Any]] = []
    if MODELS_DIR.exists():
        for p in sorted(MODELS_DIR.glob("*.onnx")):
            models.append(
                {
                    "id": p.stem,
                    "filename": p.name,
                    "path": str(p),
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                    "custom": False,
                }
            )
    if CUSTOM_MODELS_DIR.exists():
        for p in sorted(CUSTOM_MODELS_DIR.glob("*.onnx")):
            models.append(
                {
                    "id": f"custom/{p.stem}",
                    "filename": p.name,
                    "path": str(p),
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                    "custom": True,
                }
            )
    return models


def get_system_doctor() -> dict[str, Any]:
    cuda = _detect_cuda()
    onnx_providers = _detect_onnx_providers()
    realesrgan_bin = _find_binary("realesrgan-ncnn-vulkan")
    potrace_bin = _find_binary("potrace")
    inkscape_bin = _find_binary("inkscape")

    disk = shutil.disk_usage(ROOT_DIR)
    free_gb = round(disk.free / (1024**3), 2)

    recommended_provider = "CPU"
    if "CUDAExecutionProvider" in onnx_providers and cuda["available"]:
        recommended_provider = "CUDA"
    elif "DmlExecutionProvider" in onnx_providers:
        recommended_provider = "DirectML"
    elif "CoreMLExecutionProvider" in onnx_providers:
        recommended_provider = "CoreML / MPS"

    libs: dict[str, bool] = {}
    for mod in (
        "fastapi",
        "cv2",
        "numpy",
        "scipy",
        "PIL",
        "vtracer",
        "scour",
        "reportlab",
        "pytoshop",
        "ezdxf",
        "mcp",
        "onnxruntime",
        "pymatting",
    ):
        try:
            __import__(mod)
            libs[mod] = True
        except Exception:
            libs[mod] = False

    models = list_installed_models()

    return {
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count() or 1,
        "gpu": cuda,
        "onnx_providers": onnx_providers,
        "recommended_provider": recommended_provider,
        "disk_free_gb": free_gb,
        "binaries": {
            "realesrgan_vulkan": realesrgan_bin,
            "potrace": potrace_bin,
            "inkscape": inkscape_bin,
        },
        "libraries": libs,
        "installed_models": models,
        "status": "ready" if all(libs.get(k) for k in ("fastapi", "cv2", "PIL", "vtracer", "reportlab")) else "degraded",
    }
