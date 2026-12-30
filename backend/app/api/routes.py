from __future__ import annotations

import asyncio
import csv
import io
import json
import mimetypes
import platform
import re
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from PIL import Image, ImageOps

from app.config import INPUT_DIR, MODELS_DIR, OUTPUT_DIR, TEMP_DIR, TRASH_DIR, get_branding
from app.core.ai_bridge import check_ollama_status
from app.core.autostart import disable_autostart, enable_autostart, get_autostart_status
import numpy as np
from app.core.bg_remove import clear_all_caches, clear_session_cache
from app.core.smart_select import encode_mask_png_b64, get_smart_select_status, run_smart_select, unload_smart_select_cache
from app.core.exporter import atomic_write_bytes, create_zip_from_files
from app.core.hardware import check_memory_preflight, get_system_doctor, is_valid_onnx_file, list_installed_models
from app.core.inspect import inspect_image
from app.core.models_catalog import MODEL_CATALOG, get_model_entry
from app.core.pipeline import default_recipe, run_gang_sheet_job, run_pipeline
from app.core.recolor import recolor_svg
from app.core.win_guard import trim_working_set
from app.core.worker import cancel_all_jobs, cancel_job, run_pipeline_isolated
from app.storage.db import (
    clear_history_all,
    delete_preset,
    delete_runs,
    export_vault_backup,
    import_vault_backup,
    list_interrupted_jobs,
    list_presets,
    list_runs,
    save_preset,
    save_run,
    upsert_job,
)
from app.storage.files import (
    clear_temp,
    create_folder,
    delete_paths,
    empty_trash,
    get_storage_stats,
    list_directory,
    resolve_safe_path,
    restore_from_trash,
)

router = APIRouter(prefix="/api")

# Active WebSocket progress registry (simple in-memory dictionary for localhost)
JOB_PROGRESS: dict[str, dict[str, Any]] = {}
# Serialize heavy image jobs so double-clicks or parallel requests never double peak RAM & freeze Windows.
_PIPELINE_LOCK = asyncio.Lock()
MAX_UPLOAD_BYTES = 30 * 1024 * 1024  # 30 MB per image


def _sanitize_filename(name: str) -> str:
    base = Path(name).name
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(base).stem).strip("_") or "image"
    ext = Path(base).suffix.lower() or ".png"
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif", ".gif"):
        ext = ".png"
    return f"{stem}{ext}"


@router.get("/health")
async def api_health() -> dict[str, Any]:
    return {"status": "ok", "app": "OnlyMage"}


@router.get("/branding")
async def api_branding() -> dict[str, Any]:
    return get_branding()


@router.get("/stats")
async def api_stats() -> dict[str, Any]:
    storage = get_storage_stats()
    runs = list_runs(limit=1000)
    interrupted = list_interrupted_jobs()
    return {
        "storage": storage,
        "history_count": len(runs),
        "interrupted_jobs": interrupted,
    }


@router.get("/doctor")
async def api_doctor() -> dict[str, Any]:
    doc = get_system_doctor()
    doc["ollama"] = await check_ollama_status()
    doc["autostart"] = get_autostart_status()
    return doc


@router.post("/models/unload")
async def api_unload_models() -> dict[str, Any]:
    cancelled = cancel_all_jobs()
    clear_all_caches()
    unload_smart_select_cache()
    trim_working_set()
    return {"unloaded": True, "cancelled_workers": cancelled}


@router.get("/memory/preflight")
async def api_memory_preflight() -> dict[str, Any]:
    return check_memory_preflight()


@router.get("/jobs/{job_id}/status")
async def api_job_status(job_id: str) -> dict[str, Any]:
    info = JOB_PROGRESS.get(job_id)
    if not info:
        return {"job_id": job_id, "progress": 0, "message": "", "status": "unknown", "elapsed_ms": 0}
    started = float(info.get("started_at") or time.time())
    elapsed_ms = max(0, int(round((time.time() - started) * 1000)))
    return {
        "job_id": job_id,
        "progress": int(info.get("progress", 0)),
        "message": str(info.get("message", "")),
        "status": str(info.get("status", "running")),
        "elapsed_ms": elapsed_ms,
        "memory_status": str(info.get("memory_status", "safe")),
    }


