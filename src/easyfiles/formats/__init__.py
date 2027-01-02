"""Domain-oriented format modules: PDF, Office, images, e-mail, text/data, and references."""

from __future__ import annotations

from easyfiles import ensure_legacy_paths

ensure_legacy_paths()

import anonymizer as pdf_anonymizer  # noqa: E402
import docx_operations as word  # noqa: E402
import docx_viewer as word_viewer  # noqa: E402
import eml_operations as email  # noqa: E402
import excel_operations as excel  # noqa: E402
import formatters as text_data  # noqa: E402
import image_ops as images  # noqa: E402
import operations as pdf  # noqa: E402
import pptx_operations as powerpoint  # noqa: E402
import pptx_viewer as powerpoint_viewer  # noqa: E402
import references  # noqa: E402

__all__ = [
    "email",
    "excel",
    "images",
    "pdf",
    "pdf_anonymizer",
    "powerpoint",
    "powerpoint_viewer",
    "references",
    "text_data",
    "word",
    "word_viewer",
]
