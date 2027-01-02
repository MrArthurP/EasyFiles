"""Cross-format conversion facade, previews, PDF-to-DOCX polisher, and LibreOffice runtime."""

from __future__ import annotations

from easyfiles import ensure_legacy_paths

ensure_legacy_paths()

import conversions  # noqa: E402
import formatters  # noqa: E402
import image_ops  # noqa: E402
import pdf_docx_polish  # noqa: E402
import portable_libreoffice  # noqa: E402
import previews  # noqa: E402

__all__ = [
    "conversions",
    "formatters",
    "image_ops",
    "pdf_docx_polish",
    "portable_libreoffice",
    "previews",
]
