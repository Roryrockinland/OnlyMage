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


def test_white_backdrop_not_shredded_by_checkerboard_and_removed_cleanly():
    from app.core.bg_remove import _fallback_smart_cutout, _preprocess_for_model
    from app.core.hardware import get_safe_max_side, get_safe_onnx_threads, get_system_memory_mb, is_valid_onnx_file

    # Studio photo: bright slightly uneven white/gray backdrop with a centered red+white subject.
    h, w = 240, 240
    yy, xx = np.ogrid[:h, :w]
    bg = np.clip(246 - ((xx / w) * 18) - ((yy / h) * 10), 210, 255).astype(np.uint8)
    rgb = np.stack([bg, bg, bg], axis=2)
    # Red outer square + white inner highlight (must stay opaque!)
    rgb[70:170, 70:170] = [210, 40, 40]
    rgb[105:135, 105:135] = [252, 252, 252]
    rgba = np.dstack([rgb, np.full((h, w), 255, dtype=np.uint8)])

    # Auto anti_checkerboard (force=False) must NOT touch a non-checkerboard photo.
    unchanged, ck_info = remove_checkerboard(rgba, force=False)
    assert ck_info["applied"] is False
    assert np.all(unchanged[:, :, 3] == 255)

    # Smart fallback cutout must remove the uneven white backdrop completely while keeping the white highlight inside the subject.
    alpha = _fallback_smart_cutout(rgb)
    assert alpha[5, 5] == 0
    assert alpha[h - 5, w - 5] == 0
    assert alpha[120, 120] > 200
    assert alpha[80, 120] > 200

    # Verify per-model normalization matches each ONNX family.
    isnet_t = _preprocess_for_model(rgb, 32, 32, "isnet-general-use")
    assert isnet_t.shape == (1, 3, 32, 32)
    assert -0.51 <= float(isnet_t.min()) and float(isnet_t.max()) <= 0.51

    u2_t = _preprocess_for_model(rgb, 32, 32, "u2netp")
    assert u2_t.shape == (1, 3, 32, 32)

    # Hardware helpers return safe positive bounds.
    total_mb, avail_mb = get_system_memory_mb()
    assert total_mb > 0 and avail_mb >= 0
    assert get_safe_onnx_threads() >= 1
    assert 512 <= get_safe_max_side(for_upscale=False) <= 4096


def test_is_valid_onnx_file_rejects_broken_downloads(tmp_path: Path):
    from app.core.hardware import is_valid_onnx_file

    html = tmp_path / "bad.onnx"
    html.write_text("<html>404 Not Found</html>" * 5000, encoding="utf-8")
    assert is_valid_onnx_file(html) is False

    tiny = tmp_path / "tiny.onnx"
    tiny.write_bytes(b"\x08\x07\x12\x02ok")
    assert is_valid_onnx_file(tiny) is False


def test_autostart_enable_status_disable(tmp_path: Path, monkeypatch):
    from app.core.autostart import disable_autostart, enable_autostart, find_free_port, get_autostart_status

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    st0 = get_autostart_status()
    assert st0["supported"] is True
    assert st0["enabled"] is False

    st1 = enable_autostart(open_browser=True, port=8123)
    assert st1["enabled"] is True
    assert st1["open_browser_on_startup"] is True

    st2 = disable_autostart()
    assert st2["enabled"] is False

    free_p = find_free_port("127.0.0.1", 18100, max_tries=20)
    assert 18100 <= free_p < 18120


