"""Combine multiple PDF files into one."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import merge_pdfs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("inputs", nargs="*", type=Path, help="PDFs na ordem desejada (opcional)")
    args = parser.parse_args()

    output = merge_pdfs(args.inputs or select_files(parser, multiple=True), args.output)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
