"""Build the EasyFiles Windows installer (dist/EasyFiles-Setup-<version>.exe) via Inno Setup."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "main"))

from app_info import APP_VERSION  # noqa: E402


def find_iscc() -> Path:
    """Locate the Inno Setup 6 command-line compiler (ISCC.exe)."""
    override = os.environ.get("INNO_SETUP_COMPILER", "").strip()
    if override and Path(override).is_file():
        return Path(override)

    in_path = shutil.which("iscc") or shutil.which("ISCC")
    if in_path:
        return Path(in_path)

    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "Compilador Inno Setup 6 (ISCC.exe) não encontrado. "
        "Instale com: winget install JRSoftware.InnoSetup"
    )


def build_installer(*, rebuild_exe: bool = False) -> Path:
    """Compile dist/EasyFiles-Setup-<version>.exe and return its path."""
    exe_path = ROOT / "dist" / "easyfiles.exe"
    if rebuild_exe or not exe_path.is_file():
        spec_path = ROOT / "easyfiles.spec"
        subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--noconfirm", str(spec_path)],
            cwd=str(ROOT),
            check=True,
        )
    if not exe_path.is_file():
        raise FileNotFoundError(f"Executável não encontrado: {exe_path}")

    iscc = find_iscc()
    iss_path = ROOT / "tools" / "easyfiles.iss"
    subprocess.run(
        [str(iscc), f"/DAppVersion={APP_VERSION}", str(iss_path)],
        cwd=str(ROOT),
        check=True,
    )
    setup_path = ROOT / "dist" / f"EasyFiles-Setup-{APP_VERSION}.exe"
    if not setup_path.is_file():
        raise FileNotFoundError(f"Instalador não encontrado após compilação: {setup_path}")
    return setup_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera o instalador Windows do EasyFiles.")
    parser.add_argument(
        "--rebuild-exe",
        action="store_true",
        help="Recompila dist/easyfiles.exe com PyInstaller antes de gerar o instalador.",
    )
    args = parser.parse_args(argv)
    output = build_installer(rebuild_exe=args.rebuild_exe)
    print(f"Instalador gerado em: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
