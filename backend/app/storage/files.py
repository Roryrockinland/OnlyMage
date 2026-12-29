from __future__ import annotations

import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from app.config import INPUT_DIR, OUTPUT_DIR, TEMP_DIR, TRASH_DIR
from app.storage.db import add_trash_meta, list_trash_meta, pop_trash_meta, update_run_file_status

SCOPES: dict[str, Path] = {
    "input": INPUT_DIR,
    "output": OUTPUT_DIR,
    "trash": TRASH_DIR,
    "temp": TEMP_DIR,
}


def resolve_safe_path(scope: str, rel_path: str = "") -> Path:
    base = SCOPES.get(scope)
    if base is None:
        raise ValueError(f"Scope tidak valid: {scope}")
    base_res = base.resolve()
    clean = rel_path.replace("\\", "/").strip("/")
    target = (base_res / clean).resolve() if clean else base_res
    if target != base_res and base_res not in target.parents:
        raise ValueError("Akses path di luar workspace ditolak.")
    return target


def _dir_size(path: Path) -> int:
    total = 0
    if path.is_file():
        return path.stat().st_size
    for p in path.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
    return total


def list_directory(scope: str = "input", rel_path: str = "") -> dict[str, Any]:
    if scope == "trash" and not rel_path.strip("/"):
        items = []
        for meta in list_trash_meta():
            tp = TRASH_DIR / meta["trash_rel_path"]
            if not tp.exists():
                continue
            items.append(
                {
                    "name": meta["filename"],
                    "rel_path": meta["trash_rel_path"],
                    "origin_scope": meta["origin_scope"],
                    "origin_rel_path": meta["origin_rel_path"],
                    "is_dir": bool(meta["is_dir"]),
                    "size_bytes": meta["size_bytes"],
                    "modified_at": meta["deleted_at"],
                    "ext": "" if meta["is_dir"] else Path(meta["filename"]).suffix.lower().lstrip("."),
                }
            )
        return {"scope": "trash", "path": "", "items": items}

    target = resolve_safe_path(scope, rel_path)
    if not target.exists():
        return {"scope": scope, "path": rel_path, "items": []}

    base = SCOPES[scope].resolve()
    items: list[dict[str, Any]] = []
    for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), -p.stat().st_mtime)):
        if entry.name.startswith("."):
            continue
        is_dir = entry.is_dir()
        items.append(
            {
                "name": entry.name,
                "rel_path": entry.relative_to(base).as_posix(),
                "is_dir": is_dir,
                "size_bytes": _dir_size(entry) if not is_dir else 0,
                "file_count": sum(1 for _ in entry.rglob("*") if _.is_file()) if is_dir else 1,
                "modified_at": entry.stat().st_mtime,
                "ext": "" if is_dir else entry.suffix.lower().lstrip("."),
            }
        )
    return {
        "scope": scope,
        "path": target.relative_to(base).as_posix() if target != base else "",
        "items": items,
    }


def create_folder(scope: str, rel_path: str) -> dict[str, Any]:
    if scope not in ("input", "output"):
        raise ValueError("Hanya bisa membuat folder di input atau output.")
    target = resolve_safe_path(scope, rel_path)
    target.mkdir(parents=True, exist_ok=True)
    return {"created": True, "rel_path": target.relative_to(SCOPES[scope].resolve()).as_posix()}


def delete_paths(scope: str, rel_paths: list[str], mode: str = "trash") -> dict[str, Any]:
    """Delete files/folders safely (default: move to workspace/trash/; or permanent)."""
    deleted = 0
    errors: list[str] = []
    for rel in rel_paths:
        if not rel.strip():
            continue
        try:
            target = resolve_safe_path(scope, rel)
            if not target.exists() or target == SCOPES[scope].resolve():
                continue
            is_dir = target.is_dir()
            size = _dir_size(target)
            if mode == "trash" and scope in ("input", "output"):
                trash_name = f"{uuid.uuid4().hex[:8]}_{target.name}"
                dest = TRASH_DIR / trash_name
                shutil.move(str(target), str(dest))
                add_trash_meta(scope, rel, trash_name, target.name, is_dir, size)
                if scope == "output":
                    update_run_file_status(rel, "trashed")
            else:
                if is_dir:
                    shutil.rmtree(target)
                else:
                    target.unlink()
                if scope == "trash":
                    meta = pop_trash_meta(rel)
                    if meta and meta["origin_scope"] == "output":
                        update_run_file_status(meta["origin_rel_path"], "deleted")
                elif scope == "output":
                    update_run_file_status(rel, "deleted")
            deleted += 1
        except Exception as exc:
            errors.append(f"{rel}: {exc}")
    return {"deleted": deleted, "errors": errors, "mode": mode}


def restore_from_trash(trash_rel_paths: list[str]) -> dict[str, Any]:
    restored = 0
    errors: list[str] = []
    for trel in trash_rel_paths:
        meta = pop_trash_meta(trel)
        if not meta:
            errors.append(f"Metadata trash tidak ditemukan: {trel}")
            continue
        src = TRASH_DIR / trel
        if not src.exists():
            continue
        try:
            dest = resolve_safe_path(meta["origin_scope"], meta["origin_rel_path"])
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest = dest.parent / f"restored_{int(time.time())}_{dest.name}"
            shutil.move(str(src), str(dest))
            if meta["origin_scope"] == "output":
                update_run_file_status(meta["origin_rel_path"], "available")
            restored += 1
        except Exception as exc:
            errors.append(str(exc))
    return {"restored": restored, "errors": errors}


def empty_trash() -> int:
    count = 0
    for p in TRASH_DIR.iterdir():
        try:
            pop_trash_meta(p.name)
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            count += 1
        except Exception:
            pass
    return count


def clear_temp() -> int:
    freed = 0
    for p in TEMP_DIR.iterdir():
        try:
            sz = _dir_size(p)
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            freed += sz
        except Exception:
            pass
    return freed


def get_storage_stats() -> dict[str, Any]:
    def count_files(d: Path) -> tuple[int, int]:
        if not d.exists():
            return 0, 0
        files = [p for p in d.rglob("*") if p.is_file() and not p.name.startswith(".")]
        return len(files), sum(p.stat().st_size for p in files)

    in_c, in_b = count_files(INPUT_DIR)
    out_c, out_b = count_files(OUTPUT_DIR)
    tr_c, tr_b = count_files(TRASH_DIR)
    tm_c, tm_b = count_files(TEMP_DIR)
    return {
        "input_count": in_c,
        "input_bytes": in_b,
        "output_count": out_c,
        "output_bytes": out_b,
        "trash_count": tr_c,
        "trash_bytes": tr_b,
        "temp_bytes": tm_b,
        "total_bytes": in_b + out_b + tr_b + tm_b,
    }
