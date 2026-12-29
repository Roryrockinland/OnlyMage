from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from app.core.checkerboard import detect_checkerboard, remove_checkerboard
from app.core.inspect import inspect_image
from app.core.pipeline import default_recipe, run_pipeline
from app.core.prefix import extract_signature_paper
from app.core.split import split_multiple_objects
from app.storage.db import init_db, list_runs, save_run


def _make_checkerboard_image(tile: int = 16, size: int = 256) -> Image.Image:
    """Create a realistic fake PNG checkerboard with a bright blue ring containing a white center & enclosed hole."""
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    for y in range(size):
        for x in range(size):
            c = 255 if ((x // tile) + (y // tile)) % 2 == 0 else 204
            arr[y, x] = [c, c, c, 255]
    img = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(img)
    # Outer dark circle + inner white ring (must stay opaque!) + true center hole of checkerboard (must become transparent!)
    draw.ellipse((48, 48, 208, 208), fill=(18, 90, 220, 255))
    draw.ellipse((74, 74, 182, 182), fill=(255, 255, 255, 255))
    # Draw small checkerboard patch inside true center hole.
    for y in range(106, 150):
        for x in range(106, 150):
            if (x - 128) ** 2 + (y - 128) ** 2 <= 22**2:
                c = 255 if ((x // tile) + (y // tile)) % 2 == 0 else 204
                img.putpixel((x, y), (c, c, c, 255))
    return img


def test_detect_and_remove_checkerboard():
    img = _make_checkerboard_image(tile=16, size=256)
    rgba = np.array(img)
    det = detect_checkerboard(rgba)
    assert det["detected"] is True, f"Should detect fake checkerboard, got: {det}"

    cleaned, info = remove_checkerboard(rgba, tolerance=22, remove_holes=True, defringe=True)
    assert info["applied"] is True
    # Corner must be completely transparent.
    assert cleaned[4, 4, 3] == 0
    # Solid blue subject ring must remain opaque.
    assert cleaned[60, 128, 3] > 200
    # Solid white inner ring must remain opaque (protected!).
    assert cleaned[90, 128, 3] > 200
    # Enclosed checkerboard center hole should be removed!
    assert cleaned[128, 128, 3] == 0


def test_inspect_and_full_pipeline(tmp_path: Path):
    init_db()
    img = _make_checkerboard_image(tile=12, size=240)
    inp = tmp_path / "test_logo.png"
    img.save(inp)

    info = inspect_image(img, file_size_bytes=inp.stat().st_size)
    assert info["detection"]["fake_checkerboard"]["detected"] is True

    rec = default_recipe()
    rec["background"]["anti_checkerboard"] = True
    rec["background"]["ai_cutout"] = False
    rec["enhance"]["make_hd"] = True
    rec["enhance"]["scale"] = 2
    rec["vectorize"]["enabled"] = True
    rec["vectorize"]["engine"] = "vtracer"
    rec["vectorize"]["preset"] = "logo_flat"
    rec["finishing"]["sticker_border"] = True
    rec["finishing"]["white_underbase"] = True
    rec["export"]["formats"] = ["png", "svg", "pdf", "psd", "webp", "palette"]

    res = run_pipeline(inp, rec, output_folder="_pytest")
    save_run(res, input_rel_path=str(inp))
    fmts = {o["format"] for o in res["outputs"]}
    assert "png" in fmts
    assert "svg" in fmts
    assert "pdf" in fmts
    assert "psd" in fmts
    assert "cutline_svg" in fmts
    assert res["qa"]["score"] >= 50
    runs = list_runs(limit=10)
    assert any(r["id"] == res["run_id"] for r in runs)


def test_signature_extraction():
    img = Image.new("RGBA", (240, 120), (235, 232, 224, 255))
    d = ImageDraw.Draw(img)
    d.line((25, 80, 90, 30, 150, 85, 210, 40), fill=(25, 30, 45, 255), width=4)
    out = extract_signature_paper(np.array(img))
    assert out[5, 5, 3] == 0
    assert np.sum(out[:, :, 3] > 180) > 200


def test_auto_split_multiple_objects():
    arr = np.zeros((200, 400, 4), dtype=np.uint8)
    arr[40:140, 40:140] = [255, 0, 80, 255]
    arr[40:140, 240:340] = [0, 230, 90, 255]
    parts = split_multiple_objects(arr)
    assert len(parts) == 2


def test_neon_glow_extract_preserves_aura():
    from app.core.neon import extract_neon_glow

    # Synthetic glowing red neon circle on dark maroon-black backdrop
    size = 200
    yy, xx = np.ogrid[:size, :size]
    dist = np.abs(np.sqrt((yy - 100) ** 2 + (xx - 100) ** 2) - 52)
    glow = np.exp(-(dist**2) / (2 * 14**2))
    core = np.exp(-(dist**2) / (2 * 2.5**2))

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = np.clip(18 + glow * 210 + core * 45, 0, 255)
    rgb[:, :, 1] = np.clip(4 + core * 220, 0, 255)
    rgb[:, :, 2] = np.clip(6 + core * 180, 0, 255)
    rgba = np.dstack([rgb.astype(np.uint8), np.full((size, size), 255, dtype=np.uint8)])

    combined, core_l, aura_l, info = extract_neon_glow(rgba, cutoff=18, gamma=0.85, boost=1.25)
    assert info["applied"] is True
    # Dark corner must vanish cleanly!
    assert combined[4, 4, 3] == 0
    # Neon core ring must stay opaque/bright!
    assert combined[48, 100, 3] > 200
    # Soft outer glow aura must stay semi-transparent (neither chopped nor fully opaque!)
    assert 10 < combined[32, 100, 3] < 245
    assert core_l.shape == rgba.shape and aura_l.shape == rgba.shape


def test_doc_scan_layout_target_kb_halftone_censor():
    from app.core.document import auto_layout_sheet, scan_document
    from app.core.exporter import save_jpg_bytes, save_multipage_pdf_bytes
    from app.core.finishing import add_security_watermark, apply_censor_boxes, apply_halftone

    # Paper with uneven dark shadow + dark text lines
    img = Image.new("RGBA", (360, 480), (215, 210, 198, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 180, 480), fill=(155, 150, 140, 255))
    d.rectangle((40, 80, 310, 100), fill=(25, 25, 30, 255))
    d.rectangle((40, 130, 290, 150), fill=(25, 25, 30, 255))
    arr = np.array(img)

    scanned, sinfo = scan_document(arr, preset="color_scan", paper="A4", dpi=150)
    assert sinfo["applied"] is True
    # Shadowed left margin should be lifted bright white
    assert scanned[20, 20, 0] > 220

    # Auto-layout KTP A4 and Pas Foto 4R
    ktp_sheet = auto_layout_sheet([arr, arr], template="ktp_a4", dpi=150)
    pf_sheet = auto_layout_sheet([arr], template="pas_foto_3x4_4r", dpi=150)
    assert ktp_sheet.shape[2] == 4 and pf_sheet.shape[2] == 4

    # Multi-page PDF
    pdf_bytes = save_multipage_pdf_bytes([scanned, pf_sheet], dpi=150)
    assert pdf_bytes.startswith(b"%PDF")

    # Target JPG compressor < 60 KB
    jpg_bytes = save_jpg_bytes(scanned, dpi=150, target_kb=60)
    assert 0 < len(jpg_bytes) <= 60 * 1024

    # Halftone DPI & Security Watermark & Opt-In Censor Box
    ht72 = apply_halftone(arr, dot_size=8, dpi=72)
    ht600 = apply_halftone(arr, dot_size=8, dpi=600)
    assert ht72.shape == arr.shape and ht600.shape == arr.shape

    wm = add_security_watermark(scanned, "HANYA UNTUK VERIFIKASI")
    assert wm.shape == scanned.shape

    censored = apply_censor_boxes(arr, [{"x": 0.1, "y": 0.1, "w": 0.4, "h": 0.2}], mode="black")
    assert np.all(censored[60:80, 60:80, :3] == 0)
