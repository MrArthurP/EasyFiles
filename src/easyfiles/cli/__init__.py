"""Unified CLI launcher registry over EasyFiles standalone command-line scripts."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

from easyfiles.core.paths import PROJECT_ROOT, ensure_legacy_paths

CLI_SCRIPTS: dict[str, Path] = {
    # PDF
    "pdf-merge": PROJECT_ROOT / "pdf" / "merge.py",
    "pdf-split": PROJECT_ROOT / "pdf" / "split.py",
    "pdf-rotate": PROJECT_ROOT / "pdf" / "rotate.py",
    "pdf-compress": PROJECT_ROOT / "pdf" / "compress.py",
    "pdf-repair": PROJECT_ROOT / "pdf" / "repair.py",
    "pdf-ocr": PROJECT_ROOT / "pdf" / "ocr.py",
    "pdf-sign": PROJECT_ROOT / "pdf" / "sign.py",
    "pdf-redact": PROJECT_ROOT / "pdf" / "redact.py",
    "pdf-crop": PROJECT_ROOT / "pdf" / "crop.py",
    "pdf-compare": PROJECT_ROOT / "pdf" / "compare.py",
    "pdf-protect": PROJECT_ROOT / "pdf" / "protect.py",
    "pdf-unlock": PROJECT_ROOT / "pdf" / "unlock.py",
    "pdf-page-numbers": PROJECT_ROOT / "pdf" / "add_page_numbers.py",
    "pdf-watermark": PROJECT_ROOT / "pdf" / "add_watermark.py",
    "pdf-organize": PROJECT_ROOT / "pdf" / "organize_pages.py",
    "pdf-remove-pages": PROJECT_ROOT / "pdf" / "remove_pages.py",
    "pdf-extract-pages": PROJECT_ROOT / "pdf" / "extract_pages.py",
    "pdf-extract-text": PROJECT_ROOT / "pdf" / "extract_text.py",
    "pdf-extract-tables": PROJECT_ROOT / "pdf" / "extract_tables.py",
    "pdf-extract-images": PROJECT_ROOT / "pdf" / "extract_images.py",
    # Word
    "word-add-page-numbers": PROJECT_ROOT / "word" / "word_add_page_numbers.py",
    "word-extract-images": PROJECT_ROOT / "word" / "word_extract_images.py",
    "word-extract-tables": PROJECT_ROOT / "word" / "word_extract_tables.py",
    "word-extract-text": PROJECT_ROOT / "word" / "word_extract_text.py",
    "word-replace-text": PROJECT_ROOT / "word" / "word_replace_text.py",
    # PowerPoint
    "ppt-extract-images": PROJECT_ROOT / "powerpoint" / "powerpoint_extract_images.py",
    "ppt-extract-tables": PROJECT_ROOT / "powerpoint" / "powerpoint_extract_tables.py",
    "ppt-extract-text": PROJECT_ROOT / "powerpoint" / "powerpoint_extract_text.py",
    "ppt-remove-notes": PROJECT_ROOT / "powerpoint" / "powerpoint_remove_notes.py",
    "ppt-replace-text": PROJECT_ROOT / "powerpoint" / "powerpoint_replace_text.py",
    # Conversions & Pipeline
    "convert-images": PROJECT_ROOT / "convert" / "convert_images.py",
    "run-pipeline": PROJECT_ROOT / "pipeline" / "run_pipeline.py",
}


def run_cli(command: str, argv: list[str] | None = None) -> None:
    """Execute one of the registered CLI commands by name."""
    script = CLI_SCRIPTS.get(command)
    if script is None or not script.is_file():
        available = ", ".join(sorted(CLI_SCRIPTS))
        raise SystemExit(f"Comando desconhecido: {command!r}. Disponíveis: {available}")
    ensure_legacy_paths()
    old_argv = sys.argv
    sys.argv = [str(script), *(argv or [])]
    try:
        runpy.run_path(str(script), run_name="__main__")
    finally:
        sys.argv = old_argv


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "list"):
        print("Comandos CLI do EasyFiles:")
        for key in sorted(CLI_SCRIPTS):
            print(f"  {key}")
        return 0
    run_cli(args[0], args[1:])
    return 0


__all__ = ["CLI_SCRIPTS", "main", "run_cli"]
