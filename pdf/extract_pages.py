"""Extract pages of a PDF into a new PDF."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import extract_pages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("--pages", required=True, help="páginas a extrair, ex.: 1, 2-3, 6")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = extract_pages(source, args.output, args.pages)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
