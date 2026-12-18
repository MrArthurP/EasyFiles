"""Add page numbers to selected pages in a PDF."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import DEFAULT_NUMBER_FONT, PAGE_NUMBER_POSITIONS, TEXT_FONTS, add_page_numbers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("--pages", default="", help="páginas a numerar, ex.: 1, 2-3, 6 (padrão: todas)")
    parser.add_argument("--position", choices=PAGE_NUMBER_POSITIONS, default=PAGE_NUMBER_POSITIONS[0], help="posição")
    parser.add_argument("--font", choices=tuple(TEXT_FONTS), default=DEFAULT_NUMBER_FONT, help="fonte do número")
    parser.add_argument("--size", type=int, default=10, help="tamanho da fonte (8 a 24, padrão: 10)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = add_page_numbers(source, args.output, args.pages, args.position, args.font, args.size)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
