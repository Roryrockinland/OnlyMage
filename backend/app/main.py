from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

# Set conservative math/OpenMP thread caps BEFORE numpy/cv2/onnxruntime initialize thread pools.
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "2")
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import JOB_PROGRESS, router as api_router
from app.config import FRONTEND_DIST_DIR, ensure_dirs, get_branding
from app.core.hardware import set_low_process_priority
from app.core.win_guard import trim_working_set
from app.core.worker import cancel_all_jobs
from app.storage.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    set_low_process_priority()
    ensure_dirs()
    init_db()
    trim_working_set()
    yield
    cancel_all_jobs()
    trim_working_set()


branding = get_branding()
app = FastAPI(
    title=f"{branding['appName']} API",
    description=branding.get("taglineId", ""),
    version=branding.get("version", "1.0.0"),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.websocket("/ws/jobs/{job_id}")
async def ws_job_progress(ws: WebSocket, job_id: str):
    await ws.accept()
    try:
        for _ in range(600):
            state = JOB_PROGRESS.get(job_id, {"progress": 0, "message": "Menunggu...", "status": "pending"})
            await ws.send_json(state)
            if state.get("status") in ("done", "error"):
                break
            await asyncio.sleep(0.25)
    except WebSocketDisconnect:
        pass


# Serve prebuilt React SPA when frontend/dist exists.
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("ws/"):
            return {"detail": "Not found"}
        target = (FRONTEND_DIST_DIR / full_path).resolve()
        if target.is_file() and FRONTEND_DIST_DIR.resolve() in target.parents:
            return FileResponse(str(target))
        index = FRONTEND_DIST_DIR / "index.html"
        if index.exists():
            return FileResponse(str(index))
        return {"app": branding["appName"], "status": "api_only", "docs": "/docs"}
else:

    @app.get("/")
    async def root():
        return {
            "app": branding["appName"],
            "author": f"{branding['author']} ({branding['studio']})",
            "license": branding["license"],
            "status": "running",
            "docs": "/docs",
        }
