from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.config import OUTPUT_DIR, TEMP_DIR
from app.core.bg_remove import defringe_edges, remove_background, remove_chroma_key, remove_solid_color_unmix
from app.core.checkerboard import remove_checkerboard
from app.core.document import auto_layout_sheet, scan_document
from app.core.hardware import get_safe_max_side, get_safe_onnx_threads
from app.core.exporter import (
    atomic_write_bytes,
    atomic_write_text,
    save_before_after_gif,
    save_dxf_bytes,
    save_ico_bytes,
    save_jpg_bytes,
    save_multipage_pdf_bytes,
    save_palette_card_png,
    save_palette_json_bytes,
    save_pdf_bytes,
    save_png_bytes,
    save_psd_bytes,
    save_tiff_bytes,
    save_webp_bytes,
)
from app.core.finishing import (
    add_security_watermark,
    add_watermark,
    apply_censor_boxes,
    apply_halftone,
    apply_shadow,
    auto_trim,
    build_sticker_border,
    build_white_underbase,
    pack_gang_sheet,
    replace_background,
    replace_background_gradient,
    resize_aspect_canvas,
    spot_color_separation,
)
from app.core.inspect import inspect_image
from app.core.neon import clean_corner_icons, extract_neon_glow, inpaint_corner_patch
from app.core.prefix import extract_signature_paper, moire_clean, perspective_deskew, un_jpeg_clean
from app.core.qa import evaluate_qa
from app.core.recolor import extract_palette, extract_svg_colors
from app.core.split import split_multiple_objects
from app.core.upscale import upscale_image
from app.core.vectorize import vectorize_image


def default_recipe() -> dict[str, Any]:
    return {
        "recipe_name": "Default Cutout",
        "mode": "auto",
        "pre_fix": {
            "deskew": False,
            "un_jpeg": False,
            "moire_clean": False,
            "signature_mode": False,
            "corner_clean": False,
            "corner_target": "bottom-left",
            "doc_scan": False,
            "doc_preset": "color_scan",
            "doc_paper": "original",
            "doc_contrast": 1.25,
        },
        "background": {
            "anti_checkerboard": True,
            "checker_tolerance": 24,
            "remove_holes": True,
            "checker_colors": [],
            "ai_cutout": True,
            "model": "auto",
            "alpha_matting": True,
            "alpha_floor": 12,
            "alpha_ceil": 242,
            "edge_choke_px": 0.0,
            "unwhite": True,
            "defringe": True,
            "white_remove_mode": "off",
            "white_color": "#FFFFFF",
            "white_tolerance": 28,
            "white_softness": 22,
            "neon_glow": False,
            "neon_cutoff": 18,
            "neon_gamma": 0.85,
            "neon_boost": 1.25,
            "chroma_key": False,
            "chroma_colors": [],
            "chroma_tolerance": 48,
        },
        "enhance": {
            "auto_split": False,
            "make_hd": False,
            "upscale_engine": "auto",
            "scale": 2,
            "face_restore": False,
        },
        "vectorize": {
            "enabled": False,
            "engine": "vtracer",
            "preset": "logo_flat",
            "hierarchical": "stacked",
            "sharp_typography": True,
            "pre_clean": True,
            "upscale_small": True,
            "line_art": False,
            "despeckle_px": 8,
        },
        "finishing": {
            "auto_trim": True,
            "margin_px": 12,
            "ratio": "original",
            "dpi": 300,
            "bg_replace": "",
            "sticker_border": False,
            "sticker_width_px": 18,
            "sticker_color": "#FFFFFF",
            "sticker_cutline": True,
            "white_underbase": False,
            "underbase_choke_px": 2,
            "halftone": False,
            "halftone_dpi": 300,
            "halftone_dot_size": 8,
            "shadow": "",
            "spot_separation": False,
            "bg_gradient": False,
            "bg_gradient_bottom": "#063A87",
            "auto_layout": False,
            "layout_template": "pas_foto_3x4_4r",
            "layout_cut_guides": True,
            "watermark": "",
            "security_watermark": "",
            "censor_enabled": False,
            "censor_mode": "blur",
            "censor_strength": 25,
            "censor_boxes": [],
            "exif_scrub": True,
        },
        "export": {
            "formats": ["png"],
            "cmyk": False,
            "target_kb": 0,
        },
    }


