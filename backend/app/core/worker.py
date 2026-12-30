from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time
from typing import Any, Callable
import uuid

from app.config import ROOT_DIR, TEMP_DIR, ensure_dirs
from app.core.hardware import check_memory_preflight, get_ram_budget_mb
from app.core.win_guard import (
    assign_process_to_job,
    close_job_handle,
    create_memory_limited_job,
    trim_working_set,
)

_ACTIVE_LOCK = threading.Lock()
_WORKER_SERIAL_LOCK = threading.Lock()
_ACTIVE_PROCS: dict[str, tuple[subprocess.Popen[str], Any]] = {}


def cancel_job(job_id: str) -> bool:
    """Force-terminate an active isolated worker subprocess cleanly."""
    with _ACTIVE_LOCK:
        item = _ACTIVE_PROCS.pop(job_id, None)
    if not item:
        return False
    proc, job_handle = item
    try:
        proc.kill()
        proc.wait(timeout=3)
    except Exception:
        pass
    finally:
        close_job_handle(job_handle)
        trim_working_set()
    return True


def cancel_all_jobs() -> int:
    with _ACTIVE_LOCK:
        keys = list(_ACTIVE_PROCS.keys())
    return sum(1 for k in keys if cancel_job(k))


def run_pipeline_isolated(
    input_path: Path,
    recipe_input: dict[str, Any] | None = None,
    output_folder: str | None = None,
    progress_cb: Callable[[int, str], None] | None = None,
    job_id: str | None = None,
    timeout_sec: int = 150,
) -> dict[str, Any]:
    """
    Execute run_pipeline inside an isolated low-priority, memory-capped worker subprocess.
    When the subprocess exits, Windows reclaims 100% of NumPy/OpenCV/ONNX memory immediately.
    """
    if os.environ.get("ONLYMAGE_NO_WORKER") == "1":
        from app.core.pipeline import run_pipeline

        res = run_pipeline(input_path, recipe_input, output_folder, progress_cb)
        trim_working_set()
        return res

    ensure_dirs()
    jid = job_id or uuid.uuid4().hex[:10]
    req_file = TEMP_DIR / f"worker_req_{jid}.json"
    res_file = TEMP_DIR / f"worker_res_{jid}.json"

    payload = {
        "input_path": str(input_path),
        "recipe": recipe_input or {},
        "output_folder": output_folder or "_umum",
    }
    req_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    # Prefer python.exe (same interpreter) with CREATE_NO_WINDOW on Windows.
    py_exe = sys.executable
    if platform.system().lower() == "windows" and py_exe.lower().endswith("pythonw.exe"):
        cand = Path(py_exe).with_name("python.exe")
        if cand.is_file():
            py_exe = str(cand)

    env = dict(os.environ)
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env.setdefault(var, "2")
    env.setdefault("OMP_WAIT_POLICY", "PASSIVE")
    env["PYTHONIOENCODING"] = "utf-8"

    # Pre-flight memory guard: if Windows RAM is currently tight/critical, cap working resolution automatically.
    preflight = check_memory_preflight(recipe_input)
    if preflight.get("status") in ("tight", "critical"):
        trim_working_set()
        rec_cap = int(preflight.get("recommended_max_side") or 1600)
        cur_env_cap = int(env["ONLYMAGE_MAX_SIDE"]) if env.get("ONLYMAGE_MAX_SIDE", "").isdigit() else 99999
        env["ONLYMAGE_MAX_SIDE"] = str(min(cur_env_cap, rec_cap))

    creation_flags = 0
    if platform.system().lower() == "windows":
        # CREATE_NO_WINDOW (0x08000000) | BELOW_NORMAL_PRIORITY_CLASS (0x00004000)
        creation_flags = 0x08000000 | 0x00004000

    ram_budget_mb = get_ram_budget_mb()
    job_handle = create_memory_limited_job(ram_budget_mb)
    timed_out = threading.Event()
    cancelled = False

    _WORKER_SERIAL_LOCK.acquire()
    try:
        proc = subprocess.Popen(
            [py_exe, "-m", "app.core.worker_entry", str(req_file), str(res_file)],
            cwd=str(ROOT_DIR / "backend"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creation_flags,
        )
        assign_process_to_job(job_handle, proc)

        with _ACTIVE_LOCK:
            _ACTIVE_PROCS[jid] = (proc, job_handle)

        def _on_timeout() -> None:
            timed_out.set()
            try:
                proc.kill()
            except Exception:
                pass

        timer = threading.Timer(timeout_sec, _on_timeout)
        timer.daemon = True
        timer.start()

        last_err = ""
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    evt = json.loads(line)
                except json.JSONDecodeError:
                    continue
                etype = evt.get("type")
                if etype == "progress" and progress_cb:
                    progress_cb(int(evt.get("progress", 0)), str(evt.get("message", "")))
                elif etype == "error":
                    last_err = str(evt.get("error", "Worker error"))
            rc = proc.wait(timeout=10)
        finally:
            timer.cancel()

        with _ACTIVE_LOCK:
            still_present = _ACTIVE_PROCS.pop(jid, None) is not None
        if not still_present:
            cancelled = True

        if cancelled:
            raise RuntimeError("Proses dibatalkan oleh pengguna.")
        if timed_out.is_set():
            raise TimeoutError(f"Proses melewati batas waktu aman ({timeout_sec} detik) dan dihentikan agar komputer tidak hang.")
        if rc != 0 or not res_file.is_file():
            stderr_tail = ""
            try:
                if proc.stderr is not None:
                    stderr_tail = proc.stderr.read()[-400:].strip()
            except Exception:
                pass
            if last_err:
                raise RuntimeError(last_err)
            raise RuntimeError(f"Worker berhenti (kode {rc}). {stderr_tail or 'Kemungkinan melewati batas RAM aman.'}")

        return json.loads(res_file.read_text(encoding="utf-8"))
    finally:
        with _ACTIVE_LOCK:
            _ACTIVE_PROCS.pop(jid, None)
        close_job_handle(job_handle)
        req_file.unlink(missing_ok=True)
        res_file.unlink(missing_ok=True)
        trim_working_set()
        _WORKER_SERIAL_LOCK.release()
