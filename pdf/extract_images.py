"""Extract the pictures embedded in a PDF (not page renderings) into a folder."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from extraction import IMAGE_FORMATS
from file_picker import select_files
from operations import extract_images


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome da pasta em Downloads")
    parser.add_argument("--format", choices=IMAGE_FORMATS, default=IMAGE_FORMATS[0], help="padrão: %(default)s")
    parser.add_argument("--pages", default="", help="páginas a procurar, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = extract_images(source, args.output, args.format, args.pages)
    print(f"Pasta salva em: {output}")


if __name__ == "__main__":
    main()
