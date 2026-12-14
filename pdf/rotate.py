"""Rotate every page in a PDF by 90, 180, or 270 degrees clockwise."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import rotate_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument(
        "--degrees",
        type=int,
        choices=(90, 180, 270),
        default=90,
        help="graus no sentido horário (padrão: 90)",
    )
    parser.add_argument("--pages", default="", help="páginas a girar, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = rotate_pdf(source, args.output, args.degrees, args.pages)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
