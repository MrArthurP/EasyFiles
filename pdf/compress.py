"""Reduce the size of a PDF (optimizes the structure and downsamples images)."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import COMPRESSION_LEVELS, compress_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument(
        "--level", choices=tuple(COMPRESSION_LEVELS), default="Recomendada",
        help="Baixa mantém as imagens; Extrema reduz mais a qualidade (padrão: Recomendada)",
    )
    args = parser.parse_args()
    source = args.input or select_files(parser)[0]
    output = compress_pdf(source, args.output, args.level)
    print(f"Arquivo salvo em: {output} ({source.stat().st_size} -> {output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
