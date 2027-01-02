"""EasyFiles package root (Phase 3A architectural facade over legacy module folders).

Provides a clean, importable namespace (`easyfiles.core`, `easyfiles.formats`,
`easyfiles.conversions`, `easyfiles.pipeline`, `easyfiles.app`) while keeping
all existing scripts, tests, and PyInstaller paths 100% compatible.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_PACKAGE_ROOT = Path(__file__).resolve().parents[2]
_LEGACY_DIRS = ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline")
_VERSION_RE = re.compile(r'^\s*version\s*=\s*"([^"]+)"', re.MULTILINE)


def ensure_legacy_paths() -> Path:
    """Register legacy source folders on sys.path (idempotent) during incremental migration."""
    if str(_PACKAGE_ROOT) not in sys.path:
        sys.path.insert(0, str(_PACKAGE_ROOT))
    for folder in _LEGACY_DIRS:
        candidate = str(_PACKAGE_ROOT / folder)
        if candidate not in sys.path:
            sys.path.insert(0, candidate)
    return _PACKAGE_ROOT


def read_project_version(fallback: str = "1.6.3") -> str:
    """Read the canonical version from pyproject.toml (single source of truth)."""
    pyproject = _PACKAGE_ROOT / "pyproject.toml"
    if not pyproject.is_file():
        return fallback
    match = _VERSION_RE.search(pyproject.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else fallback


ensure_legacy_paths()

__version__ = read_project_version()
__all__ = ["__version__", "ensure_legacy_paths", "read_project_version"]