@router.post("/jobs/{job_id}/cancel")
async def api_cancel_job(job_id: str) -> dict[str, Any]:
    ok = cancel_job(job_id)
    if ok:
        prev = JOB_PROGRESS.get(job_id) or {}
        JOB_PROGRESS[job_id] = {**prev, "progress": 0, "message": "Dibatalkan pengguna.", "status": "cancelled"}
    return {"cancelled": ok, "job_id": job_id}


class AutostartRequest(BaseModel):
    enabled: bool
    open_browser: bool = True
    port: int = 8000


@router.get("/autostart")
async def api_get_autostart() -> dict[str, Any]:
    return get_autostart_status()


@router.post("/autostart")
async def api_set_autostart(req: AutostartRequest) -> dict[str, Any]:
    try:
        if req.enabled:
            return enable_autostart(open_browser=req.open_browser, port=req.port)
        return disable_autostart()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal mengubah auto-startup: {exc}")


@router.get("/recipe/default")
async def api_default_recipe() -> dict[str, Any]:
    return default_recipe()


@router.post("/upload")
async def api_upload(
    files: list[UploadFile] = File(...),
    folder: str = Form("_umum"),
) -> dict[str, Any]:
    clean_folder = re.sub(r"[^A-Za-z0-9/_-]+", "_", folder).strip("/") or "_umum"
    dest_dir = resolve_safe_path("input", clean_folder)
    dest_dir.mkdir(parents=True, exist_ok=True)

    saved: list[dict[str, Any]] = []
    for f in files:
        safe = _sanitize_filename(f.filename or "upload.png")
        dest = dest_dir / safe
        if dest.exists():
            dest = dest_dir / f"{Path(safe).stem}_{uuid.uuid4().hex[:4]}{Path(safe).suffix}"
        data = await f.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File {safe} terlalu besar (> 30 MB). Perkecil dulu agar komputer tidak hang.",
            )
        atomic_write_bytes(dest, data)
        rel = dest.relative_to(INPUT_DIR).as_posix()
        saved.append({"filename": dest.name, "rel_path": rel, "size_bytes": len(data)})
    return {"uploaded": saved, "folder": clean_folder}


