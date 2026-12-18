"""User preferences for the tray app, saved as JSON in %APPDATA%\\EasyFiles."""

import json
import os
from pathlib import Path

DEFAULT_ICON_SIZE = 88
MIN_ICON_SIZE = 48
MAX_ICON_SIZE = 96

DEFAULT_TEXT_SIZE = 13
MIN_TEXT_SIZE = 11
MAX_TEXT_SIZE = 16

_NUMERIC_BOUNDS: dict[str, tuple[int, int, int]] = {
    "icon_size": (MIN_ICON_SIZE, MAX_ICON_SIZE, DEFAULT_ICON_SIZE),
    "text_size": (MIN_TEXT_SIZE, MAX_TEXT_SIZE, DEFAULT_TEXT_SIZE),
}

DEFAULTS: dict[str, bool | int] = {
    "window_animation": True,
    "icon_appear_animation": True,
    "icon_hover_animation": True,
    "tooltip_typing_animation": True,
    "icon_size": DEFAULT_ICON_SIZE,
    "text_size": DEFAULT_TEXT_SIZE,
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


def clamp_icon_size(value: int) -> int:
    return max(MIN_ICON_SIZE, min(MAX_ICON_SIZE, value))


def clamp_text_size(value: int) -> int:
    return max(MIN_TEXT_SIZE, min(MAX_TEXT_SIZE, value))


def _clamp_numeric(key: str, value: int | float) -> int:
    low, high, _default = _NUMERIC_BOUNDS[key]
    return max(low, min(high, round(value)))


def load() -> dict[str, bool | int]:
    settings = dict(DEFAULTS)
    data = _read_raw()
    for key, default in DEFAULTS.items():
        raw = data.get(key)
        if isinstance(default, bool):
            if isinstance(raw, bool):
                settings[key] = raw
        elif isinstance(raw, (int, float)) and not isinstance(raw, bool):
            settings[key] = _clamp_numeric(key, raw)
    return settings


def _write(data: dict) -> None:
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass  # the app keeps working with the in-memory setting


def save(settings: dict[str, bool | int]) -> None:
    # Merge with the stored file so other keys (such as the download folder) are kept.
    data = _read_raw()
    for key, value in settings.items():
        if key in _NUMERIC_BOUNDS and isinstance(value, (int, float)) and not isinstance(value, bool):
            data[key] = _clamp_numeric(key, value)
        else:
            data[key] = value
    _write(data)


def download_dir() -> Path | None:
    """Folder chosen in the settings screen, or None to use the system Downloads folder."""
    value = _read_raw().get("downloads_dir")
    return Path(value) if isinstance(value, str) and value else None


def set_download_dir(folder: Path) -> None:
    data = _read_raw()
    data["downloads_dir"] = str(folder)
    _write(data)