def test_isolated_worker_mask_cache_and_controls(tmp_path: Path):
    from fastapi.testclient import TestClient

    from app.core.bg_remove import clear_all_caches, remove_background
    from app.core.hardware import get_hardware_profile
    from app.core.worker import run_pipeline_isolated
    from app.main import app

    prof = get_hardware_profile()
    assert prof["tier"] in ("Eco", "Balanced", "Pro")
    assert prof["ram_budget_mb"] >= 768

    # Create simple studio white image with red box
    arr = np.full((160, 160, 4), 255, dtype=np.uint8)
    arr[40:120, 40:120] = [200, 30, 30, 255]
    inp = tmp_path / "worker_test.png"
    Image.fromarray(arr, mode="RGBA").save(inp)

    # Disk-backed mask cache + Fast Guided Filter + Edge Choke
    import uuid
    clear_all_caches()
    ck = f"pytest_ck_{uuid.uuid4().hex[:10]}"
    _, info1 = remove_background(arr, model_id="auto", alpha_floor=15, edge_choke_px=1.0, unwhite=True, cache_key=ck)
    _, info2 = remove_background(arr, model_id="auto", alpha_floor=20, edge_choke_px=0.5, unwhite=True, cache_key=ck)
    assert info1["cache_hit"] is False
    assert info2["cache_hit"] is True

    # Isolated subprocess worker run + live progress callback
    seen_pcts: list[int] = []
    rec = default_recipe()
    rec["background"]["anti_checkerboard"] = False
    rec["background"]["ai_cutout"] = True
    res = run_pipeline_isolated(inp, rec, output_folder="_pytest_worker", progress_cb=lambda p, _m: seen_pcts.append(p), timeout_sec=60)
    assert res["outputs"]
    assert max(seen_pcts) == 100

    # New API control endpoints
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/models/unload").json()["unloaded"] is True
    assert client.post("/api/jobs/nonexistent/cancel").status_code == 200


def test_white_unmixing_modes_and_halo_metric():
    from app.core.bg_remove import measure_white_halo, remove_solid_color_unmix
    from app.core.inspect import inspect_image
    from app.core.qa import evaluate_qa

    # Simulate a die-cut sticker logo: transparent exterior, thick white halo, orange+navy emblem,
    # an enclosed white stripe (large interior accent), and a small enclosed dark-text counter hole.
    arr = np.zeros((200, 200, 4), dtype=np.uint8)
    arr[20:180, 20:180] = [255, 255, 255, 255]  # outer white sticker border
    arr[40:160, 40:160] = [250, 100, 40, 255]   # orange emblem
    arr[60:115, 60:140] = [255, 255, 255, 255]  # large white stripe (kept in outer_and_gaps if big, removed in all)
    arr[120:155, 60:140] = [10, 45, 70, 255]    # dark navy text block
    arr[132:143, 95:105] = [255, 255, 255, 255] # small letter counter hole inside dark text

    assert measure_white_halo(arr) > 0.9

    # outer_and_gaps removes outer white border AND dark-text counter hole, drops white halo to 0.
    out_outer, info_o = remove_solid_color_unmix(arr, target_hex="#FFFFFF", mode="outer_and_gaps", tolerance=28, choke_px=0.5, unmix=True)
    assert info_o["applied"] is True
    assert out_outer[25, 25, 3] == 0        # outer white sticker border removed
    assert out_outer[137, 100, 3] == 0      # small dark-text counter removed
    assert out_outer[48, 100, 3] > 200      # orange emblem kept
    assert measure_white_halo(out_outer) < 0.05

    # all removes EVERY white pixel including large interior white stripe.
    out_all, info_a = remove_solid_color_unmix(arr, target_hex="#FFFFFF", mode="all", tolerance=28, choke_px=0.5, unmix=True)
    assert info_a["applied"] is True
    assert out_all[25, 25, 3] == 0
    assert out_all[85, 100, 3] == 0         # interior white stripe removed
    assert out_all[48, 100, 3] > 200        # orange emblem kept
    assert measure_white_halo(out_all) < 0.05

    # inspect_image flags white_logo_detected on white-backed flat logo
    white_bg = np.full((200, 200, 3), 255, dtype=np.uint8)
    white_bg[40:160, 40:160] = [250, 100, 40]
    white_bg[120:155, 60:140] = [10, 45, 70]
    insp = inspect_image(Image.fromarray(white_bg, mode="RGB"))
    assert insp["detection"]["white_logo_detected"] is True
    assert insp["recommended"]["white_remove_mode"] == "outer_and_gaps"

    qa_res, _ = evaluate_qa(arr, out_all)
    assert "white_edge_ratio" in qa_res["metrics"]
    assert qa_res["metrics"]["white_edge_ratio"] < 0.05


