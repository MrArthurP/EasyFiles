"""Convert one or more images into a single PDF."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from conversions import images_to_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("images", nargs="*", type=Path, help="Imagens na ordem desejada (opcional)")
    args = parser.parse_args()
    images = args.images or select_files(parser, images=True, multiple=True)
    output = images_to_pdf(images, args.output)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
