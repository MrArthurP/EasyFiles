"""Window and JavaScript bridge: the pywebview window that shows the HTML interface in ui/."""

import ctypes
import json
import os
import sys
import threading
from contextlib import contextmanager
from ctypes import wintypes
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Iterator

import webview

import app_settings
from catalog import CATEGORIES, OPERATIONS, form_fields
from downloads import downloads_dir

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
WINDOW_TITLE = "EasyFiles"
BACKGROUND = "#1E1F24"  # same as --panel in ui/styles.css
MARGIN = 12  # gap between the window and the screen's work area corner


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        pass


def _scale() -> float:
    """Windows display scale (1.0 at 100%). pywebview sizes are logical: physical pixels / scale."""
    try:
        return ctypes.windll.user32.GetDpiForSystem() / 96
    except (AttributeError, OSError):
        return 1.0


def _work_area() -> tuple[float, float, float, float]:
    """Usable screen area without the taskbar, in logical pixels: (left, top, right, bottom)."""
    scale = _scale()
    try:
        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
            return rect.left / scale, rect.top / scale, rect.right / scale, rect.bottom / scale
    except (AttributeError, OSError):
        pass
    return 0.0, 0.0, 1280.0, 720.0





class WebApi:
    """Methods called from the interface (``pywebview.api``) and from the tray menu."""

    def __init__(self) -> None:
        # Private: pywebview exposes every public attribute of js_api to the page and would
        # recurse into the native WinForms window object.
        self._window: webview.Window | None = None
        self.quitting = False
        self._lock = threading.Lock()
        self._holds = 0  # > 0 while a native dialog is open, so losing focus does not hide the window
        self._job: dict = {"state": "idle"}

    def attach(self, window: webview.Window) -> None:
        self._window = window

    # ----- window -----

    def fit(self, width: int, height: int) -> None:
        """Resize the window to the content and keep it in the bottom-right corner."""
        if self._window is None:
            return
        left, top, right, bottom = _work_area()
        width, height = int(width), int(height)
        self._window.resize(width, height)
        self._window.move(int(right - width - MARGIN), int(bottom - height - MARGIN))

    def show(self, operation: str | None = None) -> None:
        """Called by the tray menu: show the window, optionally starting an operation."""
        if self._window is None:
            return
        self._window.show()
        self._window.evaluate_js(f"openFrom({json.dumps(operation)})")

    def hide_window(self) -> None:
        if self._window is not None:
            self._window.hide()

    def on_blur(self) -> None:
        """Called by the interface when the window loses focus: hide it, unless a dialog is open."""
        with self._lock:
            hold = self._holds
        if hold == 0 and not self.quitting:
            self.hide_window()

    def on_closing(self) -> bool:
        if self.quitting:
            return True
        self.hide_window()  # closing (Alt+F4) only hides; the tray icon quits
        return False

    def quit(self) -> None:
        self.quitting = True
        if self._window is not None:
            self._window.destroy()

    # ----- catalog and operations -----

    def get_catalog(self) -> list[dict]:
        return [
            {
                "id": category.id,
                "label": category.label,
                "icon": category.icon,
                "color": category.color,
                "groups": [
                    {
                        "id": group.id,
                        "label": group.label,
                        "icon": group.icon,
                        "operations": [
                            {"id": op.id, "label": op.label, "icon": op.icon, "color": op.color}
                            for op in (OPERATIONS[operation_id] for operation_id in group.operations)
                        ],
                    }
                    for group in category.groups
                ],
            }
            for category in CATEGORIES
        ]

    def pick(self, operation_id: str) -> list[str]:
        """Open the native file dialog for the operation; empty when cancelled."""
        operation = OPERATIONS[operation_id]
        dialog_type = webview.OPEN_DIALOG
        with self._dialog():
            selected = self._window.create_file_dialog(
                dialog_type, allow_multiple=operation.pick.multiple, file_types=operation.pick.file_types,
            )
        return list(selected or [])

    def form(self, operation_id: str, paths: list[str]) -> list[dict]:
        return form_fields(OPERATIONS[operation_id], [Path(path) for path in paths])

    def start(self, operation_id: str, paths: list[str], values: dict[str, str]) -> bool:
        """Run the operation in a background thread; poll job_status() for the result."""
        with self._lock:
            if self._job.get("state") == "running":
                return False
            self._job = {"state": "running"}
        threading.Thread(
            target=self._work, args=(OPERATIONS[operation_id], paths, values), daemon=True,
        ).start()
        return True

    def job_status(self) -> dict:
        with self._lock:
            return dict(self._job)

    def open_result(self) -> None:
        with self._lock:
            if self._job.get("state") != "done" or not self._job.get("path"):
                raise ValueError("Não há resultado disponível para abrir.")
            path = Path(self._job["path"])
        if not path.exists():
            raise FileNotFoundError(f"O resultado não foi encontrado: {path}")
        os.startfile(path)

    def _work(self, operation, paths: list[str], values: dict[str, str]) -> None:
        try:
            output = operation.run([Path(path) for path in paths], values)
            job = {"state": "done", "path": str(output)}
        except Exception as exc:  # shown to the user in the interface
            job = {"state": "error", "message": str(exc) or type(exc).__name__}
        with self._lock:
            self._job = job

    # ----- settings -----

    def get_settings(self) -> dict:
        try:
            folder = str(downloads_dir())
        except OSError:
            folder = ""
        return {
            "settings": app_settings.load(),
            "icon_size_bounds": {
                "min": app_settings.MIN_ICON_SIZE,
                "max": app_settings.MAX_ICON_SIZE,
                "default": app_settings.DEFAULT_ICON_SIZE,
            },
            "download_dir": folder,
            "custom_download_dir": app_settings.download_dir() is not None,
        }

    def set_setting(self, key: str, value: bool | int) -> None:
        if key not in app_settings.DEFAULTS:
            raise ValueError(f"configuração desconhecida: {key}")
        if key == "icon_size":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("tamanho de ícone inválido")
            app_settings.save({key: app_settings.clamp_icon_size(round(value))})
            return
        app_settings.save({key: bool(value)})

    def pick_download_dir(self) -> str:
        with self._dialog():
            selected = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if not selected:
            return ""
        app_settings.set_download_dir(Path(selected[0]))
        return str(selected[0])

    @contextmanager
    def _dialog(self) -> Iterator[None]:
        with self._lock:
            self._holds += 1
        try:
            yield
        finally:
            with self._lock:
                self._holds -= 1


class _QuietHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".ttf": "font/ttf",
        ".js": "text/javascript",
        ".ico": "image/x-icon",
    }

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - base class signature
        pass


def _serve_ui() -> str:
    # file:// pages can't load the icon font from another folder (WebView2 treats each
    # file as its own origin), so the UI is served from a loopback server instead.
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(BASE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/ui/index.html"


def create_window(api: WebApi) -> webview.Window:
    _enable_dpi_awareness()
    window = webview.create_window(
        WINDOW_TITLE,
        url=_serve_ui(),
        js_api=api,
        width=160,
        height=160,
        hidden=True,
        frameless=True,
        resizable=False,
        on_top=True,
        shadow=False,
        easy_drag=False,
        background_color=BACKGROUND,
    )
    api.attach(window)
    window.events.closing += api.on_closing
    return window
