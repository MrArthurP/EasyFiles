"""Check GitHub Releases for newer EasyFiles versions and download the Windows installer."""

import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from app_info import APP_VERSION

GITHUB_OWNER = "MrArthurP"
GITHUB_REPO = "EasyFiles"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"

_DIGITS_RE = re.compile(r"\d+")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def default_update_status(current_version: str = APP_VERSION) -> dict:
    """Return a clean baseline update-status payload."""
    return {
        "available": False,
        "checked": False,
        "current_version": current_version,
        "latest_version": "",
        "release_url": RELEASES_PAGE_URL,
        "installer_url": "",
        "installer_name": "",
    }


def parse_version(raw: str) -> tuple[int, ...]:
    """Parse version strings like ``v1.6.0`` or ``1.7.2`` into numeric tuples."""
    cleaned = str(raw or "").strip().lstrip("vV")
    core = cleaned.split("-", 1)[0].split("+", 1)[0]
    parts = [int(token) for token in _DIGITS_RE.findall(core)]
    return tuple(parts) if parts else (0,)


def is_newer_version(remote_version: str, current_version: str = APP_VERSION) -> bool:
    """Return True when ``remote_version`` is strictly newer than ``current_version``."""
    remote = parse_version(remote_version)
    current = parse_version(current_version)
    width = max(len(remote), len(current))
    return remote + (0,) * (width - len(remote)) > current + (0,) * (width - len(current))


def pick_installer_asset(assets: list[dict]) -> tuple[str, str]:
    """Choose the Windows setup .exe asset URL and filename from release assets."""
    fallback: tuple[str, str] = ("", "")
    for asset in assets or ():
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "").strip()
        url = str(asset.get("browser_download_url") or "").strip()
        if not name.lower().endswith(".exe") or not url.startswith("https://"):
            continue
        if "setup" in name.lower():
            return url, name
        if not fallback[0]:
            fallback = (url, name)
    return fallback


def check_for_update(current_version: str = APP_VERSION, *, timeout: float = 5.0) -> dict:
    """Query GitHub latest release cleanly; never raise on offline/network failure."""
    status = default_update_status(current_version)
    request = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={
            "User-Agent": f"EasyFiles/{current_version}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                return status
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return status

    if not isinstance(payload, dict) or payload.get("draft") or payload.get("prerelease"):
        return {**status, "checked": True}

    tag = str(payload.get("tag_name") or "").strip()
    release_name = str(payload.get("name") or "").strip()
    release_url = str(payload.get("html_url") or "").strip()
    if not release_url.startswith("https://"):
        release_url = RELEASES_PAGE_URL
    installer_url, installer_name = pick_installer_asset(payload.get("assets") or [])
    latest_version = tag.lstrip("vV")
    if parse_version(latest_version) == (0,):
        ver_match = re.search(r"v?(\d+\.\d+(?:\.\d+)*)", f"{installer_name} {release_name}")
        if ver_match:
            latest_version = ver_match.group(1)
    available = bool(latest_version) and is_newer_version(latest_version, current_version)
    return {
        "available": available,
        "checked": True,
        "current_version": current_version,
        "latest_version": latest_version,
        "release_url": release_url,
        "installer_url": installer_url,
        "installer_name": installer_name,
    }


def download_installer(
    url: str,
    filename: str = "",
    *,
    progress: Callable[[int | None], None] | None = None,
    timeout: float = 60.0,
) -> Path:
    """Download a release installer over HTTPS into the user's temporary EasyFiles folder."""
    if not str(url).startswith("https://"):
        raise ValueError("URL de atualização inválida.")
    safe_name = _SAFE_FILENAME_RE.sub("_", filename or "EasyFiles-Setup.exe").strip("._") or "EasyFiles-Setup.exe"
    if not safe_name.lower().endswith(".exe"):
        safe_name += ".exe"

    target_dir = Path(tempfile.gettempdir()) / "EasyFiles"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / safe_name

    request = urllib.request.Request(url, headers={"User-Agent": f"EasyFiles/{APP_VERSION}"})
    with urllib.request.urlopen(request, timeout=timeout) as response, target.open("wb") as out:
        total_raw = response.headers.get("Content-Length")
        total = int(total_raw) if total_raw and total_raw.isdigit() else 0
        downloaded = 0
        while True:
            chunk = response.read(65536)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if progress is not None:
                pct = min(99, int(downloaded * 100 / total)) if total > 0 else None
                progress(pct)
    if progress is not None:
        progress(100)
    return target


def launch_installer(installer_path: Path) -> None:
    """Start the downloaded Windows setup executable asynchronously."""
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([str(installer_path)], creationflags=flags)
    else:
        subprocess.Popen([str(installer_path)])
