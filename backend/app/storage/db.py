from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from app.config import VAULT_DB_PATH, ensure_dirs

_LOCK = threading.Lock()


def _connect(set_wal: bool = False) -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(str(VAULT_DB_PATH), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    if set_wal:
        conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    with _LOCK:
        conn = _connect(set_wal=True)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    input_name TEXT NOT NULL,
                    input_rel_path TEXT,
                    output_rel_dir TEXT,
                    thumb_before TEXT,
                    thumb_after TEXT,
                    heatmap_url TEXT,
                    steps_json TEXT,
                    recipe_json TEXT,
                    qa_score INTEGER DEFAULT 0,
                    qa_json TEXT,
                    outputs_json TEXT,
                    palette_json TEXT,
                    size_before INTEGER DEFAULT 0,
                    size_after INTEGER DEFAULT 0,
                    duration_ms INTEGER DEFAULT 0,
                    file_status TEXT DEFAULT 'available',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS presets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    category TEXT DEFAULT 'custom',
                    description TEXT DEFAULT '',
                    recipe_json TEXT NOT NULL,
                    is_builtin INTEGER DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    total INTEGER DEFAULT 0,
                    completed INTEGER DEFAULT 0,
                    progress INTEGER DEFAULT 0,
                    message TEXT DEFAULT '',
                    payload_json TEXT,
                    result_json TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS trash_meta (
                    id TEXT PRIMARY KEY,
                    origin_scope TEXT NOT NULL,
                    origin_rel_path TEXT NOT NULL,
                    trash_rel_path TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    is_dir INTEGER DEFAULT 0,
                    size_bytes INTEGER DEFAULT 0,
                    deleted_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            conn.commit()
            _seed_builtin_presets(conn)
        finally:
            conn.close()


def _seed_builtin_presets(conn: sqlite3.Connection) -> None:
    now = time.time()
    builtins = [
        (
            "builtin-auto",
            "Otomatis Pintar (1 Klik)",
            "general",
            "Hapus kotak-kotak palsu, AI cutout + defringe, trim otomatis.",
            {"mode": "auto", "background": {"anti_checkerboard": True, "ai_cutout": True, "defringe": True}, "finishing": {"auto_trim": True}},
        ),
        (
            "builtin-checkerboard",
            "Hapus Kotak-Kotak Palsu (Anti-Checkerboard)",
            "checkerboard",
            "Fokus bersihkan fake PNG checkerboard + lubang huruf O/A/B tanpa melubangi baju putih.",
            {"mode": "checkerboard", "background": {"anti_checkerboard": True, "remove_holes": True, "ai_cutout": False, "defringe": True}, "finishing": {"auto_trim": True}},
        ),
        (
            "builtin-logo-vector",
            "Logo HD → Vector SVG Rapi",
            "vector",
            "Un-JPEG, Make HD 2×, lalu Vectorize VTracer SVG + Sharp Typography.",
            {"mode": "logo", "pre_fix": {"un_jpeg": True}, "background": {"anti_checkerboard": True, "ai_cutout": False}, "enhance": {"make_hd": True, "scale": 2}, "vectorize": {"enabled": True, "engine": "vtracer", "preset": "logo_flat", "sharp_typography": True}, "export": {"formats": ["png", "svg", "pdf", "palette"]}},
        ),
        (
            "builtin-sticker-dtf",
            "Stiker DTF + Cutline & PSD",
            "print",
            "Border stiker putih, layer CUTLINE merah SVG, White Underbase + PSD multi-layer 300 DPI.",
            {"mode": "sticker_dtf", "background": {"anti_checkerboard": True, "ai_cutout": True, "defringe": True}, "finishing": {"auto_trim": True, "dpi": 300, "sticker_border": True, "sticker_cutline": True, "white_underbase": True}, "export": {"formats": ["png", "svg", "pdf", "psd"]}},
        ),
        (
            "builtin-signature",
            "Scan Tanda Tangan / Stempel Kertas",
            "document",
            "Ratakan bayangan kertas, buang latar kertas → PNG transparan + SVG tajam.",
            {"mode": "signature", "pre_fix": {"signature_mode": True}, "background": {"anti_checkerboard": False, "ai_cutout": False}, "vectorize": {"enabled": True, "engine": "potrace", "preset": "bw_sketch"}, "finishing": {"auto_trim": True, "dpi": 300}, "export": {"formats": ["png", "svg"]}},
        ),
        (
            "builtin-marketplace",
            "Foto Produk Marketplace (1:1 + Shadow)",
            "ecommerce",
            "Cutout rapi, Contact Shadow realistis, kanvas 1:1 siap Shopee/Tokopedia.",
            {"mode": "product", "background": {"ai_cutout": True, "defringe": True}, "finishing": {"auto_trim": True, "ratio": "1:1", "shadow": "contact", "dpi": 300}, "export": {"formats": ["png", "webp", "jpg"]}},
        ),
        (
            "builtin-neon-glow",
            "Neon / Glow Extract (Simpan Aura Cahaya)",
            "vfx",
            "Hapus latar hitam/gelap sambil mempertahankan pendaran neon semi-transparan + PSD 2 layer.",
            {"mode": "neon_glow", "background": {"anti_checkerboard": False, "ai_cutout": False, "neon_glow": True, "neon_cutoff": 18, "neon_gamma": 0.85, "neon_boost": 1.25}, "finishing": {"auto_trim": False}, "export": {"formats": ["png", "psd"]}},
        ),
        (
            "builtin-doc-scan",
            "Scan Dokumen (CamScanner Lokal)",
            "document",
            "Luruskan perspektif, hapus bayangan HP, kertas putih bersih & tajam siap A4 300 DPI.",
            {"mode": "doc_scan", "pre_fix": {"doc_scan": True, "doc_preset": "color_scan", "doc_paper": "A4"}, "background": {"anti_checkerboard": False, "ai_cutout": False}, "finishing": {"auto_trim": False, "dpi": 300}, "export": {"formats": ["png", "pdf"]}},
        ),
        (
            "builtin-pas-foto-merah",
            "Pas Foto Merah 3×4 + Lembar 4R",
            "photo_id",
            "Cutout rambut rapi, ganti latar Merah Pas Foto resmi, susun lembar 4R siap cetak + <200KB.",
            {"mode": "pas_foto", "background": {"anti_checkerboard": False, "ai_cutout": True, "defringe": True}, "finishing": {"auto_trim": True, "bg_replace": "#DB1514", "auto_layout": True, "layout_template": "pas_foto_3x4_4r", "dpi": 300}, "export": {"formats": ["png", "jpg", "pdf", "psd"], "target_kb": 0}},
        ),
    ]
    for pid, name, cat, desc, recipe in builtins:
        conn.execute(
            """
            INSERT OR IGNORE INTO presets (id, name, category, description, recipe_json, is_builtin, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (pid, name, cat, desc, json.dumps(recipe), now, now),
        )
    conn.commit()


def save_run(run: dict[str, Any], input_rel_path: str = "") -> None:
    now = time.time()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (
                    id, input_name, input_rel_path, output_rel_dir,
                    thumb_before, thumb_after, heatmap_url,
                    steps_json, recipe_json, qa_score, qa_json,
                    outputs_json, palette_json, size_before, size_after,
                    duration_ms, file_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'available', ?, ?)
                """,
                (
                    run["run_id"],
                    run["input_name"],
                    input_rel_path,
                    run["output_rel_dir"],
                    run["thumb_before"],
                    run["thumb_after"],
                    run.get("heatmap_url", ""),
                    json.dumps(run.get("steps_applied", [])),
                    json.dumps(run.get("recipe", {})),
                    int(run.get("qa", {}).get("score", 0)),
                    json.dumps(run.get("qa", {})),
                    json.dumps(run.get("outputs", [])),
                    json.dumps(run.get("palette", [])),
                    int(run.get("size_before", 0)),
                    int(run.get("size_after", 0)),
                    int(run.get("duration_ms", 0)),
                    now,
                    now,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _row_to_run(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "input_name": row["input_name"],
        "input_rel_path": row["input_rel_path"],
        "output_rel_dir": row["output_rel_dir"],
        "thumb_before": row["thumb_before"],
        "thumb_after": row["thumb_after"],
        "heatmap_url": row["heatmap_url"],
        "steps_applied": json.loads(row["steps_json"] or "[]"),
        "recipe": json.loads(row["recipe_json"] or "{}"),
        "qa_score": row["qa_score"],
        "qa": json.loads(row["qa_json"] or "{}"),
        "outputs": json.loads(row["outputs_json"] or "[]"),
        "palette": json.loads(row["palette_json"] or "[]"),
        "size_before": row["size_before"],
        "size_after": row["size_after"],
        "duration_ms": row["duration_ms"],
        "file_status": row["file_status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_runs(search: str = "", limit: int = 200) -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            if search.strip():
                q = f"%{search.strip()}%"
                rows = conn.execute(
                    "SELECT * FROM runs WHERE input_name LIKE ? OR steps_json LIKE ? ORDER BY created_at DESC LIMIT ?",
                    (q, q, limit),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [_row_to_run(r) for r in rows]
        finally:
            conn.close()


def delete_runs(run_ids: list[str]) -> int:
    if not run_ids:
        return 0
    with _LOCK:
        conn = _connect()
        try:
            ph = ",".join("?" for _ in run_ids)
            cur = conn.execute(f"DELETE FROM runs WHERE id IN ({ph})", run_ids)
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()


def update_run_file_status(rel_prefix: str, status: str) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE runs SET file_status = ?, updated_at = ? WHERE output_rel_dir LIKE ?",
                (status, time.time(), f"{rel_prefix}%"),
            )
            conn.commit()
        finally:
            conn.close()


def list_presets() -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT * FROM presets ORDER BY is_builtin DESC, created_at DESC").fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "category": r["category"],
                    "description": r["description"],
                    "recipe": json.loads(r["recipe_json"]),
                    "is_builtin": bool(r["is_builtin"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            conn.close()


def save_preset(name: str, recipe: dict[str, Any], category: str = "custom", description: str = "") -> dict[str, Any]:
    pid = f"preset-{uuid.uuid4().hex[:8]}"
    now = time.time()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO presets (id, name, category, description, recipe_json, is_builtin, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                (pid, name.strip(), category, description, json.dumps(recipe), now, now),
            )
            conn.commit()
        finally:
            conn.close()
    return {"id": pid, "name": name.strip(), "category": category, "description": description, "recipe": recipe, "is_builtin": False, "created_at": now}


def delete_preset(preset_id: str) -> bool:
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM presets WHERE id = ? AND is_builtin = 0", (preset_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def upsert_job(job_id: str, kind: str, status: str, total: int = 1, completed: int = 0, progress: int = 0, message: str = "", payload: Any = None, result: Any = None) -> None:
    now = time.time()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO jobs (id, kind, status, total, completed, progress, message, payload_json, result_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    total=excluded.total,
                    completed=excluded.completed,
                    progress=excluded.progress,
                    message=excluded.message,
                    result_json=excluded.result_json,
                    updated_at=excluded.updated_at
                """,
                (
                    job_id,
                    kind,
                    status,
                    total,
                    completed,
                    progress,
                    message,
                    json.dumps(payload or {}),
                    json.dumps(result or {}),
                    now,
                    now,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def list_interrupted_jobs() -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT * FROM jobs WHERE status IN ('running', 'interrupted') ORDER BY updated_at DESC").fetchall()
            return [
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "status": r["status"],
                    "total": r["total"],
                    "completed": r["completed"],
                    "progress": r["progress"],
                    "message": r["message"],
                    "payload": json.loads(r["payload_json"] or "{}"),
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]
        finally:
            conn.close()


def add_trash_meta(origin_scope: str, origin_rel_path: str, trash_rel_path: str, filename: str, is_dir: bool, size_bytes: int) -> str:
    tid = uuid.uuid4().hex[:10]
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO trash_meta (id, origin_scope, origin_rel_path, trash_rel_path, filename, is_dir, size_bytes, deleted_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (tid, origin_scope, origin_rel_path, trash_rel_path, filename, 1 if is_dir else 0, size_bytes, time.time()),
            )
            conn.commit()
        finally:
            conn.close()
    return tid


def list_trash_meta() -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT * FROM trash_meta ORDER BY deleted_at DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def pop_trash_meta(trash_rel_path: str) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM trash_meta WHERE trash_rel_path = ?", (trash_rel_path,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM trash_meta WHERE id = ?", (row["id"],))
            conn.commit()
            return dict(row)
        finally:
            conn.close()


def export_vault_backup() -> dict[str, Any]:
    return {
        "exported_at": time.time(),
        "runs": list_runs(limit=10000),
        "presets": [p for p in list_presets() if not p["is_builtin"]],
    }


def import_vault_backup(data: dict[str, Any]) -> dict[str, int]:
    runs_added = 0
    presets_added = 0
    with _LOCK:
        conn = _connect()
        try:
            for r in data.get("runs", []):
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO runs (
                        id, input_name, input_rel_path, output_rel_dir,
                        thumb_before, thumb_after, heatmap_url,
                        steps_json, recipe_json, qa_score, qa_json,
                        outputs_json, palette_json, size_before, size_after,
                        duration_ms, file_status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        r["id"],
                        r["input_name"],
                        r.get("input_rel_path", ""),
                        r.get("output_rel_dir", ""),
                        r.get("thumb_before", ""),
                        r.get("thumb_after", ""),
                        r.get("heatmap_url", ""),
                        json.dumps(r.get("steps_applied", [])),
                        json.dumps(r.get("recipe", {})),
                        int(r.get("qa_score", 0)),
                        json.dumps(r.get("qa", {})),
                        json.dumps(r.get("outputs", [])),
                        json.dumps(r.get("palette", [])),
                        int(r.get("size_before", 0)),
                        int(r.get("size_after", 0)),
                        int(r.get("duration_ms", 0)),
                        r.get("file_status", "available"),
                        float(r.get("created_at", time.time())),
                        float(r.get("updated_at", time.time())),
                    ),
                )
                runs_added += cur.rowcount
            for p in data.get("presets", []):
                cur = conn.execute(
                    "INSERT OR IGNORE INTO presets (id, name, category, description, recipe_json, is_builtin, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                    (p["id"], p["name"], p.get("category", "custom"), p.get("description", ""), json.dumps(p.get("recipe", {})), float(p.get("created_at", time.time())), time.time()),
                )
                presets_added += cur.rowcount
            conn.commit()
        finally:
            conn.close()
    return {"runs_added": runs_added, "presets_added": presets_added}


def clear_history_all() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute("DELETE FROM runs")
            conn.execute("DELETE FROM jobs")
            conn.commit()
        finally:
            conn.close()
