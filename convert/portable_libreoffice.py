"""On-demand portable LibreOffice downloader/extractor for EasyFiles.

Extracts the official Windows MSI via ``msiexec /a`` into ``%LOCALAPPDATA%\\EasyFiles\\libreoffice``
without installing LibreOffice as a Windows application or requiring admin privileges.
"""

import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path
from typing import Callable

STABLE_INDEX_URL = "https://download.documentfoundation.org/libreoffice/stable/"
_INSTALL_LOCK = threading.Lock()
ProgressCallback = Callable[[str, int | None], None]


def default_portable_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        return Path(local_app_data) / "EasyFiles" / "libreoffice"
    return Path(__file__).resolve().parent.parent / "tools" / "libreoffice"


def _emit(progress: ProgressCallback | None, message: str, percent: int | None = None) -> None:
    if progress is not None:
        progress(message, percent)


def _latest_msi_url() -> tuple[str, str]:
    with urllib.request.urlopen(STABLE_INDEX_URL, timeout=30) as response:
        index_html = response.read().decode("utf-8", errors="replace")
    versions = re.findall(r'href="(\d+\.\d+\.\d+)/"', index_html)
    if not versions:
        raise RuntimeError("Não foi possível descobrir a versão mais recente do LibreOffice.")
    latest = sorted(versions, key=lambda ver: tuple(int(part) for part in ver.split(".")))[-1]
    folder_url = f"{STABLE_INDEX_URL}{latest}/win/x86_64/"
    with urllib.request.urlopen(folder_url, timeout=30) as response:
        files_html = response.read().decode("utf-8", errors="replace")
    match = re.search(r'href="(LibreOffice_[^"]+?_Win_(?:x86-64|x64)\.msi)"', files_html)
    if not match:
        raise RuntimeError(f"Instalador MSI não encontrado em {folder_url}")
    filename = match.group(1)
    return latest, f"{folder_url}{filename}"


def _download_file(url: str, target_path: Path, progress: ProgressCallback | None) -> None:
    with urllib.request.urlopen(url, timeout=60) as response, target_path.open("wb") as target:
        total_raw = response.headers.get("Content-Length")
        total = int(total_raw) if total_raw and total_raw.isdigit() else 0
        downloaded = 0
        last_pct = -1
        while True:
            chunk = response.read(262144)
            if not chunk:
                break
            target.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = min(99, int(downloaded * 100 / total))
                if pct != last_pct:
                    last_pct = pct
                    dl_mb = downloaded / (1024 * 1024)
                    tot_mb = total / (1024 * 1024)
                    _emit(
                        progress,
                        f"Baixando LibreOffice portátil (1ª vez)… {pct}% ({dl_mb:.0f} / {tot_mb:.0f} MB)",
                        pct,
                    )
            elif downloaded == len(chunk) or downloaded % (4 * 1024 * 1024) < len(chunk):
                dl_mb = downloaded / (1024 * 1024)
                _emit(progress, f"Baixando LibreOffice portátil (1ª vez)… {dl_mb:.0f} MB", None)


def install_portable(
    destination: Path,
    msi_path: Path | None = None,
    progress: ProgressCallback | None = None,
) -> Path:
    """Extract LibreOffice into ``destination`` and return the path to ``program/soffice.exe``."""
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        if msi_path is None:
            _emit(progress, "Localizando LibreOffice portátil…", None)
            version, url = _latest_msi_url()
            msi_file = temp_dir / f"libreoffice_{version}.msi"
            _emit(progress, f"Baixando LibreOffice {version} (1ª vez)…", 0)
            _download_file(url, msi_file, progress)
        else:
            msi_file = Path(msi_path).resolve()
            if not msi_file.is_file():
                raise FileNotFoundError(f"Arquivo MSI não encontrado: {msi_file}")

        stage_dir = temp_dir / "stage"
        stage_dir.mkdir()
        _emit(progress, "Extraindo LibreOffice em segundo plano…", None)
        result = subprocess.run(
            ["msiexec", "/a", str(msi_file), "/qn", f"TARGETDIR={stage_dir}"],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        soffice = next(stage_dir.rglob("soffice.exe"), None)
        if result.returncode != 0 or soffice is None:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Falha ao extrair o LibreOffice ({result.returncode}). {detail}")

        extracted_root = soffice.parent.parent
        destination = destination.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        staging_dest = destination.with_name(f"{destination.name}.tmp_{os.getpid()}")
        if staging_dest.exists():
            shutil.rmtree(staging_dest)
        shutil.move(str(extracted_root), str(staging_dest))
        if destination.exists():
            shutil.rmtree(destination)
        staging_dest.rename(destination)

    final_soffice = destination / "program" / "soffice.exe"
    if not final_soffice.is_file():
        raise RuntimeError(f"soffice.exe não encontrado após extração em {destination}")
    _emit(progress, "LibreOffice portátil pronto.", 100)
    return final_soffice


def ensure_libreoffice_portable(
    progress: ProgressCallback | None = None,
    destination: Path | None = None,
) -> str:
    """Return an existing portable ``soffice.exe`` or download and extract it once."""
    target = (destination or default_portable_dir()).resolve()
    existing = target / "program" / "soffice.exe"
    if existing.is_file():
        return str(existing)
    with _INSTALL_LOCK:
        if existing.is_file():
            return str(existing)
        return str(install_portable(target, progress=progress))
