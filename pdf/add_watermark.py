"""Overlay a text or PNG watermark on selected pages of a PDF."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import (
    DEFAULT_WATERMARK_FONT,
    TEXT_FONTS,
    WATERMARK_PATTERNS,
    WATERMARK_POSITIONS,
    add_watermark,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("--text", default="", help="Texto da marca d'água")
    parser.add_argument("--image", type=Path, default=None, help="Caminho de uma imagem PNG")
    parser.add_argument("--pattern", choices=WATERMARK_PATTERNS, default=WATERMARK_PATTERNS[0], help="padrão")
    parser.add_argument("--position", choices=WATERMARK_POSITIONS, default=WATERMARK_POSITIONS[0], help="posição fixa")
    parser.add_argument("--font", choices=tuple(TEXT_FONTS), default=DEFAULT_WATERMARK_FONT, help="fonte do texto")
    parser.add_argument("--size", type=int, default=36, help="tamanho do texto (12 a 96, padrão: 36)")
    parser.add_argument("--opacity", type=int, default=35, help="opacidade em %% (5 a 100, padrão: 35)")
    parser.add_argument("--pages", default="", help="páginas com marca, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    if not args.image and not args.text.strip():
        parser.error("informe --text ou --image")
    source = args.input or select_files(parser)[0]
    output = add_watermark(
        source, args.output, args.text, args.pages,
        pattern=args.pattern, position=args.position, font_name=args.font,
        font_size=args.size, opacity=args.opacity, image_path=args.image,
    )
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