@router.post("/inspect")
async def api_inspect(rel_path: str = Form(...), scope: str = Form("input")) -> dict[str, Any]:
    try:
        path = resolve_safe_path(scope, rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File tidak ditemukan.")
    with Image.open(path) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        return inspect_image(img, file_size_bytes=path.stat().st_size)


class ApplyRequest(BaseModel):
    scope: str = "input"
    rel_path: str
    recipe: dict[str, Any] = Field(default_factory=dict)
    output_folder: str = "_umum"
    job_id: str | None = None


@router.post("/apply")
async def api_apply(req: ApplyRequest) -> dict[str, Any]:
    try:
        input_path = resolve_safe_path(req.scope, req.rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not input_path.exists() or not input_path.is_file():
        raise HTTPException(status_code=404, detail="File input tidak ditemukan.")

    job_id = re.sub(r"[^A-Za-z0-9_-]+", "", req.job_id or "")[:24] or uuid.uuid4().hex[:10]
    started_ts = time.time()
    pf_mem = check_memory_preflight(req.recipe)
    mem_status = str(pf_mem.get("status", "safe"))
    JOB_PROGRESS[job_id] = {
        "progress": 2,
        "message": "Memeriksa memori & menunggu giliran aman...",
        "status": "running",
        "started_at": started_ts,
        "memory_status": mem_status,
    }
    upsert_job(job_id, "apply", "running", total=1, completed=0, progress=2, message="Memulai...", payload={"rel_path": req.rel_path})

    def cb(pct: int, msg: str) -> None:
        JOB_PROGRESS[job_id] = {
            "progress": pct,
            "message": msg,
            "status": "running",
            "started_at": started_ts,
            "memory_status": mem_status,
        }

    try:
        async with _PIPELINE_LOCK:
            result = await asyncio.to_thread(
                run_pipeline_isolated,
                input_path,
                req.recipe,
                req.output_folder,
                cb,
                job_id,
            )
        save_run(result, input_rel_path=req.rel_path)
        JOB_PROGRESS[job_id] = {"progress": 100, "message": "Selesai!", "status": "done"}
        upsert_job(job_id, "apply", "done", total=1, completed=1, progress=100, message="Selesai!", result={"run_id": result["run_id"]})
        result["job_id"] = job_id
        return result
    except Exception as exc:
        JOB_PROGRESS[job_id] = {"progress": 0, "message": str(exc), "status": "error"}
        upsert_job(job_id, "apply", "error", total=1, completed=0, progress=0, message=str(exc))
        raise HTTPException(status_code=500, detail=f"Gagal memproses gambar: {exc}")


class MultiPageLayoutRequest(BaseModel):
    scope: str = "input"
    rel_paths: list[str]
    template: str = "ktp_a4"
    dpi: int = 300
    doc_scan: bool = False
    doc_preset: str = "color_scan"
    cut_guides: bool = True


@router.post("/layout/multipage")
async def api_multipage_layout(req: MultiPageLayoutRequest) -> dict[str, Any]:
    """Arrange multiple photos/KTP front-back/documents onto a printable sheet + multi-page PDF."""
    if not req.rel_paths:
        raise HTTPException(status_code=400, detail="Pilih minimal 1 gambar.")
    import numpy as np
    from app.core.document import auto_layout_sheet, scan_document
    from app.core.exporter import save_multipage_pdf_bytes, save_png_bytes

    imgs = []
    for rel in req.rel_paths:
        p = resolve_safe_path(req.scope, rel)
        if not p.exists():
            continue
        arr = np.array(Image.open(p).convert("RGBA"))
        if req.doc_scan:
            arr, _ = scan_document(arr, preset=req.doc_preset, dpi=req.dpi)
        imgs.append(arr)
    if not imgs:
        raise HTTPException(status_code=404, detail="Tidak ada gambar valid ditemukan.")

    run_id = uuid.uuid4().hex[:8]
    out_dir = OUTPUT_DIR / "_layout" / f"{req.template}_{run_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = []

    if req.template == "multipage_pdf":
        pdf_p = out_dir / f"onlymage_dokumen_{req.dpi}dpi.pdf"
        atomic_write_bytes(pdf_p, save_multipage_pdf_bytes(imgs, dpi=req.dpi))
        outputs.append({"format": "pdf", "filename": pdf_p.name, "rel_path": pdf_p.relative_to(OUTPUT_DIR).as_posix(), "size_bytes": pdf_p.stat().st_size})
    else:
        sheet = auto_layout_sheet(imgs, template=req.template, dpi=req.dpi, cut_guides=req.cut_guides)
        png_p = out_dir / f"onlymage_{req.template}_{req.dpi}dpi.png"
        pdf_p = out_dir / f"onlymage_{req.template}_{req.dpi}dpi.pdf"
        atomic_write_bytes(png_p, save_png_bytes(sheet, dpi=req.dpi))
        atomic_write_bytes(pdf_p, save_multipage_pdf_bytes([sheet], dpi=req.dpi))
        outputs.append({"format": "png", "filename": png_p.name, "rel_path": png_p.relative_to(OUTPUT_DIR).as_posix(), "size_bytes": png_p.stat().st_size})
        outputs.append({"format": "pdf", "filename": pdf_p.name, "rel_path": pdf_p.relative_to(OUTPUT_DIR).as_posix(), "size_bytes": pdf_p.stat().st_size})

    return {"run_id": run_id, "template": req.template, "count": len(imgs), "outputs": outputs}


class BatchRequest(BaseModel):
    rel_paths: list[str]
    recipe: dict[str, Any] = Field(default_factory=dict)
    output_folder: str = "_batch"
    gang_sheet: bool = False
    paper: str = "A3"


@router.post("/batch")
async def api_batch(req: BatchRequest) -> dict[str, Any]:
    if not req.rel_paths:
        raise HTTPException(status_code=400, detail="Tidak ada file dipilih.")

    job_id = uuid.uuid4().hex[:10]
    total = len(req.rel_paths)
    upsert_job(job_id, "batch", "running", total=total, completed=0, progress=0, message="Memulai batch...", payload=req.model_dump())

    results: list[dict[str, Any]] = []
    cutout_paths: list[Path] = []
    errors: list[str] = []

    async with _PIPELINE_LOCK:
        for idx, rel in enumerate(req.rel_paths, start=1):
            try:
                in_p = resolve_safe_path("input", rel)
                if not in_p.exists():
                    errors.append(f"{rel}: tidak ditemukan")
                    continue
                res = await asyncio.to_thread(run_pipeline, in_p, req.recipe, req.output_folder, None)
                save_run(res, input_rel_path=rel)
                results.append(res)
                if res["outputs"]:
                    cutout_paths.append(Path(res["outputs"][0]["path"]))
            except Exception as exc:
                errors.append(f"{rel}: {exc}")
            pct = int(round((idx / total) * 100))
            upsert_job(job_id, "batch", "running", total=total, completed=idx, progress=pct, message=f"{idx}/{total} selesai")

        gang_info = None
        if req.gang_sheet and cutout_paths:
            dpi = int(req.recipe.get("finishing", {}).get("dpi", 300) or 300)
            gang_info = await asyncio.to_thread(run_gang_sheet_job, cutout_paths, req.paper, dpi)

    upsert_job(job_id, "batch", "done", total=total, completed=len(results), progress=100, message="Batch selesai!", result={"count": len(results)})
    return {"job_id": job_id, "processed": len(results), "results": results, "gang_sheet": gang_info, "errors": errors}


class ArenaRequest(BaseModel):
    scope: str = "input"
    rel_path: str
    models: list[str] = Field(default_factory=lambda: ["u2netp", "birefnet-general-lite"])


@router.post("/arena")
async def api_arena(req: ArenaRequest) -> dict[str, Any]:
    """Compare distinct installed cutout configurations side-by-side without piling models in RAM."""
    try:
        input_path = resolve_safe_path(req.scope, req.rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not input_path.exists():
        raise HTTPException(status_code=404, detail="File tidak ditemukan.")

    installed_ids = {m["id"] for m in list_installed_models()}
    run_list: list[str] = []
    for mid in req.models[:4]:
        if mid == "anti_checkerboard":
            run_list.append(mid)
        elif mid in installed_ids:
            run_list.append(mid)
    # Always allow at least 1 fallback card if no AI model is installed yet.
    if not any(m != "anti_checkerboard" for m in run_list):
        run_list.append("auto")

    cards: list[dict[str, Any]] = []
    async with _PIPELINE_LOCK:
        for mid in run_list:
            rec = default_recipe()
            if mid == "anti_checkerboard":
                rec["background"]["anti_checkerboard"] = True
                rec["background"]["ai_cutout"] = False
            else:
                rec["background"]["anti_checkerboard"] = False
                rec["background"]["ai_cutout"] = True
                rec["background"]["model"] = mid
            res = await asyncio.to_thread(run_pipeline, input_path, rec, "_arena", None)
            clear_session_cache()
            cards.append(
                {
                    "label": mid,
                    "run_id": res["run_id"],
                    "thumb_after": res["thumb_after"],
                    "preview_rel_path": res["outputs"][0]["rel_path"] if res["outputs"] else "",
                    "qa_score": res["qa"]["score"],
                    "duration_ms": res["duration_ms"],
                    "engine_used": res["details"].get("bg_remove", {}).get("engine_used", mid),
                }
            )
    return {"cards": cards}


class RecolorSvgRequest(BaseModel):
    rel_path: str
    color_map: dict[str, str]


@router.post("/vector/recolor")
async def api_recolor_svg(req: RecolorSvgRequest) -> dict[str, Any]:
    path = resolve_safe_path("output", req.rel_path)
    if not path.exists() or path.suffix.lower() != ".svg":
        raise HTTPException(status_code=404, detail="File SVG tidak ditemukan.")
    svg_text = path.read_text(encoding="utf-8")
    updated = recolor_svg(svg_text, req.color_map)
    out_path = path.with_name(f"{path.stem}_recolored.svg")
    atomic_write_bytes(out_path, updated.encode("utf-8"))
    return {
        "rel_path": out_path.relative_to(OUTPUT_DIR).as_posix(),
        "filename": out_path.name,
        "svg": updated,
    }


@router.get("/files")
async def api_list_files(scope: str = Query("input"), path: str = Query("")) -> dict[str, Any]:
    try:
        return list_directory(scope=scope, rel_path=path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class FolderCreateRequest(BaseModel):
    scope: str = "input"
    path: str


@router.post("/files/folder")
async def api_create_folder(req: FolderCreateRequest) -> dict[str, Any]:
    try:
        return create_folder(req.scope, req.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class DeleteFilesRequest(BaseModel):
    scope: str = "input"
    rel_paths: list[str]
    mode: str = "trash"  # trash | permanent


@router.post("/files/delete")
async def api_delete_files(req: DeleteFilesRequest) -> dict[str, Any]:
    try:
        return delete_paths(req.scope, req.rel_paths, mode=req.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class RestoreRequest(BaseModel):
    trash_rel_paths: list[str]


@router.post("/files/restore")
async def api_restore_files(req: RestoreRequest) -> dict[str, Any]:
    return restore_from_trash(req.trash_rel_paths)


class RevealFileRequest(BaseModel):
    scope: str = "output"
    rel_path: str = ""


@router.post("/files/reveal")
async def api_reveal_file(req: RevealFileRequest) -> dict[str, Any]:
    """Open the file/folder location in the OS file manager (Windows Explorer / Finder / xdg-open)."""
    try:
        target = resolve_safe_path(req.scope, req.rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not target.exists():
        raise HTTPException(status_code=404, detail="File atau folder tidak ditemukan.")

    system = platform.system().lower()
    try:
        if system == "windows":
            if target.is_dir():
                subprocess.Popen(["explorer", str(target)])
            else:
                subprocess.Popen(["explorer", "/select,", str(target)])
        elif system == "darwin":
            if target.is_dir():
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["open", "-R", str(target)])
        else:
            open_target = target if target.is_dir() else target.parent
            subprocess.Popen(["xdg-open", str(open_target)])
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal membuka Explorer: {exc}")

    return {"opened": True, "path": str(target)}


@router.post("/trash/empty")
async def api_empty_trash() -> dict[str, Any]:
    return {"deleted": empty_trash()}


@router.post("/temp/clear")
async def api_clear_temp() -> dict[str, Any]:
    return {"freed_bytes": clear_temp()}


@router.post("/panic-clean")
async def api_panic_clean() -> dict[str, Any]:
    """Wipe temp, trash, and history entries on demand for strict privacy."""
    freed = clear_temp()
    trashed = empty_trash()
    clear_history_all()
    return {"freed_temp_bytes": freed, "trash_deleted": trashed, "history_cleared": True}


@router.get("/file/raw")
async def api_raw_file(scope: str = Query("output"), path: str = Query(...), download: bool = Query(False)):
    try:
        fp = resolve_safe_path(scope, path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not fp.exists() or not fp.is_file():
        raise HTTPException(status_code=404, detail="File tidak ditemukan.")
    mime, _ = mimetypes.guess_type(str(fp))
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{fp.name}"'
    return FileResponse(str(fp), media_type=mime or "application/octet-stream", headers=headers)


@router.get("/temp/{filename}")
async def api_temp_file(filename: str):
    fp = resolve_safe_path("temp", Path(filename).name)
    if not fp.exists():
        raise HTTPException(status_code=404, detail="Thumbnail tidak ditemukan.")
    return FileResponse(str(fp))


class ExportZipRequest(BaseModel):
    scope: str = "output"
    rel_paths: list[str]
    zip_name: str = "onlymage_export.zip"


@router.post("/export/zip")
async def api_export_zip(req: ExportZipRequest):
    file_pairs: list[tuple[str, Path]] = []
    for rel in req.rel_paths:
        p = resolve_safe_path(req.scope, rel)
        if p.is_file():
            file_pairs.append((p.name, p))
        elif p.is_dir():
            for child in p.rglob("*"):
                if child.is_file():
                    file_pairs.append((child.relative_to(p.parent).as_posix(), child))
    if not file_pairs:
        raise HTTPException(status_code=400, detail="Tidak ada file untuk dikemas ZIP.")
    data = create_zip_from_files(file_pairs)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{Path(req.zip_name).name}"'},
    )


@router.get("/history")
async def api_list_history(q: str = Query(""), limit: int = Query(200)) -> dict[str, Any]:
    return {"items": list_runs(search=q, limit=limit)}


class DeleteHistoryRequest(BaseModel):
    ids: list[str]


@router.post("/history/delete")
async def api_delete_history(req: DeleteHistoryRequest) -> dict[str, Any]:
    return {"deleted": delete_runs(req.ids)}


@router.get("/history/export")
async def api_export_history(fmt: str = Query("json")):
    runs = list_runs(limit=10000)
    if fmt == "csv":
        sbuf = io.StringIO()
        writer = csv.writer(sbuf)
        writer.writerow(["id", "input_name", "output_rel_dir", "qa_score", "steps", "size_before", "size_after", "duration_ms", "file_status", "created_at"])
        for r in runs:
            writer.writerow([r["id"], r["input_name"], r["output_rel_dir"], r["qa_score"], "|".join(r["steps_applied"]), r["size_before"], r["size_after"], r["duration_ms"], r["file_status"], r["created_at"]])
        return Response(
            content=sbuf.getvalue().encode("utf-8"),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="onlymage_history.csv"'},
        )
    backup = export_vault_backup()
    return Response(
        content=json.dumps(backup, indent=2).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="onlymage_vault_backup.json"'},
    )


@router.post("/history/import")
async def api_import_history(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="File backup JSON tidak valid.")
    return import_vault_backup(data)


@router.get("/presets")
async def api_list_presets() -> dict[str, Any]:
    return {"items": list_presets()}


class SavePresetRequest(BaseModel):
    name: str
    category: str = "custom"
    description: str = ""
    recipe: dict[str, Any]


@router.post("/presets")
async def api_save_preset(req: SavePresetRequest) -> dict[str, Any]:
    if not req.name.strip():
        raise HTTPException(status_code=400, detail="Nama preset wajib diisi.")
    return save_preset(req.name, req.recipe, category=req.category, description=req.description)


@router.delete("/presets/{preset_id}")
async def api_delete_preset(preset_id: str) -> dict[str, Any]:
    ok = delete_preset(preset_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Preset kustom tidak ditemukan.")
    return {"deleted": True}


@router.get("/models")
async def api_models() -> dict[str, Any]:
    installed = {m["id"]: m for m in list_installed_models()}
    catalog = []
    for entry in MODEL_CATALOG:
        m = dict(entry)
        m["installed"] = entry["id"] in installed
        m["local_size_mb"] = installed[entry["id"]]["size_mb"] if entry["id"] in installed else 0
        catalog.append(m)
    custom = [v for k, v in installed.items() if v["custom"]]
    pro_ids = {"isnet-general-use", "birefnet-general-lite", "birefnet-general", "ben2-base", "bria-rmbg-2.0"}
    has_pro_model = any(mid in installed for mid in pro_ids) or bool(custom)
    return {"catalog": catalog, "custom": custom, "has_pro_model": has_pro_model}


@router.post("/touchup/save")
async def api_touchup_save(
    rel_path: str = Form(...),
    scope: str = Form("output"),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    """Save a Magic Wand / Eraser / Restore Brush edited PNG back into the output folder atomically."""
    try:
        dest = resolve_safe_path(scope, rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not dest.parent.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Ukuran gambar terlalu besar (> 30 MB).")
    # Validate valid PNG bytes before overwriting.
    try:
        with Image.open(io.BytesIO(data)) as check_img:
            rgba = check_img.convert("RGBA")
            w, h = rgba.size
    except Exception:
        raise HTTPException(status_code=400, detail="Data PNG hasil touch-up tidak valid.")
    atomic_write_bytes(dest, data)
    return {"saved": True, "rel_path": rel_path, "size_bytes": len(data), "width": w, "height": h}


class SmartSelectPoint(BaseModel):
    x: float
    y: float
    label: int = 1  # 1 = foreground (+), 0 = background (-)


class SmartSelectRequest(BaseModel):
    rel_path: str
    scope: str = "output"
    points: list[SmartSelectPoint]


@router.get("/touchup/smart-select/status")
async def api_smart_select_status() -> dict[str, Any]:
    return get_smart_select_status()


@router.post("/touchup/smart-select")
async def api_smart_select(req: SmartSelectRequest) -> dict[str, Any]:
    if not req.points:
        raise HTTPException(status_code=400, detail="Minimal 1 titik klik diperlukan untuk Smart Select.")
    try:
        src_path = resolve_safe_path(req.scope, req.rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not src_path.is_file():
        raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")
    try:
        with Image.open(src_path) as im:
            rgba = np.array(im.convert("RGBA"))
    except Exception:
        raise HTTPException(status_code=400, detail="Gagal membaca file gambar untuk Smart Select.")
    pts = [{"x": pt.x, "y": pt.y, "label": pt.label} for pt in req.points]
    mask, info = run_smart_select(rgba, pts)
    return {
        "mask_data_url": encode_mask_png_b64(mask),
        "width": int(mask.shape[1]),
        "height": int(mask.shape[0]),
        **info,
    }


class DownloadModelRequest(BaseModel):
    model_id: str


@router.post("/models/download")
async def api_download_model(req: DownloadModelRequest) -> dict[str, Any]:
    entry = get_model_entry(req.model_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Model tidak ditemukan di katalog.")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    dest = MODELS_DIR / entry["filename"]
    tmp = dest.with_suffix(".onnx.tmp")
    try:
        timeout = httpx.Timeout(connect=15.0, read=60.0, write=30.0, pool=15.0)
        async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
            async with client.stream("GET", entry["url"]) as r:
                r.raise_for_status()
                with open(tmp, "wb") as f:
                    async for chunk in r.aiter_bytes(chunk_size=1024 * 256):
                        f.write(chunk)
        if not is_valid_onnx_file(tmp):
            raise RuntimeError("File model yang diunduh tidak valid atau terpotong.")
        tmp.replace(dest)
    except Exception as exc:
        if tmp.exists():
            tmp.unlink()
        raise HTTPException(status_code=500, detail=f"Gagal download model: {exc}")
    return {"downloaded": True, "model_id": req.model_id, "path": str(dest), "size_mb": round(dest.stat().st_size / (1024 * 1024), 2)}


@router.delete("/models/{model_id}")
async def api_delete_model(model_id: str) -> dict[str, Any]:
    entry = get_model_entry(model_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Model tidak ditemukan.")
    dest = MODELS_DIR / entry["filename"]
    clear_session_cache(dest)
    if dest.exists():
        dest.unlink()
        return {"deleted": True}
    return {"deleted": False}


class VectorPreviewRequest(BaseModel):
    rel_path: str
    scope: str = "output"
    engine: str = "vtracer"
    preset: str = "logo_flat"
    hierarchical: str = "stacked"
    curve_mode: str = "spline"
    n_colors: int | None = 8
    color_precision: int | None = 6
    layer_difference: int | None = 24
    corner_threshold: int | None = 55
    length_threshold: float | None = 4.0
    splice_threshold: int | None = 45
    despeckle_px: int = 8
    sharp_typography: bool = True
    edge_snap: bool = True
    geometric_snap: bool = True
    supersample_2x: bool = True
    group_by_color: bool = True
    seam_seal: bool = False
    tight_crop: bool = False
    line_art: bool = False
    optimize: bool = True


@router.post("/vector/preview")
async def api_vector_preview(req: VectorPreviewRequest) -> dict[str, Any]:
    """Fast, memory-capped interactive Vector Playground preview (inspired by vectorizer-playground)."""
    from app.core.vectorize import vectorize_image

    try:
        src_path = resolve_safe_path(req.scope, req.rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not src_path.is_file():
        raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")

    t0 = time.perf_counter()
    try:
        with Image.open(src_path) as im:
            rgba = np.array(ImageOps.exif_transpose(im).convert("RGBA"))
    except Exception:
        raise HTTPException(status_code=400, detail="Gagal membaca gambar untuk Vector Playground.")

    def _run() -> tuple[str, dict[str, Any]]:
        return vectorize_image(
            rgba,
            engine=req.engine,
            preset=req.preset,
            sharp_typography=req.sharp_typography,
            line_art_mode=req.line_art,
            despeckle_px=req.despeckle_px,
            optimize=req.optimize,
            hierarchical=req.hierarchical,
            pre_clean=True,
            upscale_small=True,
            edge_snap=req.edge_snap,
            n_colors=req.n_colors,
            color_precision=req.color_precision,
            layer_difference=req.layer_difference,
            corner_threshold=req.corner_threshold,
            length_threshold=req.length_threshold,
            splice_threshold=req.splice_threshold,
            curve_mode=req.curve_mode,
            max_work_side=1280,
            geometric_snap=req.geometric_snap,
            supersample_2x=req.supersample_2x,
            group_by_color=req.group_by_color,
            seam_seal=req.seam_seal,
            tight_crop=req.tight_crop,
        )

    async with _PIPELINE_LOCK:
        svg_text, info = await asyncio.to_thread(_run)
    trim_working_set()
    duration_ms = int(round((time.perf_counter() - t0) * 1000))
    return {"svg": svg_text, "duration_ms": duration_ms, **info}


class VectorSaveRequest(BaseModel):
    rel_path: str
    scope: str = "output"
    svg: str


@router.post("/vector/save")
async def api_vector_save(req: VectorSaveRequest) -> dict[str, Any]:
    """Save a live-tuned Vector Playground SVG atomically alongside the output image."""
    if not req.svg or "<svg" not in req.svg.lower():
        raise HTTPException(status_code=400, detail="Konten SVG tidak valid.")
    try:
        src_path = resolve_safe_path(req.scope, req.rel_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if req.scope == "output":
        dest = src_path.with_name(f"{src_path.stem}_playground.svg")
    else:
        out_dir = OUTPUT_DIR / "_vector_playground"
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"{src_path.stem}_vector.svg"
    data = req.svg.encode("utf-8")
    atomic_write_bytes(dest, data)
    rel = dest.relative_to(OUTPUT_DIR).as_posix()
    return {"saved": True, "filename": dest.name, "rel_path": rel, "size_bytes": len(data)}
