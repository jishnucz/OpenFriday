"""Select an installed local Qwen model without downloading or using cloud tags."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

import httpx

DEFAULT = "qwen3.5:2b"
VISION = (DEFAULT, "qwen3.5:4b")
CHAT = (*VISION, "qwen3:4b", "qwen3:1.7b")
_CLIENT = httpx.Client(trust_env=False)  # reused: a new client costs ~1 s on Windows


def ollama_url() -> str:
    host = os.getenv("OLLAMA_HOST", "").strip().rstrip("/") or "localhost:11434"
    return host if "://" in host else f"http://{host}"


def is_loopback(url: str) -> bool:
    return urlsplit(url).hostname in ("localhost", "127.0.0.1", "::1")


def select_model(url: str, *, vision: bool = False) -> str:
    # Respect explicit configuration even if the selected model needs a pull.
    key = "FRIDAY_VISION_MODEL" if vision else "OMNIROUTE_LOCAL_FALLBACK"
    pinned = os.getenv(key, "").strip()
    if pinned:
        return pinned
    if not is_loopback(url):
        return DEFAULT
    try:
        response = _CLIENT.get(f"{url}/api/tags", timeout=2)
        response.raise_for_status()
        tags = response.json()
        if not isinstance(tags, dict) or not isinstance(tags.get("models"), list):
            return DEFAULT
        installed = {
            item["name"]
            for item in tags["models"]
            if isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and not item.get("remote_host")
            and not item.get("remote_model")
        }
    except (httpx.HTTPError, ValueError):
        return DEFAULT
    choices = VISION if vision else CHAT
    return next((name for name in choices if name in installed), DEFAULT)
