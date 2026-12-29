from __future__ import annotations

from typing import Any

import httpx


async def check_ollama_status(base_url: str = "http://localhost:11434") -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            r = await client.get(f"{base_url.rstrip('/')}/api/tags")
            if r.status_code == 200:
                models = [m.get("name") for m in r.json().get("models", [])]
                return {"available": True, "url": base_url, "models": models}
    except Exception:
        pass
    return {"available": False, "url": base_url, "models": []}


def suggest_seo_filename(original_name: str, category: str, steps: list[str]) -> str:
    stem = original_name.rsplit(".", 1)[0].lower()
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in stem).strip("-")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    suffix = "-".join(steps[:3]) if steps else category
    return f"{cleaned or 'onlymage'}-{suffix}".strip("-")
