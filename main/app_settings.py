"""User preferences for the tray app, saved as JSON in %APPDATA%\\EasyFiles."""

import json
import os
from pathlib import Path

DEFAULTS: dict[str, bool] = {
    "window_animation": True,
    "icon_appear_animation": True,
    "icon_hover_animation": True,
    "tooltip_typing_animation": True,
}


def settings_path() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home())
    return base / "EasyFiles" / "settings.json"


def _read_raw() -> dict:
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load() -> dict[str, bool]:
    settings = dict(DEFAULTS)
    data = _read_raw()
    for key in DEFAULTS:
        if isinstance(data.get(key), bool):
            settings[key] = data[key]
    return settings


def _write(data: dict) -> None:
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass  # the app keeps working with the in-memory setting


def save(settings: dict[str, bool]) -> None:
    # Merge with the stored file so other keys (such as the download folder) are kept.
    data = _read_raw()
    data.update(settings)
    _write(data)


def download_dir() -> Path | None:
    """Folder chosen in the settings screen, or None to use the system Downloads folder."""
    value = _read_raw().get("downloads_dir")
    return Path(value) if isinstance(value, str) and value else None


def set_download_dir(folder: Path) -> None:
    data = _read_raw()
    data["downloads_dir"] = str(folder)
    _write(data)
