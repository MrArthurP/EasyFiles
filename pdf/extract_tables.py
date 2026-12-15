"""Extract the tables of a PDF as .xlsx, .json or .csv (one file per table, in a folder)."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from extraction import TABLE_FORMATS
from file_picker import select_files
from operations import extract_tables


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do arquivo (ou da pasta, em csv) em Downloads")
    parser.add_argument("--format", choices=TABLE_FORMATS, default=TABLE_FORMATS[0], help="padrão: %(default)s")
    parser.add_argument("--pages", default="", help="páginas a procurar, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = extract_tables(source, args.output, args.format, args.pages)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
