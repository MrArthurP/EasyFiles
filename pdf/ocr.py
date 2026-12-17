"""Add a searchable, selectable OCR text layer to scanned PDFs."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import OCR_MODES, ocr_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument(
        "--mode", choices=OCR_MODES, default=OCR_MODES[0],
        help=f"como tratar páginas com texto existente (padrão: {OCR_MODES[0]})",
    )
    parser.add_argument("--pages", default="", help="páginas a processar, ex.: '1, 2-3, 6' (vazio = todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = ocr_pdf(source, args.output, args.mode, args.pages)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
