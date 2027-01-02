"""Shared EasyFiles infrastructure: catalog, settings, i18n, downloads, OCR, and updater."""

from __future__ import annotations

from easyfiles.core.paths import ensure_legacy_paths

ensure_legacy_paths()

import app_info  # noqa: E402
import app_settings as settings  # noqa: E402
import app_updater as updater  # noqa: E402
import catalog  # noqa: E402
import downloads  # noqa: E402
import extraction  # noqa: E402
import i18n  # noqa: E402
import page_ranges  # noqa: E402
import text_replace  # noqa: E402

__all__ = [
    "app_info",
    "catalog",
    "downloads",
    "extraction",
    "i18n",
    "page_ranges",
    "settings",
    "text_replace",
    "updater",
]