def test_vectorize_postprocess_backdrop_strip_and_chunked_quantize():
    from app.core.vectorize import _count_svg_nodes, _postprocess_svg, _quantize_lab

    # Synthetic SVG with a huge white canvas backdrop path + real logo path + microscopic dot
    raw_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">'
        '<path fill="#FFFFFF" d="M 0 0 L 200 0 L 200 200 L 0 200 Z"/>'
        '<path fill="#E11D48" d="M 40 40 L 160 40 L 160 160 L 40 160 Z"/>'
        '<path fill="#000000" d="M 10 10 L 10.2 10.2 Z"/>'
        "</svg>"
    )
    cleaned, info = _postprocess_svg(raw_svg, canvas_w=200, canvas_h=200, orig_w=200, orig_h=200, strip_white_backdrop=True)
    assert info["backdrop_detected"] is True
    assert info["backdrop_stripped"] is True
    assert info["pruned_tiny_paths"] >= 1
    assert "#FFFFFF" not in cleaned
    assert "#E11D48" in cleaned
    assert 'viewBox="0 0 200 200"' in cleaned
    assert _count_svg_nodes(cleaned) >= 4

    # Chunked LAB quantization preserves shape and transparency
    arr = np.zeros((120, 120, 4), dtype=np.uint8)
    arr[20:100, 20:100] = [240, 60, 40, 255]
    arr[40:80, 40:80] = [20, 90, 210, 255]
    q = _quantize_lab(arr, n_colors=4, chunk_size=512)
    assert q.shape == arr.shape
    assert q[5, 5, 3] == 0
    assert q[50, 50, 3] == 255


def test_bg_remove_letterbox_color_guided_and_smart_select():
    from app.core.bg_remove import _fast_guided_filter, _letterbox_rgb, _select_best_onnx_mask
    from app.core.smart_select import get_smart_select_status, run_smart_select

    # Portrait image 100x200 -> letterbox to 128x128 preserves aspect ratio (new_w=64, new_h=128)
    portrait = np.zeros((200, 100, 3), dtype=np.uint8)
    padded, pt, pl, nh, nw = _letterbox_rgb(portrait, 128, 128)
    assert padded.shape == (128, 128, 3)
    assert nh == 128 and nw == 64 and pt == 0 and pl == 32

    # Multi-output selection: BiRefNet picks last mask tensor, U2Net picks first
    m1 = np.full((1, 1, 16, 16), 0.2, dtype=np.float32)
    m2 = np.full((1, 1, 16, 16), 0.9, dtype=np.float32)
    assert float(_select_best_onnx_mask([m1, m2], "birefnet-general-lite").mean()) > 0.8
    assert float(_select_best_onnx_mask([m1, m2], "u2netp").mean()) < 0.3

    # Color-aware RGB Guided Filter preserves isoluminant color boundary
    rgb = np.zeros((64, 64, 3), dtype=np.uint8)
    rgb[:, :32] = [200, 40, 40]
    rgb[:, 32:] = [40, 145, 40]
    alpha_f = np.zeros((64, 64), dtype=np.float32)
    alpha_f[:, :32] = 1.0
    refined = _fast_guided_filter(rgb, alpha_f, radius=3, eps=1e-3)
    assert refined.shape == (64, 64)
    assert float(refined[32, 10]) > 0.9 and float(refined[32, 54]) < 0.1

    # Smart Select (local GrabCut fallback) selects clicked red box cleanly
    scene = np.full((128, 128, 4), [240, 240, 240, 255], dtype=np.uint8)
    scene[32:96, 32:96] = [210, 30, 30, 255]
    st = get_smart_select_status()
    assert st["available"] is True
    mask, info = run_smart_select(scene, [{"x": 0.5, "y": 0.5, "label": 1}, {"x": 0.08, "y": 0.08, "label": 0}])
    assert mask.shape == (128, 128)
    assert mask[64, 64] > 180
    assert mask[8, 8] < 50
    assert info["points_count"] == 2


