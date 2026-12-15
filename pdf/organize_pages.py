"""Reorder the pages of a PDF; pages that are not listed are dropped."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import organize_pages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("--order", required=True, help="nova ordem das páginas, ex.: 3, 1, 2-4 (5-1 inverte)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = organize_pages(source, args.output, args.order)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
