"""Desktop application shell facade (Win32 splash screen and pywebview bridge)."""

from __future__ import annotations

from easyfiles import ensure_legacy_paths

ensure_legacy_paths()

import splash  # noqa: E402
import webapp  # noqa: E402

__all__ = ["splash", "webapp"]
