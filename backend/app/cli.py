from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Optional

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "2")
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

from app.config import TEMP_DIR, ensure_dirs, get_branding

# Guard Windows pythonw.exe (silent auto-startup) where stdout/stderr are None and crash Rich/Uvicorn.
if sys.stdout is None or sys.stderr is None:
    ensure_dirs()
    _log_fh = open(TEMP_DIR / "server.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_fh  # type: ignore[assignment]
    if sys.stderr is None:
        sys.stderr = _log_fh  # type: ignore[assignment]

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from app.core.autostart import (
    disable_autostart,
    enable_autostart,
    find_free_port,
    get_autostart_status,
    is_onlymage_running,
)
from app.core.hardware import get_system_doctor, set_low_process_priority
from app.core.win_guard import configure_rotating_log, trim_working_set
from app.storage.db import init_db, save_run

set_low_process_priority()
configure_rotating_log()

app = typer.Typer(help="OnlyMage by RORYROCKINLAND — Local AI Cutout, Anti-Checkerboard, Make HD & Vector Studio")
console = Console(no_color=not getattr(sys.stdout, "isatty", lambda: False)())


@app.command()
def doctor() -> None:
    """Check hardware, GPU, libraries, binaries, and installed models."""
    ensure_dirs()
    info = get_system_doctor()
    auto = get_autostart_status()
    prof = info.get("profile") or {}
    b = get_branding()
    console.print(f"\n[bold green]{b['appName']}[/bold green] v{b['version']} — by {b['author']} ({b['studio']}) [dim]MIT License[/dim]\n")
    t = Table(title="System Diagnostics")
    t.add_column("Component", style="cyan")
    t.add_column("Status / Value", style="white")
    t.add_row("OS / Arch", f"{info['os']} ({info['arch']})")
    t.add_row("Python", info["python"])
    t.add_row("CPU Cores", str(info["cpu_count"]))
    t.add_row("RAM (Total / Free)", f"{info.get('ram_total_gb', '?')} GB / {info.get('ram_available_gb', '?')} GB")
    t.add_row("Auto Profile / Worker Cap", f"{prof.get('tier', 'Balanced')} (max {prof.get('ram_budget_mb', '?')} MB/worker)")
    t.add_row("Safe Threads / Max Px", f"{info.get('safe_onnx_threads', '?')} threads / {info.get('safe_max_side', '?')} px")
    gpu = info["gpu"]
    t.add_row("NVIDIA GPU", f"{gpu['name']} ({gpu['memory']})" if gpu["available"] else "Tidak terdeteksi (CPU mode)")
    t.add_row("ONNX Provider", info["recommended_provider"])
    t.add_row("Free Disk", f"{info['disk_free_gb']} GB")
    t.add_row("Web UI (frontend/dist)", "Siap ✓" if info.get("frontend_built") else "Belum di-build (jalankan npm run build)")
    t.add_row("Auto-Startup", f"Aktif ({auto['mechanism']})" if auto["enabled"] else "Nonaktif")
    t.add_row("Installed Models", str(len(info["installed_models"])))
    t.add_row("Real-ESRGAN Vulkan", info["binaries"]["realesrgan_vulkan"] or "Belum dipasang (opsional)")
    t.add_row("Potrace", info["binaries"]["potrace"] or "Belum dipasang (pakai fallback OpenCV)")
    console.print(t)


def _open_browser_when_ready(host: str, port: int, url: str) -> None:
    check_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    for _ in range(60):
        try:
            with socket.create_connection((check_host, port), timeout=0.5):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.25)


@app.command()
def tray(
    host: str = "127.0.0.1",
    port: int = 8000,
    open_browser: bool = True,
    start_server: bool = True,
) -> None:
    """Launch lightweight OnlyMage System Tray (ON/OFF Server, Auto-Startup, Free RAM, Quit)."""
    from app.tray import run_tray

    raise typer.Exit(code=run_tray(host=host, port=port, open_browser=open_browser, start_server=start_server))


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8000,
    open_browser: bool = False,
    auto_port: bool = False,
    silent: bool = False,
) -> None:
    """Start OnlyMage Web UI & REST API server locally (low-RAM idle mode)."""
    ensure_dirs()
    init_db()
    trim_working_set()

    # Single-instance check: avoid duplicate servers if OnlyMage is already running on this port.
    if is_onlymage_running(host, port):
        url = f"http://{host}:{port}"
        if not silent:
            console.print(f"[green]OnlyMage sudah berjalan di {url}[/green]")
        if open_browser:
            webbrowser.open(url)
        return

    actual_port = find_free_port(host, port) if auto_port else port
    url = f"http://{host}:{actual_port}"
    if not silent:
        console.print(f"[bold green]OnlyMage[/bold green] berjalan di [link={url}]{url}[/link]")
    if open_browser:
        threading.Thread(target=_open_browser_when_ready, args=(host, actual_port, url), daemon=True).start()

    uvicorn.run(
        "app.main:app",
        host=host,
        port=actual_port,
        reload=False,
        log_level="warning" if silent else "info",
        access_log=not silent,
        use_colors=not silent,
    )


@app.command()
def autostart(
    enable: bool = typer.Option(False, "--enable", help="Aktifkan auto-startup saat komputer login"),
    disable: bool = typer.Option(False, "--disable", help="Nonaktifkan auto-startup"),
    status: bool = typer.Option(False, "--status", help="Lihat status auto-startup saat ini"),
    open_browser: bool = typer.Option(True, "--open-browser/--no-browser", help="Buka browser otomatis saat startup (default: aktif)"),
    port: int = typer.Option(8000, "--port", help="Port lokal OnlyMage"),
) -> None:
    """Manage per-user auto-startup (Windows HKCU Run / Linux .desktop / macOS LaunchAgent)."""
    if enable and disable:
        console.print("[red]Pilih salah satu: --enable atau --disable[/red]")
        raise typer.Exit(code=1)
    if enable:
        info = enable_autostart(open_browser=open_browser, port=port)
        console.print(f"[green]✓ Auto-startup AKTIF[/green] ({info['mechanism']})")
        console.print(f"  Target: {info['target']}")
        console.print(f"  Buka browser saat login: {'Ya' if info['open_browser_on_startup'] else 'Tidak (silent background)'}")
    elif disable:
        info = disable_autostart()
        console.print(f"[yellow]Auto-startup dinonaktifkan[/yellow] ({info['mechanism']})")
    else:
        info = get_autostart_status()
        state = "[green]AKTIF[/green]" if info["enabled"] else "[dim]Nonaktif[/dim]"
        console.print(f"Status Auto-Startup: {state} ({info['mechanism']})")
        if info["target"]:
            console.print(f"  Target: {info['target']}")


@app.command()
def mcp() -> None:
    """Start OnlyMage MCP Server in stdio mode (for Antigravity, Claude Desktop, Cursor)."""
    from app.mcp_server import run_stdio

    run_stdio()


@app.command()
def apply(
    image: Path = typer.Argument(..., exists=True, help="Path gambar input"),
    vectorize: bool = typer.Option(False, "--vectorize", "-v", help="Aktifkan Vectorize ke SVG"),
    make_hd: bool = typer.Option(False, "--hd", help="Aktifkan Make HD 2x"),
    sticker: bool = typer.Option(False, "--sticker", help="Tambah border stiker + cutline SVG"),
    formats: str = typer.Option("png", "--formats", "-f", help="Format pisah koma: png,svg,pdf,psd,webp"),
    recipe_file: Optional[Path] = typer.Option(None, "--recipe", help="Path file Recipe JSON"),
) -> None:
    """Process one local image directly from CLI."""
    from app.core.pipeline import default_recipe, run_pipeline

    ensure_dirs()
    init_db()
    rec = json.loads(recipe_file.read_text(encoding="utf-8")) if recipe_file else default_recipe()
    if vectorize:
        rec["vectorize"]["enabled"] = True
    if make_hd:
        rec["enhance"]["make_hd"] = True
    if sticker:
        rec["finishing"]["sticker_border"] = True
    rec["export"]["formats"] = [x.strip() for x in formats.split(",") if x.strip()]

    res = run_pipeline(image, rec, output_folder="_cli")
    save_run(res, input_rel_path=str(image))
    console.print(f"[green]✓ Selesai![/green] Skor QA: [bold]{res['qa']['score']}/100[/bold] | Durasi: {res['duration_ms']} ms")
    for out in res["outputs"]:
        console.print(f"  → {out['format'].upper()}: {out['path']} ({out['size_bytes']} bytes)")


if __name__ == "__main__":
    app()
