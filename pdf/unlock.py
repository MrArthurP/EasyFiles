"""Remove the password of a PDF; the password is entered securely at the terminal."""

import argparse
import sys
from getpass import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import unlock_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = unlock_pdf(source, args.output, getpass("Senha do PDF: "))
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