def test_memory_preflight_vram_budget_and_job_status():
    from fastapi.testclient import TestClient

    from app.core.hardware import check_memory_preflight, get_safe_realesrgan_tile, get_vram_budget_mb
    from app.main import app

    vram_b = get_vram_budget_mb()
    assert isinstance(vram_b, int) and vram_b >= 0
    tile = get_safe_realesrgan_tile()
    assert tile in (32, 64, 128)

    pf = check_memory_preflight()
    assert pf["status"] in ("safe", "tight", "critical")
    assert pf["ram_total_mb"] > 0
    assert pf["recommended_max_side"] >= 512

    client = TestClient(app)
    r_pf = client.get("/api/memory/preflight")
    assert r_pf.status_code == 200
    assert r_pf.json()["status"] in ("safe", "tight", "critical")

    r_st = client.get("/api/jobs/nonexistent_job_123/status")
    assert r_st.status_code == 200
    assert r_st.json()["status"] == "unknown"


def test_lab_edge_snap_and_vector_playground_routes():
    import numpy as np
    from fastapi.testclient import TestClient
    from PIL import Image

    from app.config import INPUT_DIR, OUTPUT_DIR
    from app.core.vectorize import _quantize_lab
    from app.main import app

    # 1. Verify LAB Edge Snap cleans isolated 1px anti-aliased fringe between flat blocks
    img = np.zeros((32, 32, 4), dtype=np.uint8)
    img[:, :16] = [220, 30, 30, 255]   # Red left
    img[:, 16:] = [30, 60, 220, 255]   # Blue right
    # Add an isolated muddy 1px anti-alias dot inside the red zone
    img[10, 8] = [125, 45, 125, 255]
    snapped = _quantize_lab(img, n_colors=3, edge_snap=True)
    # The isolated 1px dot should snap cleanly to its surrounding red neighbors
    assert int(snapped[10, 8, 0]) > 180 and int(snapped[10, 8, 2]) < 80

    # 2. Verify /api/vector/preview (potrace engine) & /api/vector/save routes
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    test_png = INPUT_DIR / "_test_vector_playground_unit.png"
    arr = np.zeros((64, 64, 4), dtype=np.uint8)
    arr[16:48, 16:48] = [20, 20, 20, 255]
    Image.fromarray(arr, mode="RGBA").save(test_png)
    saved_svg_path = None
    try:
        client = TestClient(app)
        r_prev = client.post(
            "/api/vector/preview",
            json={
                "rel_path": test_png.name,
                "scope": "input",
                "engine": "potrace",
                "preset": "logo_flat",
                "edge_snap": True,
                "n_colors": 4,
            },
        )
        assert r_prev.status_code == 200, r_prev.text
        data = r_prev.json()
        assert "<svg" in data["svg"].lower()
        assert bool(data.get("engine_used"))
        assert "duration_ms" in data

        r_save = client.post(
            "/api/vector/save",
            json={"rel_path": test_png.name, "scope": "input", "svg": data["svg"]},
        )
        assert r_save.status_code == 200, r_save.text
        saved = r_save.json()
        assert saved["saved"] is True
        saved_svg_path = OUTPUT_DIR / saved["rel_path"]
        assert saved_svg_path.is_file()
    finally:
        test_png.unlink(missing_ok=True)
        if saved_svg_path and saved_svg_path.exists():
            saved_svg_path.unlink(missing_ok=True)


