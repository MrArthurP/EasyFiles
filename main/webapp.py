"""Window and JavaScript bridge: the pywebview window that shows the HTML interface in ui/."""

import base64
import ctypes
import io
import json
import os
import sys
import threading
from contextlib import contextmanager
from ctypes import wintypes
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Iterator

import webview
from PIL import Image

import app_settings
import conversions
import operations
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
        self._history: list[dict] = []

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

    def fit_viewer(self) -> dict[str, int]:
        """Resize the window to a centered square (~50% of screen) for the PDF viewer."""
        left, top, right, bottom = _work_area()
        work_w = max(460.0, right - left)
        work_h = max(460.0, bottom - top)
        size = max(460, min(int(work_w * 0.5), int(work_h * 0.72)))
        if self._window is not None:
            x = int(left + (work_w - size) / 2)
            y = int(top + (work_h - size) / 2)
            self._window.resize(size, size)
            self._window.move(x, y)
        return {"width": size, "height": size}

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
        """Kept as a no-op so clicking outside never hides the window or PDF viewer."""
        return None

    def on_closing(self) -> bool:
        if self.quitting:
            return True
        self.hide_window()  # closing (Alt+F4) only hides; the tray icon quits
        return False

    def quit(self) -> None:
        self.quitting = True
        with self._lock:
            self._history.clear()
        if self._window is not None:
            self._window.destroy()

    # ----- catalog and operations -----

    def get_catalog(self) -> list[dict]:
        def serialize_op(op_id: str, icon_overrides: dict[str, str]) -> dict:
            op = OPERATIONS[op_id]
            return {
                "id": op.id,
                "label": op.label,
                "icon": icon_overrides.get(op.id, op.icon),
                "color": op.color,
                "badge": op.badge,
            }

        def serialize_group(group, fallback_color: str) -> dict:
            color = group.color or fallback_color
            overrides = dict(group.op_icons)
            return {
                "id": group.id,
                "label": group.label,
                "icon": group.icon,
                "color": color,
                "badge": group.badge,
                "groups": [serialize_group(child, color) for child in group.groups],
                "operations": [serialize_op(operation_id, overrides) for operation_id in group.operations],
            }

        return [
            {
                "id": category.id,
                "label": category.label,
                "icon": category.icon,
                "color": category.color,
                "groups": [serialize_group(group, category.color) for group in category.groups],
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

    def get_signature_fonts(self) -> dict[str, dict[str, str]]:
        return {
            name: {"css": spec["css"], "style": spec.get("style", "normal")}
            for name, spec in operations.SIGNATURE_FONTS.items()
        }

    def get_text_fonts(self) -> dict[str, dict[str, str]]:
        return {
            name: {"css": spec["css"], "weight": spec.get("weight", "400")}
            for name, spec in operations.TEXT_FONTS.items()
        }

    def get_anonymize_entities(self) -> list[dict[str, str]]:
        return [
            {"key": key, "label": label}
            for key, label in operations.ANONYMIZE_ENTITIES
        ]

    def pick_png_image(self) -> dict[str, str]:
        """Pick a PNG image and return its path, file name, and base64 preview."""
        with self._dialog():
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False,
                file_types=("Imagens PNG (*.png)", "Todos os arquivos (*.*)"),
            )
        if not selected:
            return {"path": "", "name": "", "preview": ""}
        path = Path(selected[0])
        return {"path": str(path), "name": path.name, "preview": _png_preview_data_url(path)}

    def pick_signature_image(self) -> dict[str, str]:
        return self.pick_png_image()

    def pdf_info(self, path: str) -> dict:
        with operations._open_unlocked(Path(path)) as document:
            return {
                "page_count": document.page_count,
                "pages": [{"width": float(page.rect.width), "height": float(page.rect.height)} for page in document],
            }

    def pdf_page_image(self, path: str, page_number: int, max_width: int = 900) -> dict:
        import pymupdf

        with operations._open_unlocked(Path(path)) as document:
            if not 1 <= page_number <= document.page_count:
                raise ValueError(f"página fora do intervalo: {page_number}")
            page = document[page_number - 1]
            scale = max(0.5, min(4.0, max_width / max(float(page.rect.width), 1.0)))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
            encoded = base64.b64encode(pix.tobytes("png")).decode("ascii")
            return {
                "src": f"data:image/png;base64,{encoded}",
                "width": float(page.rect.width),
                "height": float(page.rect.height),
            }

    def pdf_page_words(self, path: str, page_number: int) -> list[dict]:
        with operations._open_unlocked(Path(path)) as document:
            if not 1 <= page_number <= document.page_count:
                raise ValueError(f"página fora do intervalo: {page_number}")
            page = document[page_number - 1]
            width = max(float(page.rect.width), 1.0)
            height = max(float(page.rect.height), 1.0)
            x0_off = float(page.rect.x0)
            y0_off = float(page.rect.y0)
            return [
                {
                    "x": (x0 - x0_off) / width,
                    "y": (y0 - y0_off) / height,
                    "width": max(0.002, (x1 - x0) / width),
                    "height": max(0.004, (y1 - y0) / height),
                    "text": text,
                    "block": int(block_no),
                    "line": int(line_no),
                }
                for x0, y0, x1, y1, text, block_no, line_no, _word_no in page.get_text("words", sort=True)
                if text.strip()
            ]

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

    def _resolve_recorded_path(self, target_path: str | None, empty_message: str) -> Path:
        with self._lock:
            if target_path is not None:
                allowed = {item["path"] for item in self._history}
                if self._job.get("path"):
                    allowed.add(self._job["path"])
                if target_path not in allowed:
                    raise ValueError("Item não encontrado no histórico da sessão.")
                path = Path(target_path)
            else:
                if self._job.get("state") != "done" or not self._job.get("path"):
                    raise ValueError(empty_message)
                path = Path(self._job["path"])
        if not path.exists():
            raise FileNotFoundError(f"O resultado não foi encontrado: {path}")
        return path

    def open_result(self) -> None:
        os.startfile(self._resolve_recorded_path(None, "Não há resultado disponível para abrir."))

    def get_history(self) -> list[dict]:
        with self._lock:
            return [dict(item) for item in self._history]

    def open_history_item(self, target_path: str) -> None:
        os.startfile(self._resolve_recorded_path(target_path, "Não há resultado disponível para abrir."))

    def read_result_html(self, target_path: str | None = None) -> str:
        path = self._resolve_recorded_path(target_path, "Não há resultado disponível para visualizar.")
        if path.suffix.lower() not in (".html", ".htm"):
            raise ValueError("O resultado não é uma página HTML.")
        return path.read_text(encoding="utf-8")

    def _update_job_progress(self, message: str, percent: int | None = None) -> None:
        with self._lock:
            if self._job.get("state") != "running":
                return
            self._job = {"state": "running", "message": message, "percent": percent}

    def _work(self, operation, paths: list[str], values: dict[str, str]) -> None:
        entry = None
        try:
            with conversions.office_progress_hook(self._update_job_progress):
                output = operation.run([Path(path) for path in paths], values)
            job = {"state": "done", "path": str(output)}
            entry = {
                "op_id": operation.id,
                "op_label": operation.label,
                "icon": operation.icon,
                "color": operation.color,
                "path": str(output),
                "name": output.name,
                "time": datetime.now().strftime("%H:%M"),
            }
        except Exception as exc:  # shown to the user in the interface
            job = {"state": "error", "message": str(exc) or type(exc).__name__}
        with self._lock:
            self._job = job
            if entry is not None:
                self._history.insert(0, entry)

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
            "text_size_bounds": {
                "min": app_settings.MIN_TEXT_SIZE,
                "max": app_settings.MAX_TEXT_SIZE,
                "default": app_settings.DEFAULT_TEXT_SIZE,
            },
            "download_dir": folder,
            "custom_download_dir": app_settings.download_dir() is not None,
        }

    def set_setting(self, key: str, value: bool | int) -> None:
        if key not in app_settings.DEFAULTS:
            raise ValueError(f"configuração desconhecida: {key}")
        if key in ("icon_size", "text_size"):
            label = "tamanho de ícone" if key == "icon_size" else "tamanho de texto"
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{label} inválido")
            app_settings.save({key: round(value)})
            return
        app_settings.save({key: bool(value)})

    def set_settings(self, updates: dict) -> dict:
        """Validate and persist a batch of settings (used by Aplicar in Configurações)."""
        if not isinstance(updates, dict):
            raise ValueError("configurações inválidas")
        to_save: dict[str, bool | int] = {}
        for key in app_settings.DEFAULTS:
            if key not in updates:
                continue
            value = updates[key]
            if key in ("icon_size", "text_size"):
                label = "tamanho de ícone" if key == "icon_size" else "tamanho de texto"
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(f"{label} inválido")
                to_save[key] = round(value)
            else:
                to_save[key] = bool(value)
        if to_save:
            app_settings.save(to_save)
        download_dir_value = updates.get("download_dir")
        if isinstance(download_dir_value, str) and download_dir_value.strip():
            chosen = Path(download_dir_value)
            if chosen != app_settings.download_dir():
                try:
                    default_dir = str(downloads_dir())
                except OSError:
                    default_dir = ""
                if app_settings.download_dir() is not None or str(chosen) != default_dir:
                    app_settings.set_download_dir(chosen)
        return self.get_settings()

    def browse_download_dir(self) -> str:
        with self._dialog():
            selected = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        return str(selected[0]) if selected else ""

    def pick_download_dir(self) -> str:
        folder = self.browse_download_dir()
        if not folder:
            return ""
        app_settings.set_download_dir(Path(folder))
        return folder

    @contextmanager
    def _dialog(self) -> Iterator[None]:
        with self._lock:
            self._holds += 1
        try:
            yield
        finally:
            with self._lock:
                self._holds -= 1


def _png_preview_data_url(path: Path) -> str:
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        if max(rgba.size) > 600:
            rgba.thumbnail((600, 600), Image.LANCZOS)
        buffer = io.BytesIO()
        rgba.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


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
