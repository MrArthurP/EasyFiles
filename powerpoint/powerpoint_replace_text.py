"""Replace text in a PowerPoint presentation (.pptx), keeping the formatting."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from pptx_operations import replace_text

FILE_TYPES = [("Apresentações PowerPoint", "*.pptx"), ("Todos os arquivos", "*.*")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="apresentação .pptx de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome da apresentação em Downloads")
    parser.add_argument("--find", required=True, help="texto a procurar")
    parser.add_argument("--replace", default="", help="texto novo (padrão: apagar o texto encontrado)")
    args = parser.parse_args()
    source = args.input or select_files(parser, filetypes=FILE_TYPES)[0]
    output = replace_text(source, args.output, args.find, args.replace)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
