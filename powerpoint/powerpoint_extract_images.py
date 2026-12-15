"""Extract the pictures of a PowerPoint presentation (.pptx) into a folder."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from extraction import IMAGE_FORMATS
from file_picker import select_files
from pptx_operations import extract_images

FILE_TYPES = [("Apresentações PowerPoint", "*.pptx"), ("Todos os arquivos", "*.*")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="apresentação .pptx de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome da pasta em Downloads")
    parser.add_argument("--format", choices=IMAGE_FORMATS, default=IMAGE_FORMATS[0], help="padrão: %(default)s")
    args = parser.parse_args()
    source = args.input or select_files(parser, filetypes=FILE_TYPES)[0]
    output = extract_images(source, args.output, args.format)
    print(f"Pasta salva em: {output}")


if __name__ == "__main__":
    main()
