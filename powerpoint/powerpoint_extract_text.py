"""Extract the text of each slide of a PowerPoint presentation (.pptx) into a .txt file."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from pptx_operations import extract_text

FILE_TYPES = [("Apresentações PowerPoint", "*.pptx"), ("Todos os arquivos", "*.*")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="apresentação .pptx de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do arquivo de texto em Downloads")
    args = parser.parse_args()
    source = args.input or select_files(parser, filetypes=FILE_TYPES)[0]
    output = extract_text(source, args.output)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
