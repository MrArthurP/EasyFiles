"""Compare the text of two PDFs and save an HTML page that highlights the differences."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import compare_pdfs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=output_name, help="nome da página HTML em Downloads")
    parser.add_argument("inputs", nargs="*", type=Path, help="os 2 PDFs a comparar (opcional)")
    args = parser.parse_args()
    inputs = args.inputs or select_files(parser, multiple=True)
    if len(inputs) != 2:
        parser.error("informe exatamente 2 arquivos PDF")
    output = compare_pdfs(inputs[0], inputs[1], args.output)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
