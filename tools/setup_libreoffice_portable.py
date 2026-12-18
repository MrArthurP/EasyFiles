"""Download and extract a portable LibreOffice copy for EasyFiles without installing it as a Windows app."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "convert"))
import portable_libreoffice  # noqa: E402


def install_portable(destination: Path, msi_path: Path | None = None) -> Path:
    def report(message: str, _percent: int | None) -> None:
        print(message)

    return portable_libreoffice.install_portable(destination, msi_path=msi_path, progress=report)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara o LibreOffice portátil para o EasyFiles em segundo plano.")
    parser.add_argument(
        "--dest",
        type=Path,
        default=None,
        help="Pasta de destino (padrão: %%LOCALAPPDATA%%\\EasyFiles\\libreoffice).",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Extrair em tools\\libreoffice dentro da pasta do projeto.",
    )
    parser.add_argument(
        "--msi",
        type=Path,
        default=None,
        help="Usar um arquivo LibreOffice*.msi já baixado localmente.",
    )
    args = parser.parse_args()
    dest = (
        Path(__file__).resolve().parent / "libreoffice"
        if args.local
        else (args.dest or portable_libreoffice.default_portable_dir())
    )
    path = install_portable(dest, msi_path=args.msi)
    print(f"LibreOffice portátil pronto em: {path.parent.parent}")


if __name__ == "__main__":
    main()
