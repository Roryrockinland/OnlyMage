from __future__ import annotations

import ctypes
import gc
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import platform
import subprocess
import threading
import time
from typing import Any

from app.config import TEMP_DIR, ensure_dirs

MUTEX_NAME = r"Local\OnlyMage_SingleInstance_v1"
RUNTIME_INFO_PATH = TEMP_DIR / "runtime.json"
SERVER_LOG_PATH = TEMP_DIR / "server.log"

_MUTEX_HANDLE: Any = None
_FLOCK_FH: Any = None
_JOB_LOCK = threading.Lock()


def configure_rotating_log(max_bytes: int = 2 * 1024 * 1024, backup_count: int = 2) -> logging.Logger:
    """Attach a bounded rotating file handler so auto-startup logs never eat disk space."""
    ensure_dirs()
    logger = logging.getLogger("onlymage")
    logger.setLevel(logging.INFO)
    if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        try:
            handler = RotatingFileHandler(
                str(SERVER_LOG_PATH),
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
            fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
            handler.setFormatter(fmt)
            logger.addHandler(handler)
        except OSError:
            pass
    return logger


def set_low_priority(idle_mode: bool = False) -> None:
    """Lower CPU (and I/O where supported) priority so Windows UI & Task Manager never freeze."""
    system = platform.system().lower()
    try:
        if system == "windows":
            k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            handle = k32.GetCurrentProcess()
            # IDLE_PRIORITY_CLASS = 0x40, BELOW_NORMAL_PRIORITY_CLASS = 0x4000
            prio = 0x00000040 if idle_mode else 0x00004000
            k32.SetPriorityClass(handle, prio)
        elif hasattr(os, "nice"):
            os.nice(10 if idle_mode else 5)
    except Exception:
        pass


def trim_working_set() -> None:
    """Collect Python garbage and ask Windows to trim inactive physical RAM pages immediately."""
    gc.collect()
    if platform.system().lower() == "windows":
        try:
            k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            handle = k32.GetCurrentProcess()
            # EmptyWorkingSet equivalent via SetProcessWorkingSetSize(-1, -1)
            k32.SetProcessWorkingSetSize(handle, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
        except Exception:
            pass


def acquire_single_instance_lock() -> bool:
    """Return True if this process owns the single-instance lock, False if another instance is running."""
    global _MUTEX_HANDLE, _FLOCK_FH
    system = platform.system().lower()
    if system == "windows":
        try:
            k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            ERROR_ALREADY_EXISTS = 183
            handle = k32.CreateMutexW(None, False, MUTEX_NAME)
            if not handle:
                return True  # Fail open rather than blocking launch
            if k32.GetLastError() == ERROR_ALREADY_EXISTS:
                k32.CloseHandle(handle)
                return False
            _MUTEX_HANDLE = handle
            return True
        except Exception:
            return True

    try:
        import fcntl

        ensure_dirs()
        fh = open(TEMP_DIR / "onlymage.lock", "w", encoding="utf-8")
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fh.write(str(os.getpid()))
            fh.flush()
            _FLOCK_FH = fh
            return True
        except BlockingIOError:
            fh.close()
            return False
    except Exception:
        return True


def release_single_instance_lock() -> None:
    global _MUTEX_HANDLE, _FLOCK_FH
    if platform.system().lower() == "windows" and _MUTEX_HANDLE is not None:
        try:
            ctypes.windll.kernel32.CloseHandle(_MUTEX_HANDLE)  # type: ignore[attr-defined]
        except Exception:
            pass
        _MUTEX_HANDLE = None
    if _FLOCK_FH is not None:
        try:
            _FLOCK_FH.close()
        except Exception:
            pass
        _FLOCK_FH = None


def write_runtime_info(port: int, server_on: bool = True, host: str = "127.0.0.1") -> None:
    ensure_dirs()
    payload = {
        "pid": os.getpid(),
        "host": host,
        "port": int(port),
        "url": f"http://{host}:{int(port)}",
        "server_on": bool(server_on),
        "updated_at": time.time(),
    }
    tmp = RUNTIME_INFO_PATH.with_suffix(".json.tmp")
    try:
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp, RUNTIME_INFO_PATH)
    except OSError:
        tmp.unlink(missing_ok=True)


def read_runtime_info() -> dict[str, Any] | None:
    try:
        if RUNTIME_INFO_PATH.is_file():
            return json.loads(RUNTIME_INFO_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def clear_runtime_info() -> None:
    try:
        RUNTIME_INFO_PATH.unlink(missing_ok=True)
    except OSError:
        pass


def create_memory_limited_job(max_memory_mb: int) -> Any:
    """
    Create a Windows Job Object enforcing a hard process memory cap and KILL_ON_JOB_CLOSE.
    Returns handle on Windows or None on POSIX.
    """
    if platform.system().lower() != "windows":
        return None
    try:
        from ctypes import wintypes

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong),
            ]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None

        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
        # JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x0100
        # JOB_OBJECT_LIMIT_JOB_MEMORY = 0x0200
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        limit_bytes = int(max(512, max_memory_mb)) * 1024 * 1024
        info.BasicLimitInformation.LimitFlags = 0x2000 | 0x0100 | 0x0200
        info.ProcessMemoryLimit = limit_bytes
        info.JobMemoryLimit = limit_bytes
        # JobObjectExtendedLimitInformation = 9
        ok = k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
        if not ok:
            k32.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def assign_process_to_job(job_handle: Any, proc: subprocess.Popen[Any]) -> bool:
    if platform.system().lower() != "windows" or job_handle is None:
        return False
    try:
        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        return bool(k32.AssignProcessToJobObject(job_handle, int(proc._handle)))  # type: ignore[attr-defined]
    except Exception:
        return False


def close_job_handle(job_handle: Any) -> None:
    if platform.system().lower() != "windows" or job_handle is None:
        return
    with _JOB_LOCK:
        try:
            ctypes.windll.kernel32.CloseHandle(job_handle)  # type: ignore[attr-defined]
        except Exception:
            pass
