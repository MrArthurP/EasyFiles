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


def load() -> dict[str, bool]:
    settings = dict(DEFAULTS)
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return settings
    if isinstance(data, dict):
        for key in DEFAULTS:
            if isinstance(data.get(key), bool):
                settings[key] = data[key]
    return settings


def save(settings: dict[str, bool]) -> None:
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    except OSError:
        pass  # the app keeps working with the in-memory setting
