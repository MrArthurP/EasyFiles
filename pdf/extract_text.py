"""Extract text from every page of a PDF into a UTF-8 text file."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import extract_text as extract_pdf_text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do arquivo .txt em Downloads")
    parser.add_argument("--pages", default="", help="páginas a extrair, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = extract_pdf_text(source, args.output, args.pages)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
