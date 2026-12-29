from __future__ import annotations

from typing import Any

# Commercial-safe MIT models are the default; non-commercial models are clearly flagged.
MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "u2netp",
        "name": "U²-Netp (Lite & Cepat)",
        "category": "cutout",
        "license": "Apache-2.0",
        "commercial_safe": True,
        "profile": "lite",
        "size_mb": 4.6,
        "input_size": 320,
        "description": "Ultra-ringan & cepat di semua CPU/laptop. Cocok untuk objek sederhana dan preview instan.",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
        "filename": "u2netp.onnx",
    },
    {
        "id": "silueta",
        "name": "Silueta (Produk Ringan)",
        "category": "cutout",
        "license": "Apache-2.0",
        "commercial_safe": True,
        "profile": "lite",
        "size_mb": 44.0,
        "input_size": 320,
        "description": "Akurasi lebih rapi daripada u2netp dengan ukuran tetap ringan.",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/silueta.onnx",
        "filename": "silueta.onnx",
    },
    {
        "id": "isnet-general-use",
        "name": "IS-Net General Use (Seimbang)",
        "category": "cutout",
        "license": "Apache-2.0",
        "commercial_safe": True,
        "profile": "standard",
        "size_mb": 178.0,
        "input_size": 1024,
        "description": "Resolusi 1024px tajam untuk produk, ilustrasi, & objek umum.",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx",
        "filename": "isnet-general-use.onnx",
    },
    {
        "id": "birefnet-general-lite",
        "name": "BiRefNet General Lite (Pro MIT)",
        "category": "cutout",
        "license": "MIT",
        "commercial_safe": True,
        "profile": "standard",
        "size_mb": 214.0,
        "input_size": 1024,
        "description": "Pemenang struktur tajam & produk e-commerce. 100% aman komersial (MIT).",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx",
        "filename": "birefnet-general-lite.onnx",
    },
    {
        "id": "birefnet-general",
        "name": "BiRefNet General Full (Ultra Detail)",
        "category": "cutout",
        "license": "MIT",
        "commercial_safe": True,
        "profile": "full",
        "size_mb": 928.0,
        "input_size": 1024,
        "description": "Akurasi tertinggi untuk objek rumit & rambut halus. Direkomendasikan GPU NVIDIA/CUDA.",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-epoch_244.onnx",
        "filename": "birefnet-general.onnx",
    },
    {
        "id": "ben2-base",
        "name": "BEN2 Base (Spesialis Rambut & Bulu)",
        "category": "cutout",
        "license": "MIT",
        "commercial_safe": True,
        "profile": "full",
        "size_mb": 223.0,
        "input_size": 1024,
        "description": "Refiner khusus rambut kusut & bulu hewan. 100% MIT — aman komersial.",
        "url": "https://huggingface.co/PramaLLC/BEN2/resolve/main/BEN2_Base.onnx",
        "filename": "ben2-base.onnx",
    },
    {
        "id": "bria-rmbg-2.0",
        "name": "Bria RMBG 2.0 (Opsional Non-Komersial)",
        "category": "cutout",
        "license": "CC-BY-NC 4.0 (Non-Commercial)",
        "commercial_safe": False,
        "profile": "optional",
        "size_mb": 220.0,
        "input_size": 1024,
        "description": "Kontrol halo sangat baik, TETAPI lisensi non-komersial. Hanya untuk pemakaian pribadi/riset.",
        "url": "https://huggingface.co/briaai/RMBG-2.0/resolve/main/onnx/model.onnx",
        "filename": "bria-rmbg-2.0.onnx",
    },
]


def get_model_entry(model_id: str) -> dict[str, Any] | None:
    for m in MODEL_CATALOG:
        if m["id"] == model_id:
            return m
    return None
