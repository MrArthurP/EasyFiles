"""Collect runtime and build metadata for the Poppings About screen."""

import os
import platform
import re
import subprocess
import sys
from pathlib import Path

APP_NAME = "Poppings"
_DEFAULT_VERSION = "1.6.4"
_PYPROJECT_VERSION_RE = re.compile(r'^\s*version\s*=\s*"([^"]+)"', re.MULTILINE)


def _read_app_version() -> str:
    """Read APP_VERSION from pyproject.toml when running from source (single source of truth)."""
    roots = [Path(__file__).resolve().parent.parent]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass))
    for root in roots:
        pyproject = root / "pyproject.toml"
        if pyproject.is_file():
            try:
                match = _PYPROJECT_VERSION_RE.search(pyproject.read_text(encoding="utf-8"))
                if match:
                    return match.group(1).strip()
            except OSError:
                pass
    return _DEFAULT_VERSION


APP_VERSION = _read_app_version()
DEFAULT_LAST_UPDATED = "19/12/2026"


def _git_commit_info(root: Path) -> tuple[str, str] | None:
    if not (root / ".git").exists():
        return None
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%h|%cd", "--date=format:%d/%m/%Y"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    raw = result.stdout.strip()
    if "|" not in raw:
        return None
    short_hash, date_text = raw.split("|", 1)
    return short_hash.strip(), date_text.strip()


def _office_backend_status(conversions) -> str:
    try:
        libre = Path(conversions._libreoffice())
        if "Poppings" in libre.parts or "EasyFiles" in libre.parts:
            return "LibreOffice portátil pronto"
        return "LibreOffice instalado"
    except RuntimeError:
        if conversions.has_external_word_app():
            return "Office local detectado"
        return "Sob demanda (1º uso)"


def collect_app_info(
    *,
    root: Path,
    operations_count: int,
    categories_count: int,
    download_folder: str,
    viewer_mode: str,
    conversions,
) -> dict:
    commit_info = _git_commit_info(root)
    commit_hash = commit_info[0] if commit_info else ""
    last_updated = commit_info[1] if commit_info else DEFAULT_LAST_UPDATED
    runtime = "Executável (.exe)" if getattr(sys, "frozen", False) else f"Python {platform.python_version()}"
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "commit": commit_hash,
        "last_updated": last_updated,
        "operations_count": operations_count,
        "categories_count": categories_count,
        "runtime": runtime,
        "office_status": _office_backend_status(conversions),
        "ocr_engine": "RapidOCR + PyMuPDF",
        "viewer_mode": viewer_mode,
        "download_dir": download_folder,
    }
