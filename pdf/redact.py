"""Permanently anonymize sensitive data or selected texts from a PDF."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import DEFAULT_ANONYMIZE_ENTITIES, redact_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("--texts", default="", help="textos exatos a ocultar, separados por ;")
    parser.add_argument(
        "--entities",
        default=",".join(DEFAULT_ANONYMIZE_ENTITIES),
        help="tipos de dados sensíveis para anonimização automática (separados por vírgula)",
    )
    parser.add_argument("--pages", default="", help="páginas a processar, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = redact_pdf(source, args.output, args.texts, args.pages, entities=args.entities)
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
