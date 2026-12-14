"""Save each page of a PDF as a separate PDF file."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import split_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output_dir", type=output_name, help="nome da pasta em Downloads")
    parser.add_argument("--pages", default="", help="páginas a dividir, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()

    source = args.input or select_files(parser)[0]
    output_dir = split_pdf(source, args.output_dir, args.pages)
    print(f"Arquivos salvos em: {output_dir}")


if __name__ == "__main__":
    main()