def _merge_dict(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge_dict(out[k], v)
        else:
            out[k] = v
    return out


def _make_thumb_bytes(rgba: np.ndarray, max_side: int = 240) -> bytes:
    img = Image.fromarray(rgba, mode="RGBA")
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    import io

    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=82)
    return buf.getvalue()


def run_pipeline(
    input_path: Path,
    recipe_input: dict[str, Any] | None = None,
    output_folder: str | None = None,
    progress_cb: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """
    Execute the complete OnlyMage non-destructive pipeline on a local image file.
    Writes outputs atomically into workspace/output/<folder>/<stem>/ and returns full metadata.
    """
    t0 = time.perf_counter()
    recipe = _merge_dict(default_recipe(), recipe_input or {})

    def report(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb(pct, msg)

    report(5, "Membaca & menganalisis gambar...")
    cv2.setNumThreads(get_safe_onnx_threads())
    with Image.open(input_path) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        inspect_info = inspect_image(img, file_size_bytes=input_path.stat().st_size)
        orig_rgba = np.array(img.convert("RGBA"))

    # Guard against gigantic camera photos (e.g. 6000x4000 / 24MP+) hanging low-RAM machines.
    safe_max_side = get_safe_max_side(for_upscale=False)
    oh, ow = orig_rgba.shape[:2]
    resized_for_ram = False
    if max(oh, ow) > safe_max_side:
        sc = safe_max_side / max(oh, ow)
        nw, nh = max(1, int(round(ow * sc))), max(1, int(round(oh * sc)))
        orig_rgba = cv2.resize(orig_rgba, (nw, nh), interpolation=cv2.INTER_AREA)
        resized_for_ram = True

    work = orig_rgba.copy()
    steps_applied: list[str] = []
    details: dict[str, Any] = {}
    if resized_for_ram:
        details["resized_for_ram"] = {"from": [int(ow), int(oh)], "to": [int(work.shape[1]), int(work.shape[0])], "limit": safe_max_side}
    psd_layers: list[tuple[str, np.ndarray, bool]] = [("Original (Backup)", orig_rgba, False)]

    pf = recipe["pre_fix"]
    bg = recipe["background"]
    en = recipe["enhance"]
    vec = recipe["vectorize"]
    fin = recipe["finishing"]
    exp = recipe["export"]

    # Step 1: Pre-Fix
    if pf.get("deskew"):
        report(12, "Meluruskan perspektif foto...")
        work, ok = perspective_deskew(work)
        if ok:
            steps_applied.append("Deskew")
    if pf.get("un_jpeg"):
        report(16, "Membersihkan kompresi JPEG & noise...")
        work = un_jpeg_clean(work, strength=1)
        steps_applied.append("Un-JPEG")
    if pf.get("moire_clean"):
        report(20, "Mengurangi garis moiré...")
        work = moire_clean(work)
        steps_applied.append("Anti-Moiré")
    if pf.get("signature_mode"):
        report(24, "Mengekstrak tanda tangan / stempel dari kertas...")
        work = extract_signature_paper(work)
        steps_applied.append("Signature")
    if pf.get("doc_scan"):
        report(28, "Merapikan foto dokumen seperti scanner...")
        work, scan_info = scan_document(
            work,
            preset=str(pf.get("doc_preset", "color_scan")),
            contrast=float(pf.get("doc_contrast", 1.25)),
            paper=str(pf.get("doc_paper", "original")),
            dpi=int(fin.get("dpi", 300) or 300),
            auto_deskew=True,
        )
        details["doc_scan"] = scan_info
        steps_applied.append(f"DocScan:{pf.get('doc_preset', 'color_scan')}")

    # Step 2: Background Removal
    neon_layers: tuple[np.ndarray, np.ndarray] | None = None
    if bg.get("neon_glow"):
        report(35, "Mengekstrak cahaya & splash neon (Unscreen/Unmultiply)...")
        work, neon_core, neon_aura, neon_info = extract_neon_glow(
            work,
            cutoff=int(bg.get("neon_cutoff", 18)),
            gamma=float(bg.get("neon_gamma", 0.85)),
            boost=float(bg.get("neon_boost", 1.25)),
            corner_clean=bool(pf.get("corner_clean", False)),
        )
        neon_layers = (neon_core, neon_aura)
        details["neon_glow"] = neon_info
        steps_applied.append("NeonGlow")
    elif pf.get("corner_clean"):
        report(30, "Membersihkan ikon sudut dengan inpaint lokal...")
        work = inpaint_corner_patch(work, corner=str(pf.get("corner_target", "bottom-left")))
        steps_applied.append("CornerClean")

    checker_cleaned = False
    if bg.get("anti_checkerboard") and not bg.get("neon_glow") and not pf.get("doc_scan"):
        report(32, "Mendeteksi & menghapus kotak-kotak palsu...")
        force_ck = recipe.get("mode") == "checkerboard" or bool(bg.get("checker_colors"))
        pre_ck = None if (pf.get("deskew") or pf.get("un_jpeg") or pf.get("moire_clean") or pf.get("signature_mode") or pf.get("corner_clean")) else inspect_info.get("detection", {}).get("fake_checkerboard")
        work, ck_info = remove_checkerboard(
            work,
            tolerance=float(bg.get("checker_tolerance", 24)),
            remove_holes=bool(bg.get("remove_holes", True)),
            defringe=bool(bg.get("defringe", True)),
            custom_colors=bg.get("checker_colors") or None,
            force=force_ck,
            precomputed_info=pre_ck,
        )
        details["checkerboard"] = ck_info
        if ck_info.get("applied") and ck_info.get("removed_ratio", 0) > 0.01:
            steps_applied.append("Anti-Checkerboard")
            ck_conf = float(ck_info.get("confidence") or 0.0)
            checker_cleaned = bool(
                ck_info.get("detected")
                and ck_conf >= 0.78
                and float(ck_info.get("removed_ratio", 0)) > 0.05
            )

    if bg.get("chroma_key") and not bg.get("neon_glow"):
        report(40, "Menghapus Chroma Key / multi-warna...")
        work, ch_info = remove_chroma_key(
            work,
            colors=bg.get("chroma_colors") or None,
            tolerance=float(bg.get("chroma_tolerance", 48)),
            spill_suppress=True,
        )
        details["chroma_key"] = ch_info
        steps_applied.append("ChromaKey")

    skip_ai_after_checker = checker_cleaned and recipe.get("mode", "auto") == "auto"
    if bg.get("ai_cutout") and not bg.get("neon_glow") and not pf.get("doc_scan") and not skip_ai_after_checker:
        report(50, "Menjalankan AI Cutout Remove Background...")
        st_in = input_path.stat()
        cache_key = None if (pf.get("deskew") or pf.get("un_jpeg") or pf.get("moire_clean") or pf.get("signature_mode") or pf.get("corner_clean") or checker_cleaned) else f"{input_path.resolve()}|{st_in.st_mtime}|{st_in.st_size}"
        work, bg_info = remove_background(
            work,
            model_id=str(bg.get("model", "auto")),
            defringe=bool(bg.get("defringe", True)),
            alpha_matting=bool(bg.get("alpha_matting", True)),
            alpha_floor=int(bg.get("alpha_floor", 12)),
            alpha_ceil=int(bg.get("alpha_ceil", 242)),
            edge_choke_px=0.0 if str(bg.get("white_remove_mode", "off") or "off").strip().lower() in ("outer_and_gaps", "all") else float(bg.get("edge_choke_px", 0.0)),
            unwhite=bool(bg.get("unwhite", True)),
            cache_key=cache_key,
            tta_flip=bool(bg.get("tta_flip", False)),
            subject_type=str(bg.get("subject_type", "auto")),
            roi_zoom=bool(bg.get("roi_zoom", True)),
            vector_clean=bool(vec.get("enabled") or ("svg" in [str(x).lower() for x in exp.get("formats", [])])),
        )
        details["bg_remove"] = bg_info
        steps_applied.append(f"Cutout:{bg_info['engine_used']}")
    elif bg.get("defringe") and not skip_ai_after_checker:
        work = defringe_edges(work, strength=0.6)

    # Smart Solid-BG / White Unmixing (Color-to-Alpha): runs AFTER AI cutout so thick white
    # die-cut sticker borders and enclosed text gaps that AI treats as foreground are removed cleanly!
    white_mode = str(bg.get("white_remove_mode", "off") or "off").strip().lower()
    if white_mode in ("outer_and_gaps", "all") and not bg.get("neon_glow") and not pf.get("doc_scan"):
        report(56, "Menghapus area putih & membersihkan halo (Color-to-Alpha)...")
        work, w_info = remove_solid_color_unmix(
            work,
            target_hex=str(bg.get("white_color", "#FFFFFF") or "#FFFFFF"),
            mode=white_mode,
            tolerance=float(bg.get("white_tolerance", 28)),
            softness=float(bg.get("white_softness", 22)),
            choke_px=float(bg.get("edge_choke_px", 0.0)),
            unmix=bool(bg.get("unwhite", True)),
        )
        details["white_remove"] = w_info
        if w_info.get("applied"):
            steps_applied.append("HapusPutihAll" if white_mode == "all" else "HapusPutihLuar")

    # Step 3: Make HD (Enhance)
    if en.get("make_hd"):
        report(62, "Meningkatkan kualitas ke HD...")
        work, hd_info = upscale_image(
            work,
            engine=str(en.get("upscale_engine", "auto")),
            scale=int(en.get("scale", 2)),
            face_restore=bool(en.get("face_restore", False)),
        )
        details["make_hd"] = hd_info
        steps_applied.append(f"HD-{hd_info['scale']}x")

    # Step 4: Finishing
    dpi = int(fin.get("dpi", 300) or 300)
    if fin.get("auto_trim"):
        work = auto_trim(work, padding_px=int(fin.get("margin_px", 12)))
        steps_applied.append("Trim")

    subject_layer = work.copy()
    if neon_layers is not None:
        psd_layers.append(("Neon Glow Aura", neon_layers[1], True))
        psd_layers.append(("Neon Core (Inti Garis)", neon_layers[0], True))
    else:
        psd_layers.append(("Cutout Subject", subject_layer, True))

    cutline_svg: str | None = None
    if fin.get("white_underbase"):
        under = build_white_underbase(work, choke_px=int(fin.get("underbase_choke_px", 2)))
        psd_layers.append(("White Underbase (DTF)", under, False))
        steps_applied.append("Underbase")

    if fin.get("halftone"):
        ht_dpi = int(fin.get("halftone_dpi", dpi) or dpi)
        ht_dot = int(fin.get("halftone_dot_size", 8) or 8)
        work = apply_halftone(work, dot_size=ht_dot, dpi=ht_dpi)
        steps_applied.append(f"Raster-{ht_dpi}dpi")

    if fin.get("sticker_border"):
        report(72, "Membuat border stiker & cutline SVG...")
        work, border_only, cutline_svg = build_sticker_border(
            work,
            width_px=int(fin.get("sticker_width_px", 18)),
            color_hex=str(fin.get("sticker_color", "#FFFFFF")),
            include_cutline_svg=bool(fin.get("sticker_cutline", True)),
        )
        psd_layers.append(("Sticker Border", border_only, True))
        steps_applied.append("Sticker")

    shadow_mode = str(fin.get("shadow", "") or "").strip().lower()
    if shadow_mode in ("contact", "drop"):
        work, shadow_only = apply_shadow(work, shadow_type=shadow_mode)
        psd_layers.insert(1, (f"Shadow ({shadow_mode})", shadow_only, True))
        steps_applied.append(f"Shadow-{shadow_mode}")

    ratio = str(fin.get("ratio", "original") or "original")
    if ratio != "original":
        work = resize_aspect_canvas(work, ratio=ratio, dpi=dpi)

    bg_replace_hex = str(fin.get("bg_replace", "") or "").strip()
    if bg_replace_hex:
        if fin.get("bg_gradient"):
            grad_bottom = str(fin.get("bg_gradient_bottom", "#063A87") or "#063A87")
            work = replace_background_gradient(work, top_hex=bg_replace_hex, bottom_hex=grad_bottom)
            steps_applied.append(f"BgGrad:{bg_replace_hex}")
        else:
            work = replace_background(work, color_hex=bg_replace_hex)
            steps_applied.append(f"Bg:{bg_replace_hex}")
        bg_solid = np.zeros_like(work)
        from app.core.finishing import hex_to_rgb

        rr, gg, bb = hex_to_rgb(bg_replace_hex)
        bg_solid[:, :, :3] = (rr, gg, bb)
        bg_solid[:, :, 3] = 255
        psd_layers.insert(1, (f"Background {bg_replace_hex}", bg_solid, True))

    # Opt-in censor boxes (STRICTLY OFF by default!)
    if fin.get("censor_enabled") and fin.get("censor_boxes"):
        work = apply_censor_boxes(
            work,
            boxes=fin.get("censor_boxes") or [],
            mode=str(fin.get("censor_mode", "blur")),
            strength=int(fin.get("censor_strength", 25)),
        )
        steps_applied.append(f"Censor:{fin.get('censor_mode', 'blur')}")

    sec_wm = str(fin.get("security_watermark", "") or "").strip()
    if sec_wm:
        work = add_security_watermark(work, text=sec_wm)
        steps_applied.append("SecurityWM")

    wm_text = str(fin.get("watermark", "") or "").strip()
    if wm_text:
        work = add_watermark(work, text=wm_text)
        steps_applied.append("Watermark")

    # Optional Auto-Layout sheet (KTP A4 / Pas Foto 4R / Grid 2-9)
    layout_sheet_rgba: np.ndarray | None = None
    if fin.get("auto_layout"):
        tpl = str(fin.get("layout_template", "pas_foto_3x4_4r"))
        layout_sheet_rgba = auto_layout_sheet(
            [work],
            template=tpl,
            dpi=dpi,
            cut_guides=bool(fin.get("layout_cut_guides", True)),
        )
        steps_applied.append(f"Layout:{tpl}")

    # Step 5: Vectorize
    svg_text: str | None = None
    svg_info: dict[str, Any] | None = None
    if vec.get("enabled"):
        report(80, "Melakukan Vectorize ke SVG mulus...")
        svg_text, svg_info = vectorize_image(
            subject_layer if not fin.get("sticker_border") else work,
            engine=str(vec.get("engine", "vtracer")),
            preset=str(vec.get("preset", "logo_flat")),
            sharp_typography=bool(vec.get("sharp_typography", True)),
            line_art_mode=bool(vec.get("line_art", False)),
            despeckle_px=int(vec.get("despeckle_px", 8)),
            hierarchical=str(vec.get("hierarchical", "stacked") or "stacked"),
            pre_clean=bool(vec.get("pre_clean", True)),
            upscale_small=bool(vec.get("upscale_small", True)),
        )
        details["vectorize"] = svg_info
        steps_applied.append("Vector-SVG")

    # Step 6: Auto-QA & Heatmap
    report(88, "Menghitung Skor Kualitas (Auto-QA)...")
    qa_report, heatmap_rgba = evaluate_qa(orig_rgba, work, svg_info=svg_info, dpi=dpi)
    if details.get("bg_remove") and not details["bg_remove"].get("onnx_model_loaded"):
        qa_report["warnings"].append(
            "Model AI ONNX belum terpasang — memakai fallback lokal sederhana (hasil kurang maksimal). "
            "Buka tab 'Model & Tools' lalu download IS-Net atau BiRefNet Lite."
        )
    elif details.get("bg_remove") and details["bg_remove"].get("quality_tier") == "lite_320":
        qa_report["warnings"].append(
            f"Cutout memakai model ringan 320px ({details['bg_remove'].get('engine_used')}). "
            "Untuk tepi setajam AI produksi, unduh BiRefNet Lite / BEN2 / IS-Net (1024px) di tab 'Model & Tools'."
        )
    if resized_for_ram:
        qa_report["warnings"].append(
            f"Gambar asli ({ow}×{oh}px) diperkecil otomatis ke batas aman RAM ({safe_max_side}px) agar komputer tidak hang."
        )

    # Prepare atomic output directory
    stem = input_path.stem
    run_id = uuid.uuid4().hex[:10]
    folder_rel = Path(output_folder) if output_folder else Path("_umum")
    out_dir = OUTPUT_DIR / folder_rel / f"{stem}_{run_id[:6]}"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Save thumbnails & heatmap in temp/
    thumb_before_p = TEMP_DIR / f"before_{run_id}.webp"
    thumb_after_p = TEMP_DIR / f"after_{run_id}.webp"
    heatmap_p = TEMP_DIR / f"heatmap_{run_id}.png"
    atomic_write_bytes(thumb_before_p, _make_thumb_bytes(orig_rgba))
    atomic_write_bytes(thumb_after_p, _make_thumb_bytes(work))
    atomic_write_bytes(heatmap_p, save_png_bytes(heatmap_rgba, dpi=72))

    # Always write a master preview PNG into output so UI can preview immediately.
    formats = [f.lower() for f in (exp.get("formats") or ["png"])]
    if "png" not in formats:
        formats.insert(0, "png")
    # If vectorize enabled, always include svg!
    if svg_text and "svg" not in formats:
        formats.append("svg")

    outputs: list[dict[str, Any]] = []

    def register_output(fmt: str, filename: str, data: bytes, extra: dict[str, Any] | None = None) -> None:
        dest = out_dir / filename
        atomic_write_bytes(dest, data)
        rel = dest.relative_to(OUTPUT_DIR).as_posix()
        entry: dict[str, Any] = {
            "format": fmt,
            "filename": filename,
            "path": str(dest),
            "rel_path": rel,
            "size_bytes": len(data),
        }
        if extra:
            entry.update(extra)
        outputs.append(entry)

    report(93, "Menyimpan file export...")
    target_kb = int(exp.get("target_kb", 0) or 0)
    export_img = layout_sheet_rgba if layout_sheet_rgba is not None else work
    for fmt in formats:
        if fmt == "png":
            register_output("png", f"{stem}_onlymage_{dpi}dpi.png", save_png_bytes(export_img, dpi=dpi))
        elif fmt == "webp":
            register_output("webp", f"{stem}_onlymage.webp", save_webp_bytes(export_img))
        elif fmt == "jpg" or fmt == "jpeg":
            jpg_name = f"{stem}_onlymage_{target_kb}kb.jpg" if target_kb > 0 else f"{stem}_onlymage.jpg"
            register_output("jpg", jpg_name, save_jpg_bytes(export_img, dpi=dpi, target_kb=target_kb))
        elif fmt == "tiff":
            register_output("tiff", f"{stem}_onlymage_{dpi}dpi.tiff", save_tiff_bytes(export_img, dpi=dpi, cmyk=bool(exp.get("cmyk"))))
        elif fmt == "ico":
            register_output("ico", f"{stem}_favicon.ico", save_ico_bytes(work))
        elif fmt == "svg" and svg_text:
            register_output(
                "svg",
                f"{stem}_vector.svg",
                svg_text.encode("utf-8"),
                {"path_count": svg_info["path_count"] if svg_info else 0, "colors": extract_svg_colors(svg_text)},
            )
        elif fmt == "pdf":
            register_output("pdf", f"{stem}_print_{dpi}dpi.pdf", save_pdf_bytes(export_img, dpi=dpi, title=stem))
        elif fmt == "psd":
            try:
                psd_bytes = save_psd_bytes(psd_layers, dpi=dpi)
                register_output("psd", f"{stem}_layered.psd", psd_bytes, {"layers": len(psd_layers)})
            except Exception as exc:
                details["psd_warning"] = str(exc)
        elif fmt == "dxf":
            try:
                register_output("dxf", f"{stem}_laser.dxf", save_dxf_bytes(work))
            except Exception as exc:
                details["dxf_warning"] = str(exc)
        elif fmt == "palette":
            register_output("palette_json", f"{stem}_palette.json", save_palette_json_bytes(work))
            register_output("palette_png", f"{stem}_palette.png", save_palette_card_png(work))
        elif fmt == "gif":
            register_output("gif", f"{stem}_showcase.gif", save_before_after_gif(orig_rgba, work))

    # Save sticker cutline SVG separately if generated.
    if cutline_svg:
        register_output("cutline_svg", f"{stem}_CUTLINE.svg", cutline_svg.encode("utf-8"))

    # Optional auto-split multiple objects into separate PNGs.
    if en.get("auto_split"):
        parts = split_multiple_objects(work)
        if len(parts) > 1:
            for idx, part in enumerate(parts, start=1):
                register_output("split_png", f"{stem}_item_{idx:02d}.png", save_png_bytes(part, dpi=dpi))
            details["split_count"] = len(parts)
            steps_applied.append(f"Split:{len(parts)}")

    # Optional spot color separation plates.
    if fin.get("spot_separation"):
        plates = spot_color_separation(work, max_colors=4)
        for idx, (hx, plate_arr) in enumerate(plates, start=1):
            register_output("spot_png", f"{stem}_screen_{idx}_{hx.lstrip('#')}.png", save_png_bytes(plate_arr, dpi=dpi))
        steps_applied.append(f"Spot:{len(plates)}")

    import gc

    duration_ms = int(round((time.perf_counter() - t0) * 1000))
    palette = extract_palette(work, n_colors=6)
    psd_layers.clear()
    report(100, "Selesai!")
    gc.collect()

    return {
        "run_id": run_id,
        "input_path": str(input_path),
        "input_name": input_path.name,
        "output_dir": str(out_dir),
        "output_rel_dir": out_dir.relative_to(OUTPUT_DIR).as_posix(),
        "thumb_before": f"/api/temp/{thumb_before_p.name}",
        "thumb_after": f"/api/temp/{thumb_after_p.name}",
        "heatmap_url": f"/api/temp/{heatmap_p.name}",
        "steps_applied": steps_applied,
        "recipe": recipe,
        "inspect": inspect_info,
        "details": details,
        "qa": qa_report,
        "palette": palette,
        "outputs": outputs,
        "size_before": int(input_path.stat().st_size),
        "size_after": int(outputs[0]["size_bytes"]) if outputs else 0,
        "duration_ms": duration_ms,
        "width_after": int(work.shape[1]),
        "height_after": int(work.shape[0]),
    }


def run_gang_sheet_job(image_paths: list[Path], paper: str = "A3", dpi: int = 300) -> dict[str, Any]:
    imgs = [np.array(Image.open(p).convert("RGBA")) for p in image_paths if p.exists()]
    if not imgs:
        raise ValueError("Tidak ada gambar valid untuk Gang-Sheet.")
    sheet = pack_gang_sheet(imgs, paper=paper, gap_px=24)
    run_id = uuid.uuid4().hex[:8]
    out_dir = OUTPUT_DIR / "_gang_sheet" / f"{paper}_{run_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    png_p = out_dir / f"gang_sheet_{paper}_{dpi}dpi.png"
    pdf_p = out_dir / f"gang_sheet_{paper}_{dpi}dpi.pdf"
    atomic_write_bytes(png_p, save_png_bytes(sheet, dpi=dpi))
    atomic_write_bytes(pdf_p, save_pdf_bytes(sheet, dpi=dpi, title=f"OnlyMage Gang-Sheet {paper}"))
    return {
        "run_id": run_id,
        "paper": paper,
        "count": len(imgs),
        "outputs": [
            {"format": "png", "filename": png_p.name, "rel_path": png_p.relative_to(OUTPUT_DIR).as_posix(), "size_bytes": png_p.stat().st_size},
            {"format": "pdf", "filename": pdf_p.name, "rel_path": pdf_p.relative_to(OUTPUT_DIR).as_posix(), "size_bytes": pdf_p.stat().st_size},
        ],
    }