def test_svg_geometry_cad_snap_and_supersample_palette_lock():
    import math
    import numpy as np

    from app.core.svg_geometry import refine_svg_geometry
    from app.core.vectorize import _supersample_palette_locked

    # 1. Corner Un-beveling + Bezier Flattening + Axis Snapping
    # Rectangle (0,0)-(100,100) with a wobbly cubic top edge & 1.5px staircase bevel at top-right (98.5,0)->(100,1.5)
    svg_rect = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<path fill="#112233" d="M 0 0 C 33 0.2 66 -0.2 98.5 0 L 100 1.5 L 100 100 L 0 100 Z"/>'
        '</svg>'
    )
    refined, stats = refine_svg_geometry(svg_rect, fit_circles=False)
    assert stats["lines_flattened"] >= 1, stats
    assert stats["corners_sharpened"] >= 1, stats
    assert "100" in refined

    # 2. Exact Circle Fitting (16-gon -> 4-arc kappa cubic Bezier)
    pts = [
        (50.0 + 40.0 * math.cos(2 * math.pi * k / 16), 50.0 + 40.0 * math.sin(2 * math.pi * k / 16))
        for k in range(16)
    ]
    d_poly = f"M {pts[0][0]:.2f} {pts[0][1]:.2f} " + " ".join(f"L {x:.2f} {y:.2f}" for x, y in pts[1:]) + " Z"
    svg_circ = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path fill="#ff0000" d="{d_poly}"/></svg>'
    refined_c, stats_c = refine_svg_geometry(svg_circ)
    assert stats_c["circles_fitted"] == 1, stats_c
    assert refined_c.count("C") == 4

    # 3. Z-order-safe color layer grouping
    svg_grp = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<path fill="#ff0000" d="M 0 0 L 20 0 L 20 20 L 0 20 Z"/>'
        '<path fill="#ff0000" d="M 30 0 L 50 0 L 50 20 L 30 20 Z"/>'
        '<path fill="#0000ff" d="M 10 10 L 40 10 L 40 40 L 10 40 Z"/>'
        '</svg>'
    )
    refined_g, stats_g = refine_svg_geometry(svg_grp, fit_circles=False)
    assert stats_g["color_groups"] == 1, stats_g
    assert 'id="color_1_#ff0000"' in refined_g

    # 4. 2x Palette-Locked Supersampling preserves exact 2-color palette with zero halo
    logo = np.zeros((64, 64, 4), dtype=np.uint8)
    logo[:, :32] = [220, 30, 30, 255]
    logo[:, 32:] = [25, 45, 210, 255]
    up, did_up = _supersample_palette_locked(logo, max_side_cap=256, n_colors=2)
    assert did_up is True
    assert up.shape == (128, 128, 4)
    uniq_rgb = np.unique(up[up[:, :, 3] > 128, :3], axis=0)
    assert len(uniq_rgb) <= 2, f"Expected <=2 locked colors, got {len(uniq_rgb)}"


def test_svg_palette_seam_seal_tight_crop_and_jpeg_chroma_clean():
    import numpy as np

    from app.core.svg_geometry import apply_seam_seal, crop_svg_tight_viewbox, extract_svg_palette
    from app.core.vectorize import _pre_clean_raster

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">'
        '<path fill="#e11d48" d="M 40 50 L 90 50 L 90 100 L 40 100 Z"/>'
        '<path fill="#2563eb" d="M 90 50 L 140 50 L 140 100 L 90 100 Z"/>'
        '</svg>'
    )
    pal = extract_svg_palette(svg)
    assert len(pal) == 2
    assert {p["color"] for p in pal} == {"#e11d48", "#2563eb"}

    sealed = apply_seam_seal(svg, stroke_width=0.25)
    assert 'stroke="#e11d48"' in sealed and 'stroke-width="0.25"' in sealed

    cropped, did_crop = crop_svg_tight_viewbox(svg, pad_px=2.0)
    assert did_crop is True
    assert 'viewBox="38 48 104 54"' in cropped

    # Verify YCrCb chroma median cleaner preserves shape & alpha without crashing
    noisy = np.full((64, 64, 4), [240, 240, 240, 255], dtype=np.uint8)
    noisy[20:44, 20:44] = [20, 20, 20, 255]
    noisy[19, 30] = [240, 120, 180, 255]  # 1px JPEG chroma bleed
    cleaned = _pre_clean_raster(noisy, despeckle_px=4, sharp_typography=True)
    assert cleaned.shape == noisy.shape
    # Chroma bleed pixel should be pulled cleanly back toward neutral gray/white
    assert abs(int(cleaned[19, 30, 0]) - int(cleaned[19, 30, 1])) < 40


