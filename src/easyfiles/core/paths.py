"""Canonical repository path constants and idempotent legacy sys.path helper."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ASSETS_DIR = PROJECT_ROOT / "assets"
UI_DIR = PROJECT_ROOT / "ui"
TOOLS_DIR = PROJECT_ROOT / "tools"
PYPROJECT_PATH = PROJECT_ROOT / "pyproject.toml"
LEGACY_DIRS: tuple[str, ...] = ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline")


def ensure_legacy_paths() -> Path:
    """Register legacy source folders on sys.path (idempotent) during incremental migration."""
    root_str = str(PROJECT_ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    for folder in LEGACY_DIRS:
        candidate = str(PROJECT_ROOT / folder)
        if candidate not in sys.path:
            sys.path.insert(0, candidate)
    return PROJECT_ROOT
