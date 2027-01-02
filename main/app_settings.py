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

VIEWER_MODES = ("Apps locais", "EasyFiles", "Personalizado")
CUSTOM_VIEWER_CHOICES = ("Apps locais", "EasyFiles")
CUSTOM_VIEWER_TYPES = ("pdf", "docx", "pptx", "xlsx", "md", "html", "eml", "txt")
DEFAULT_VIEWER_MODE = "Apps locais"
DEFAULT_CUSTOM_VIEWERS: dict[str, str] = {fmt: DEFAULT_VIEWER_MODE for fmt in CUSTOM_VIEWER_TYPES}

HOME_MODES = ("Fixo", "Dinâmico", "Personalizado")
DEFAULT_HOME_MODE = "Fixo"
LANGUAGES = ("pt-BR", "en", "es")
DEFAULT_LANGUAGE = "pt-BR"
THEMES = ("dark", "light", "cyber", "ocean", "forest", "sunset")
DEFAULT_THEME = "dark"
HOME_ITEM_IDS = ("organize", "optimize", "edit", "security", "extract", "conversor", "pipeline", "visualizar")
DEFAULT_HOME_ORDER: list[str] = list(HOME_ITEM_IDS)
DEFAULT_HOME_HIDDEN: list[str] = []
DEFAULT_HOME_USAGE: dict[str, int] = {item_id: 0 for item_id in HOME_ITEM_IDS}

_NUMERIC_BOUNDS: dict[str, tuple[int, int, int]] = {
    "icon_size": (MIN_ICON_SIZE, MAX_ICON_SIZE, DEFAULT_ICON_SIZE),
    "text_size": (MIN_TEXT_SIZE, MAX_TEXT_SIZE, DEFAULT_TEXT_SIZE),
}
_CHOICE_OPTIONS: dict[str, tuple[str, ...]] = {
    "viewer_mode": VIEWER_MODES,
    "home_mode": HOME_MODES,
    "language": LANGUAGES,
    "theme": THEMES,
}

DEFAULTS: dict[str, bool | int | str | list[str] | dict[str, str] | dict[str, int]] = {
    "window_animation": True,
    "icon_appear_animation": True,
    "icon_hover_animation": True,
    "tooltip_typing_animation": True,
    "icon_size": DEFAULT_ICON_SIZE,
    "text_size": DEFAULT_TEXT_SIZE,
    "language": DEFAULT_LANGUAGE,
    "theme": DEFAULT_THEME,
    "viewer_mode": DEFAULT_VIEWER_MODE,
    "custom_viewers": dict(DEFAULT_CUSTOM_VIEWERS),
    "home_mode": DEFAULT_HOME_MODE,
    "home_order": list(DEFAULT_HOME_ORDER),
    "home_hidden": list(DEFAULT_HOME_HIDDEN),
    "home_usage": dict(DEFAULT_HOME_USAGE),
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


def normalize_custom_viewers(value: object) -> dict[str, str]:
    """Return a clean per-format viewer mapping containing only supported types and choices."""
    normalized = dict(DEFAULT_CUSTOM_VIEWERS)
    if not isinstance(value, dict):
        return normalized
    for fmt in CUSTOM_VIEWER_TYPES:
        raw_choice = value.get(fmt)
        if isinstance(raw_choice, str) and raw_choice in CUSTOM_VIEWER_CHOICES:
            normalized[fmt] = raw_choice
    return normalized


def normalize_home_order(value: object) -> list[str]:
    """Return a clean permutation of ``HOME_ITEM_IDS`` preserving valid entries first."""
    order: list[str] = []
    if isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, str) and item in HOME_ITEM_IDS and item not in order:
                order.append(item)
    for item in HOME_ITEM_IDS:
        if item not in order:
            order.append(item)
    return order


def normalize_home_hidden(value: object) -> list[str]:
    """Return a clean list of hidden home item ids, keeping at least one icon visible."""
    hidden: list[str] = []
    if isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, str) and item in HOME_ITEM_IDS and item not in hidden:
                hidden.append(item)
    if len(hidden) >= len(HOME_ITEM_IDS):
        return []
    return hidden


