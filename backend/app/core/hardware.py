from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app.config import BIN_DIR, CUSTOM_MODELS_DIR, FRONTEND_DIST_DIR, MODELS_DIR, ROOT_DIR


def get_system_memory_mb() -> tuple[int, int]:
    """Return (total_mb, available_mb) cross-platform without requiring psutil."""
    system = platform.system().lower()
    try:
        if system == "linux":
            mem: dict[str, int] = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:"):
                        mem[parts[0]] = int(parts[1]) // 1024
            total = mem.get("MemTotal:", 0)
            avail = mem.get("MemAvailable:", total // 2)
            if total > 0:
                return total, avail
        elif system == "darwin":
            total_bytes = int(
                subprocess.check_output(["sysctl", "-n", "hw.memsize"], stderr=subprocess.DEVNULL, text=True, timeout=3).strip()
            )
            total = total_bytes // (1024 * 1024)
            return total, total // 2
        elif system == "windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
                return int(stat.ullTotalPhys // (1024 * 1024)), int(stat.ullAvailPhys // (1024 * 1024))
    except Exception:
        pass
    return 8192, 4096


def set_low_process_priority() -> None:
    """Lower process priority so OS UI, mouse, keyboard, and Task Manager ALWAYS stay responsive."""
    try:
        if platform.system().lower() == "windows":
            # BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
            handle = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
            ctypes.windll.kernel32.SetPriorityClass(handle, 0x00004000)  # type: ignore[attr-defined]
        elif hasattr(os, "nice"):
            os.nice(5)
    except Exception:
        pass


def get_safe_onnx_threads() -> int:
    """Leave ample CPU headroom so Windows Explorer / Task Manager can never freeze."""
    env_override = os.environ.get("ONLYMAGE_THREADS", "").strip()
    if env_override.isdigit() and int(env_override) >= 1:
        return int(env_override)
    cpus = os.cpu_count() or 2
    total_mb, _ = get_system_memory_mb()
    if total_mb < 8500:
        return 1 if cpus <= 2 else 2
    if cpus <= 2:
        return 1
    if cpus <= 4:
        return 2
    return min(4, max(2, cpus - 2))


def get_safe_max_side(for_upscale: bool = False) -> int:
    """Cap extreme pixel dimensions based on total system RAM to prevent Windows pagefile thrashing/hangs."""
    env_cap = os.environ.get("ONLYMAGE_MAX_SIDE", "").strip()
    if env_cap.isdigit() and int(env_cap) >= 512:
        return int(env_cap)
    total_mb, _ = get_system_memory_mb()
    if for_upscale:
        if total_mb < 6144:
            return 2048
        if total_mb < 12288:
            return 3072
        if total_mb < 20480:
            return 3840
        return 4608
    if total_mb < 6144:
        return 1920
    if total_mb < 10240:
        return 2400
    if total_mb < 16384:
        return 3072
    return 4096


def get_ram_budget_mb() -> int:
    """Hard RAM budget for each isolated worker process so Windows never pagefile-thrashes."""
    total_mb, _ = get_system_memory_mb()
    if total_mb <= 0:
        return 1536
    budget = int(total_mb * 0.40)
    return max(768, min(3584, budget))


def get_hardware_profile() -> dict[str, Any]:
    """Classify machine into Eco / Balanced / Pro for automatic safe defaults."""
    total_mb, _ = get_system_memory_mb()
    cpus = os.cpu_count() or 2
    cuda = _detect_cuda()
    if total_mb < 6500 or cpus <= 2:
        tier = "Eco"
        idle_unload_sec = 120
        recommended_model = "u2netp"
    elif total_mb < 12500 and not cuda["available"]:
        tier = "Balanced"
        idle_unload_sec = 180
        recommended_model = "isnet-general-use"
    else:
        tier = "Pro"
        idle_unload_sec = 240
        recommended_model = "birefnet-general-lite" if cuda["available"] else "isnet-general-use"
    return {
        "tier": tier,
        "ram_budget_mb": get_ram_budget_mb(),
        "idle_unload_sec": idle_unload_sec,
        "recommended_model": recommended_model,
    }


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
    # Also check one directory deep (some release zips extract into a subfolder).
    if BIN_DIR.exists():
        for pat in (name, f"{name}.exe"):
            for c in BIN_DIR.glob(f"*/{pat}"):
                if c.is_file():
                    return str(c)
    found = shutil.which(name)
    return found


def is_valid_onnx_file(path: Path) -> bool:
    """Reject empty, truncated, or HTML-error files saved with an .onnx extension."""
    try:
        if not path.is_file():
            return False
        size = path.stat().st_size
        if size < 100 * 1024:  # smallest real model (u2netp) is ~4.5 MB
            return False
        with open(path, "rb") as f:
            head = f.read(64).lstrip()
        if head.startswith((b"<", b"{")):  # HTML/JSON error body instead of protobuf
            return False
        return True
    except OSError:
        return False


def list_installed_models() -> list[dict[str, Any]]:
    models: list[dict[str, Any]] = []
    if MODELS_DIR.exists():
        for p in sorted(MODELS_DIR.glob("*.onnx")):
            if not is_valid_onnx_file(p):
                continue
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
            if not is_valid_onnx_file(p):
                continue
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
    ram_total_mb, ram_avail_mb = get_system_memory_mb()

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
    frontend_built = (FRONTEND_DIST_DIR / "index.html").is_file()
    profile = get_hardware_profile()

    return {
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count() or 1,
        "ram_total_gb": round(ram_total_mb / 1024, 1),
        "ram_available_gb": round(ram_avail_mb / 1024, 1),
        "ram_budget_mb": profile["ram_budget_mb"],
        "profile": profile,
        "safe_onnx_threads": get_safe_onnx_threads(),
        "safe_max_side": get_safe_max_side(),
        "project_root": str(ROOT_DIR),
        "frontend_built": frontend_built,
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
