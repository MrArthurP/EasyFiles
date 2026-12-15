"""Crop margins from the pages of a PDF."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import crop_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument(
        "--margins", type=float, nargs=4, metavar=("ESQ", "DIR", "SUP", "INF"), required=True,
        help="margens a cortar, em mm: esquerda direita superior inferior",
    )
    parser.add_argument("--pages", default="", help="páginas a recortar, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = crop_pdf(source, args.output, tuple(args.margins), args.pages)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
