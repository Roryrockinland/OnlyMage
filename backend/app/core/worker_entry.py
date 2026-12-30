"""Isolated subprocess entry point for running a single OnlyMage image pipeline safely."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "2")
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

from app.core.win_guard import set_low_priority


def _emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> int:
    set_low_priority(idle_mode=False)
    if len(sys.argv) < 3:
        _emit({"type": "error", "error": "Missing worker arguments."})
        return 2

    req_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    try:
        req = json.loads(req_path.read_text(encoding="utf-8"))
        from app.core.pipeline import run_pipeline

        def progress_cb(pct: int, msg: str) -> None:
            _emit({"type": "progress", "progress": int(pct), "message": str(msg)})

        result = run_pipeline(
            input_path=Path(req["input_path"]),
            recipe_input=req.get("recipe") or {},
            output_folder=req.get("output_folder") or "_umum",
            progress_cb=progress_cb,
        )
        out_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        _emit({"type": "done"})
        return 0
    except MemoryError:
        _emit({"type": "error", "error": "Batas RAM aman tercapai saat memproses gambar. Coba perkecil gambar atau pilih model ringan (u2netp/silueta)."})
        return 3
    except Exception as exc:
        _emit({"type": "error", "error": str(exc)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