def normalize_home_usage(value: object) -> dict[str, int]:
    """Return a non-negative integer usage counter dictionary for all ``HOME_ITEM_IDS``."""
    usage = dict(DEFAULT_HOME_USAGE)
    if not isinstance(value, dict):
        return usage
    for item in HOME_ITEM_IDS:
        raw = value.get(item)
        if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw > 0:
            usage[item] = int(raw)
    return usage


def record_home_usage(item_id: str) -> dict[str, int]:
    """Increment and persist usage count for one main-screen item id."""
    data = _read_raw()
    usage = normalize_home_usage(data.get("home_usage"))
    if item_id in HOME_ITEM_IDS:
        usage[item_id] += 1
        data["home_usage"] = usage
        _write(data)
    return usage


def load() -> dict[str, bool | int | str | list[str] | dict[str, str] | dict[str, int]]:
    settings: dict[str, bool | int | str | list[str] | dict[str, str] | dict[str, int]] = {
        key: (dict(value) if isinstance(value, dict) else (list(value) if isinstance(value, list) else value))
        for key, value in DEFAULTS.items()
    }
    data = _read_raw()
    for key, default in DEFAULTS.items():
        raw = data.get(key)
        if key == "custom_viewers":
            settings[key] = normalize_custom_viewers(raw)
        elif key == "home_order":
            settings[key] = normalize_home_order(raw)
        elif key == "home_hidden":
            settings[key] = normalize_home_hidden(raw)
        elif key == "home_usage":
            settings[key] = normalize_home_usage(raw)
        elif key in _CHOICE_OPTIONS:
            if isinstance(raw, str) and raw in _CHOICE_OPTIONS[key]:
                settings[key] = raw
        elif isinstance(default, bool):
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


def save(settings: dict[str, bool | int | str | list[str] | dict[str, str] | dict[str, int]]) -> None:
    # Merge with the stored file so other keys (such as the download folder) are kept.
    data = _read_raw()
    for key, value in settings.items():
        if key == "custom_viewers":
            if isinstance(value, dict):
                current = normalize_custom_viewers(data.get("custom_viewers"))
                for fmt in app_fmt_keys(value):
                    choice = value.get(fmt)
                    if isinstance(choice, str) and choice in CUSTOM_VIEWER_CHOICES:
                        current[fmt] = choice
                data[key] = current
        elif key == "home_order":
            if isinstance(value, (list, tuple)):
                data[key] = normalize_home_order(value)
        elif key == "home_hidden":
            if isinstance(value, (list, tuple)):
                data[key] = normalize_home_hidden(value)
        elif key == "home_usage":
            if isinstance(value, dict):
                data[key] = normalize_home_usage(value)
        elif key in _CHOICE_OPTIONS:
            if isinstance(value, str) and value in _CHOICE_OPTIONS[key]:
                data[key] = value
        elif key in _NUMERIC_BOUNDS and isinstance(value, (int, float)) and not isinstance(value, bool):
            data[key] = _clamp_numeric(key, value)
        else:
            data[key] = value
    _write(data)


def app_fmt_keys(mapping: dict) -> tuple[str, ...]:
    return tuple(fmt for fmt in CUSTOM_VIEWER_TYPES if fmt in mapping)


def download_dir() -> Path | None:
    """Folder chosen in the settings screen, or None to use the system Downloads folder."""
    value = _read_raw().get("downloads_dir")
    return Path(value) if isinstance(value, str) and value else None


def set_download_dir(folder: Path) -> None:
    data = _read_raw()
    data["downloads_dir"] = str(folder)
    _write(data)


MAX_HISTORY_ITEMS = 200


def history_path() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    return base / "EasyFiles" / "history.json"


def load_history() -> list[dict]:
    """Load persisted generated-file history from APPDATA."""
    try:
        raw = json.loads(history_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict] = []
    for item in raw[:MAX_HISTORY_ITEMS]:
        if isinstance(item, dict) and str(item.get("path") or "").strip():
            items.append(dict(item))
    return items


def save_history(items: list[dict]) -> None:
    """Persist generated-file history in APPDATA."""
    path = history_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = [dict(item) for item in items[:MAX_HISTORY_ITEMS] if isinstance(item, dict)]
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def clear_history() -> None:
    """Delete persisted history records (never touches user files on disk)."""
    path = history_path()
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass
