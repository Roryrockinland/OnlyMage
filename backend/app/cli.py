from __future__ import annotations

import json
import webbrowser
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from app.config import ensure_dirs, get_branding
from app.core.hardware import get_system_doctor
from app.core.pipeline import default_recipe, run_pipeline
from app.storage.db import init_db, save_run

app = typer.Typer(help="OnlyMage by RORYROCKINLAND — Local AI Cutout, Anti-Checkerboard, Make HD & Vector Studio")
console = Console()


@app.command()
def doctor() -> None:
    """Check hardware, GPU, libraries, binaries, and installed models."""
    ensure_dirs()
    info = get_system_doctor()
    b = get_branding()
    console.print(f"\n[bold green]{b['appName']}[/bold green] v{b['version']} — by {b['author']} ({b['studio']}) [dim]MIT License[/dim]\n")
    t = Table(title="System Diagnostics")
    t.add_column("Component", style="cyan")
    t.add_column("Status / Value", style="white")
    t.add_row("OS / Arch", f"{info['os']} ({info['arch']})")
    t.add_row("Python", info["python"])
    t.add_row("CPU Cores", str(info["cpu_count"]))
    gpu = info["gpu"]
    t.add_row("NVIDIA GPU", f"{gpu['name']} ({gpu['memory']})" if gpu["available"] else "Tidak terdeteksi (CPU mode)")
    t.add_row("ONNX Provider", info["recommended_provider"])
    t.add_row("Free Disk", f"{info['disk_free_gb']} GB")
    t.add_row("Installed Models", str(len(info["installed_models"])))
    t.add_row("Real-ESRGAN Vulkan", info["binaries"]["realesrgan_vulkan"] or "Belum dipasang (opsional)")
    t.add_row("Potrace", info["binaries"]["potrace"] or "Belum dipasang (pakai fallback OpenCV)")
    console.print(t)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000, open_browser: bool = False) -> None:
    """Start OnlyMage Web UI & REST API server locally."""
    ensure_dirs()
    init_db()
    url = f"http://{host}:{port}"
    console.print(f"[bold green]OnlyMage[/bold green] berjalan di [link={url}]{url}[/link]")
    if open_browser:
        webbrowser.open(url)
    uvicorn.run("app.main:app", host=host, port=port, reload=False)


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
