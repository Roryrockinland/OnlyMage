---
name: onlymage
description: Use OnlyMage local MCP tools to inspect images, remove fake checkerboard backgrounds, remove image backgrounds to transparent PNG, upscale images to HD, vectorize logos/signatures to crisp SVG, add die-cut sticker borders with CUTLINE SVG and layered PSD, or batch process folders offline without external APIs.
---

# OnlyMage Agent Skill

Always follow this order for best visual results:
1. Call `inspect_local_image(image_path)` first to detect fake checkerboards, resolution, alpha channel, and recommended category.
2. If `fake_checkerboard.detected == true`, call `remove_checkerboard_tool` instead of standard AI cutout.
3. For photos, products, portraits, or hair, call `remove_background_tool` (`model="auto"` or `"birefnet-general-lite"` / `"ben2-base"`).
4. If resolution is low (`is_low_res == true`) or the user asks for HD, call `upscale_image_hd` before vectorizing or printing.
5. For logos, icons, typography, or signatures, call `vectorize_image_svg` (`preset="logo_flat"` with `vtracer`, or `preset="bw_sketch"` with `potrace`).
6. For stickers or print/cut workflows, call `add_sticker_outline(export_psd=True)`.
7. Always report the returned `qa.score`, any `qa.warnings`, and exact output file paths.
