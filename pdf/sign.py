"""Stamp a visual signature (text+date or PNG image) on a PDF. It is not a cryptographic signature."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_name
from file_picker import select_files
from operations import DEFAULT_SIGNATURE_FONT, SIGNATURE_FONTS, SIGNATURE_POSITIONS, sign_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="PDF de entrada (opcional)")
    parser.add_argument("output", type=output_name, help="nome do PDF em Downloads")
    parser.add_argument("--text", default="", help="texto da assinatura, ex.: o seu nome")
    parser.add_argument(
        "--font", choices=tuple(SIGNATURE_FONTS), default=DEFAULT_SIGNATURE_FONT,
        help="fonte da assinatura em texto (padrão: %(default)s)",
    )
    parser.add_argument("--image", type=Path, default=None, help="caminho de uma imagem PNG da assinatura")
    parser.add_argument(
        "--position", choices=SIGNATURE_POSITIONS, default=SIGNATURE_POSITIONS[0],
        help="onde assinar (padrão: %(default)s)",
    )
    parser.add_argument("--pages", default="", help="páginas a assinar, ex.: 1, 2-3, 6 (padrão: todas)")
    args = parser.parse_args()
    if not args.image and not args.text.strip():
        parser.error("informe --text ou --image")
    source = args.input or select_files(parser)[0]
    output = sign_pdf(
        source, args.output, args.text, args.position, args.pages,
        font_name=args.font, image_path=args.image,
    )
    print(f"Arquivo salvo em: {output}")


if __name__ == "__main__":
    main()
