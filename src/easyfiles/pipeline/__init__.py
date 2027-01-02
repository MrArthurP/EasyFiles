"""Pipeline Studio engine facade."""

from __future__ import annotations

from easyfiles import ensure_legacy_paths

ensure_legacy_paths()

import pipeline_engine as engine  # noqa: E402

__all__ = ["engine"]
