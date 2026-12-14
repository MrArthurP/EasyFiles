"""Encrypt a PDF with a password entered securely at the terminal."""

import argparse
import sys
from getpass import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import protect_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    password = getpass("Senha para proteger o PDF: ")
    if not password:
        parser.error("a senha não pode estar vazia")
    if password != getpass("Confirme a senha: "):
        parser.error("as senhas não coincidem")

    output = protect_pdf(source, args.output, password)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
