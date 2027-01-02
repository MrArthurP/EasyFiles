"""EasyFiles package root (Phase 3A/3B architectural facade over legacy module folders).

Provides a clean, importable namespace (`easyfiles.core`, `easyfiles.formats`,
`easyfiles.conversions`, `easyfiles.pipeline`, `easyfiles.app`, `easyfiles.cli`)
while keeping all existing scripts, tests, and PyInstaller paths 100% compatible.
"""

from __future__ import annotations

import re

from easyfiles.core.paths import (
    ASSETS_DIR,
    LEGACY_DIRS,
    PROJECT_ROOT,
    PYPROJECT_PATH,
    TOOLS_DIR,
    UI_DIR,
    ensure_legacy_paths,
)

_VERSION_RE = re.compile(r'^\s*version\s*=\s*"([^"]+)"', re.MULTILINE)


def read_project_version(fallback: str = "1.6.3") -> str:
    """Read the canonical version from pyproject.toml (single source of truth)."""
    if not PYPROJECT_PATH.is_file():
        return fallback
    match = _VERSION_RE.search(PYPROJECT_PATH.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else fallback


ensure_legacy_paths()

__version__ = read_project_version()
__all__ = [
    "ASSETS_DIR",
    "LEGACY_DIRS",
    "PROJECT_ROOT",
    "PYPROJECT_PATH",
    "TOOLS_DIR",
    "UI_DIR",
    "__version__",
    "ensure_legacy_paths",
    "read_project_version",
]