def test_bg_remove_fb_unmix_adaptive_guided_and_ghost_purge():
    import numpy as np

    from app.core.bg_remove import _purge_ghost_islands, _refine_alpha_edges, defringe_edges

    # 1. True F+B linear unmixing strips bright blue sky halo from dark hair edge pixel
    # Solid dark hair [30, 20, 20], blue sky bg [100, 180, 255], edge pixel alpha=0.5 -> C = [65, 100, 137]
    rgba = np.zeros((32, 32, 4), dtype=np.uint8)
    rgba[:, :15] = [30, 20, 20, 255]     # Solid foreground
    rgba[:, 17:] = [100, 180, 255, 0]    # Transparent background carrying sky color
    rgba[:, 15:17] = [65, 100, 137, 128] # Contaminated 50% alpha edge
    clean = defringe_edges(rgba, strength=0.9)
    # Blue channel on edge pixel should drop dramatically toward foreground (20) away from sky (137)
    assert int(clean[16, 15, 2]) < 70, f"Expected blue halo unmixed, got {clean[16, 15]}"

    # 2. Ghost-blob purge removes faint floating haze island while keeping solid main subject
    alpha = np.zeros((100, 100), dtype=np.uint8)
    alpha[20:80, 20:80] = 255  # Main subject
    alpha[5:9, 5:9] = 90       # Detached faint 4x4 ghost blob in corner
    purged_a, count = _purge_ghost_islands(alpha)
    assert count >= 1
    assert int(purged_a[6, 6]) == 0
    assert int(purged_a[50, 50]) == 255

    # 3. Resolution-adaptive guided filter runs cleanly without shape/dtype errors
    rgb = rgba[:, :, :3]
    ref = _refine_alpha_edges(rgb, rgba[:, :, 3])
    assert ref.shape == (32, 32) and ref.dtype == np.uint8


def test_zero_residue_cutout_to_vector_and_enclosed_gaps():
    import numpy as np

    from app.core.bg_remove import (
        _auto_classify_subject_type,
        _clean_enclosed_bg_gaps,
        _local_hair_and_affinity_refine,
    )
    from app.core.vectorize import _postprocess_svg

    # 1. Subject type classifier distinguishes flat graphic from noisy photo
    flat_logo = np.full((128, 128, 3), [255, 255, 255], dtype=np.uint8)
    flat_logo[32:96, 32:96] = [20, 80, 220]
    assert _auto_classify_subject_type(flat_logo) == "graphic"

    rng = np.random.default_rng(42)
    photo = rng.integers(0, 256, size=(128, 128, 3), dtype=np.uint8)
    assert _auto_classify_subject_type(photo) == "photo"

    # 2. Enclosed background gap cleaner punches out missed sky/studio pocket inside a ring subject
    scene = np.full((100, 100, 3), [245, 245, 250], dtype=np.uint8)
    scene[20:80, 20:80] = [30, 30, 40]       # Dark ring outer
    scene[40:60, 40:60] = [245, 245, 250]    # Missed enclosed background pocket matching exterior
    alpha = np.zeros((100, 100), dtype=np.uint8)
    alpha[20:80, 20:80] = 255                # AI missed the interior hole!
    punched_a, n_punched = _clean_enclosed_bg_gaps(scene, alpha)
    assert n_punched >= 1
    assert int(punched_a[50, 50]) == 0
    assert int(punched_a[25, 25]) == 255

    # 3. Color-affinity refine suppresses uncertain background-colored fog along edge
    rgb_e = np.zeros((32, 32, 3), dtype=np.uint8)
    rgb_e[:, :14] = [20, 20, 20]
    rgb_e[:, 14:] = [240, 240, 240]
    a_e = np.zeros((32, 32), dtype=np.uint8)
    a_e[:, :14] = 255
    a_e[:, 14:17] = 110  # Background-colored fog leaking into edge
    ref_a = _local_hair_and_affinity_refine(rgb_e, a_e, is_graphic=True)
    assert int(ref_a[16, 15]) < 55

    # 4. Any-color full-canvas backdrop wrapper stripped when input had transparency
    svg_wrap = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<path fill="#1a1a1a" d="M 0 0 L 100 0 L 100 100 L 0 100 Z"/>'
        '<path fill="#ff0000" d="M 25 25 L 75 25 L 75 75 L 25 75 Z"/>'
        '</svg>'
    )
    cleaned_svg, pinfo = _postprocess_svg(svg_wrap, 100, 100, 100, 100, strip_white_backdrop=True)
    assert pinfo["backdrop_stripped"] is True
    assert "#1a1a1a" not in cleaned_svg and "#ff0000" in cleaned_svg
