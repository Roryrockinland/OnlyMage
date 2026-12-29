from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP  # type: ignore[no-redef]
from PIL import Image

from app.config import OUTPUT_DIR, ensure_dirs
from app.core.exporter import atomic_write_bytes
from app.core.hardware import get_system_doctor
from app.core.inspect import inspect_image
from app.core.pipeline import default_recipe, run_pipeline
from app.core.recolor import recolor_svg
from app.storage.db import init_db, save_run

mcp = FastMCP("OnlyMage")


def _ensure_ready() -> None:
    ensure_dirs()
    init_db()


@mcp.tool()
def doctor() -> str:
    """Check local hardware (GPU/CUDA/CPU), installed libraries, binaries, and AI models."""
    _ensure_ready()
    return json.dumps(get_system_doctor(), indent=2)


@mcp.tool()
def inspect_local_image(image_path: str) -> str:
    """Inspect image dimensions, DPI, alpha channel, fake checkerboard detection, and recommended recipe."""
    _ensure_ready()
    p = Path(image_path)
    if not p.exists():
        return json.dumps({"error": f"File not found: {image_path}"})
    img = Image.open(p)
    return json.dumps(inspect_image(img, file_size_bytes=p.stat().st_size), indent=2)


@mcp.tool()
def remove_checkerboard_tool(image_path: str, tolerance: int = 24, remove_holes: bool = True, defringe: bool = True) -> str:
    """Remove baked-in fake transparent checkerboard grid (including O/A/B holes) cleanly without external API."""
    _ensure_ready()
    rec = default_recipe()
    rec["background"] = {
        **rec["background"],
        "anti_checkerboard": True,
        "checker_tolerance": tolerance,
        "remove_holes": remove_holes,
        "ai_cutout": False,
        "defringe": defringe,
    }
    res = run_pipeline(Path(image_path), rec, output_folder="_mcp")
    save_run(res, input_rel_path=str(image_path))
    return json.dumps({"qa": res["qa"], "outputs": res["outputs"], "details": res["details"]}, indent=2)


@mcp.tool()
def remove_background_tool(image_path: str, model: str = "auto", defringe: bool = True, auto_trim: bool = True) -> str:
    """Remove image background locally to transparent PNG using BiRefNet/BEN2/u2netp (MIT/Apache)."""
    _ensure_ready()
    rec = default_recipe()
    rec["background"]["model"] = model
    rec["background"]["defringe"] = defringe
    rec["finishing"]["auto_trim"] = auto_trim
    res = run_pipeline(Path(image_path), rec, output_folder="_mcp")
    save_run(res, input_rel_path=str(image_path))
    return json.dumps({"qa": res["qa"], "outputs": res["outputs"], "details": res["details"]}, indent=2)


@mcp.tool()
def upscale_image_hd(image_path: str, scale: int = 2, face_restore: bool = False) -> str:
    """Make image HD (2x/4x local upscale via Real-ESRGAN ncnn-vulkan or enhanced Lanczos fallback)."""
    _ensure_ready()
    rec = default_recipe()
    rec["background"]["anti_checkerboard"] = False
    rec["background"]["ai_cutout"] = False
    rec["enhance"] = {"auto_split": False, "make_hd": True, "upscale_engine": "auto", "scale": scale, "face_restore": face_restore}
    rec["finishing"]["auto_trim"] = False
    res = run_pipeline(Path(image_path), rec, output_folder="_mcp")
    save_run(res, input_rel_path=str(image_path))
    return json.dumps({"qa": res["qa"], "outputs": res["outputs"], "details": res["details"]}, indent=2)


@mcp.tool()
def vectorize_image_svg(image_path: str, preset: str = "logo_flat", engine: str = "vtracer", remove_bg_first: bool = True) -> str:
    """Vectorize raster image to crisp scalable SVG (vtracer color spline or potrace monochrome)."""
    _ensure_ready()
    rec = default_recipe()
    rec["background"]["ai_cutout"] = remove_bg_first
    rec["vectorize"] = {"enabled": True, "engine": engine, "preset": preset, "sharp_typography": True, "line_art": False, "despeckle_px": 8}
    rec["export"]["formats"] = ["png", "svg", "pdf"]
    res = run_pipeline(Path(image_path), rec, output_folder="_mcp")
    save_run(res, input_rel_path=str(image_path))
    return json.dumps({"qa": res["qa"], "outputs": res["outputs"], "details": res["details"]}, indent=2)


@mcp.tool()
def add_sticker_outline(image_path: str, width_px: int = 18, color_hex: str = "#FFFFFF", export_psd: bool = True) -> str:
    """Create die-cut white sticker border + magenta CUTLINE SVG layer (+ optional layered PSD)."""
    _ensure_ready()
    rec = default_recipe()
    rec["finishing"]["sticker_border"] = True
    rec["finishing"]["sticker_width_px"] = width_px
    rec["finishing"]["sticker_color"] = color_hex
    rec["finishing"]["sticker_cutline"] = True
    rec["export"]["formats"] = ["png", "svg", "pdf", "psd"] if export_psd else ["png", "svg", "pdf"]
    res = run_pipeline(Path(image_path), rec, output_folder="_mcp")
    save_run(res, input_rel_path=str(image_path))
    return json.dumps({"qa": res["qa"], "outputs": res["outputs"]}, indent=2)


@mcp.tool()
def recolor_svg_file(svg_path: str, color_map_json: str) -> str:
    """Replace hex colors inside an SVG file. color_map_json example: {\"#000000\": \"#00E65A\"}."""
    _ensure_ready()
    p = Path(svg_path)
    if not p.exists():
        return json.dumps({"error": f"SVG not found: {svg_path}"})
    cmap: dict[str, Any] = json.loads(color_map_json)
    updated = recolor_svg(p.read_text(encoding="utf-8"), {k: str(v) for k, v in cmap.items()})
    out = p.with_name(f"{p.stem}_recolored.svg")
    atomic_write_bytes(out, updated.encode("utf-8"))
    return json.dumps({"saved": str(out), "size_bytes": out.stat().st_size})


@mcp.tool()
def run_recipe_tool(image_path: str, recipe_json: str) -> str:
    """Run any full OnlyMage Recipe JSON (anti-checkerboard, cutout, Make HD, vectorize, sticker, PSD/SVG/PDF)."""
    _ensure_ready()
    recipe = json.loads(recipe_json)
    res = run_pipeline(Path(image_path), recipe, output_folder="_mcp")
    save_run(res, input_rel_path=str(image_path))
    return json.dumps({"qa": res["qa"], "steps": res["steps_applied"], "outputs": res["outputs"]}, indent=2)


@mcp.tool()
def batch_process_folder(folder_path: str, recipe_json: str = "{}") -> str:
    """Process all images inside a local folder using OnlyMage Recipe JSON."""
    _ensure_ready()
    folder = Path(folder_path)
    if not folder.is_dir():
        return json.dumps({"error": f"Folder not found: {folder_path}"})
    recipe = json.loads(recipe_json) if recipe_json.strip() else default_recipe()
    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
    processed = []
    for f in sorted(folder.iterdir()):
        if f.is_file() and f.suffix.lower() in exts:
            res = run_pipeline(f, recipe, output_folder=f"_mcp_batch_{folder.name}")
            save_run(res, input_rel_path=str(f))
            processed.append({"file": f.name, "qa_score": res["qa"]["score"], "output_dir": str(OUTPUT_DIR / res["output_rel_dir"])})
    return json.dumps({"count": len(processed), "items": processed}, indent=2)


def run_stdio() -> None:
    _ensure_ready()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run_stdio()
