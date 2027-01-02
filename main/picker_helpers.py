"""Reusable file-picker formatting, drive enumeration, PNG previews, and LRU PDF render cache."""

from __future__ import annotations

import base64
import ctypes
import io
import os
import threading
from collections import OrderedDict
from pathlib import Path

from PIL import Image

_PDF_RENDER_CACHE_MAX = 40
_pdf_render_cache: "OrderedDict[tuple, dict]" = OrderedDict()
_pdf_render_cache_lock = threading.Lock()


def _pdf_cache_get(key: tuple) -> dict | None:
    with _pdf_render_cache_lock:
        hit = _pdf_render_cache.get(key)
        if hit is not None:
            _pdf_render_cache.move_to_end(key)
            return hit
    return None


def _pdf_cache_put(key: tuple, value: dict) -> None:
    with _pdf_render_cache_lock:
        _pdf_render_cache[key] = value
        _pdf_render_cache.move_to_end(key)
        while len(_pdf_render_cache) > _PDF_RENDER_CACHE_MAX:
            _pdf_render_cache.popitem(last=False)


def _format_file_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.0f} KB"
    if num_bytes < 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB".replace(".", ",")
    return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB".replace(".", ",")


def _windows_drives() -> list[dict[str, str]]:
    if os.name != "nt":
        return [{"label": "Raiz (/)", "path": "/", "icon": "hard-drive"}]
    drives: list[dict[str, str]] = []
    try:
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for idx in range(26):
            if bitmask & (1 << idx):
                letter = chr(ord("A") + idx)
                root = f"{letter}:\\"
                if os.path.exists(root):
                    drives.append({"label": f"Unidade ({letter}:)", "path": root, "icon": "hard-drive"})
    except Exception:
        if os.path.exists("C:\\"):
            drives.append({"label": "Unidade (C:)", "path": "C:\\", "icon": "hard-drive"})
    return drives


def _png_preview_data_url(path: Path) -> str:
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        if max(rgba.size) > 600:
            rgba.thumbnail((600, 600), Image.LANCZOS)
        buffer = io.BytesIO()
        rgba.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
