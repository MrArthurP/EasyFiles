"""Window and JavaScript bridge: the pywebview window that shows the HTML interface in ui/."""

import base64
import ctypes
import io
import json
import os
import sys
import threading
import time
import webbrowser
from contextlib import contextmanager
from ctypes import wintypes
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Iterator

import webview
from PIL import Image

import app_info
import app_settings
import app_updater
import conversions
import docx_viewer
import i18n
import operations
import pptx_viewer
from catalog import CATEGORIES, OPERATIONS, form_fields
from downloads import downloads_dir

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
_PIPELINE_DIR = str(BASE / "pipeline")
if _PIPELINE_DIR not in sys.path:
    sys.path.insert(0, _PIPELINE_DIR)
import pipeline_engine  # noqa: E402
WINDOW_TITLE = "EasyFiles"
BACKGROUND = "#1E1F24"  # same as --panel in ui/styles.css
MARGIN = 12  # gap between the window and the screen's work area corner
_OP_TO_CATEGORY: dict[str, str] = {
    op_id: category.id
    for category in CATEGORIES
    for op_id in category.operations
}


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


def _native_form(window) -> tuple[object | None, int]:
    """Return ``(native_form, hwnd)`` for a real WinForms pywebview window, else ``(None, 0)``."""
    native = getattr(window, "native", None)
    if native is None:
        return None, 0
    if not isinstance(getattr(native, "Opacity", None), (int, float)):
        return None, 0
    handle = getattr(native, "Handle", None)
    if handle is None:
        return None, 0
    try:
        hwnd = int(handle.ToInt32())
    except (AttributeError, TypeError, ValueError):
        return None, 0
    return (native, hwnd) if hwnd > 0 else (None, 0)


def _invoke_native(native, callback):
    """Run ``callback`` on the WinForms UI thread when required and return its result."""
    if getattr(native, "InvokeRequired", False):
        from System import Func, Object

        return native.Invoke(Func[Object](callback))
    return callback()


def _step_native(native, opacity: float | None = None, top: int | None = None) -> None:
    def _apply() -> None:
        if top is not None:
            native.Top = int(top)
        if opacity is not None:
            native.Opacity = float(opacity)

    _invoke_native(native, _apply)


_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWA_BORDER_COLOR = 34
_DWMWA_CORNER_ROUND = 2
_DWMWA_COLOR_NONE = 0xFFFFFFFE


def _apply_dwm_rounded_corners(hwnd: int) -> bool:
    """Use Windows 11 native DWM rounded corners (avoids DirectComposition dark corner artifacts)."""
    dwmapi = getattr(ctypes.windll, "dwmapi", None)
    if dwmapi is None:
        return False
    try:
        pref = ctypes.c_int(_DWMWA_CORNER_ROUND)
        rc = dwmapi.DwmSetWindowAttribute(
            hwnd,
            _DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(pref),
            ctypes.sizeof(pref),
        )
        if rc != 0:
            return False
        no_border = ctypes.c_uint(_DWMWA_COLOR_NONE)
        dwmapi.DwmSetWindowAttribute(
            hwnd,
            _DWMWA_BORDER_COLOR,
            ctypes.byref(no_border),
            ctypes.sizeof(no_border),
        )
        return True
    except (AttributeError, OSError):
        return False


def _apply_rounded_corners(
    window,
    width: int | None = None,
    height: int | None = None,
    radius: int = 12,
) -> None:
    """Clip/round the native Win32 HWND corners to match `.card`."""
    native, hwnd = _native_form(window)
    if native is None or not hwnd:
        return

    def _apply() -> None:
        if _apply_dwm_rounded_corners(hwnd):
            try:
                user32 = getattr(ctypes.windll, "user32", None)
                if user32 is not None and callable(getattr(user32, "SetWindowRgn", None)):
                    user32.SetWindowRgn(hwnd, 0, True)
            except (AttributeError, OSError):
                pass
            return

        scale = float(getattr(native, "_scale", None) or _scale())
        native_w = getattr(native, "Width", None)
        native_h = getattr(native, "Height", None)
        if isinstance(native_w, int) and not isinstance(native_w, bool) and native_w > 0 and isinstance(native_h, int) and not isinstance(native_h, bool) and native_h > 0:
            phys_w, phys_h = native_w, native_h
        elif width is not None and height is not None:
            phys_w = max(1, int(width * scale))
            phys_h = max(1, int(height * scale))
        else:
            rect = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return
            phys_w = max(1, rect.right - rect.left)
            phys_h = max(1, rect.bottom - rect.top)
        diam = max(2, round(radius * scale) * 2)
        try:
            hrgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, phys_w + 1, phys_h + 1, diam, diam)
            if hrgn and not ctypes.windll.user32.SetWindowRgn(hwnd, hrgn, True):
                ctypes.windll.gdi32.DeleteObject(hrgn)
        except (AttributeError, OSError):
            pass

    try:
        _invoke_native(native, _apply)
    except (AttributeError, OSError):
        pass





class WebApi:
    """Methods called from the interface (``pywebview.api``) and from the tray menu."""

    def __init__(self) -> None:
        # Private: pywebview exposes every public attribute of js_api to the page and would
        # recurse into the native WinForms window object.
        self._window: webview.Window | None = None
        self.quitting = False
        self._lock = threading.Lock()
        self._anim_lock = threading.Lock()
        self._anim_gen = 0
        self._want_visible = False
        self._fit_event = threading.Event()
        self._holds = 0  # > 0 while a native dialog is open, so losing focus does not hide the window
        self._job: dict = {"state": "idle"}
        self._history: list[dict] = []
        self._viewed_paths: set[str] = set()
        self._on_quit = None
        self._hooked_hwnd = 0
        self._corner_handler = None
        self._drag_origin: tuple[int, int, float] | None = None
        self._update_info: dict = app_updater.default_update_status()
        self._update_job: dict = {"state": "idle", "percent": 0, "message": ""}

    def set_quit_callback(self, callback) -> None:
        self._on_quit = callback

    def _bind_native_hooks(self, window=None) -> None:
        target = window or self._window
        native, hwnd = _native_form(target)
        if native is None or not hwnd or self._hooked_hwnd == hwnd:
            return
        self._hooked_hwnd = hwnd

        def _on_shape_change(_sender=None, _args=None) -> None:
            _apply_rounded_corners(self._window)

        self._corner_handler = _on_shape_change

        def _bind() -> None:
            for event_name in ("Shown", "SizeChanged", "VisibleChanged", "DpiChanged"):
                event = getattr(native, event_name, None)
                if event is not None and callable(getattr(event, "__iadd__", None)):
                    try:
                        event += _on_shape_change
                        setattr(native, event_name, event)
                    except Exception:
                        pass
            _apply_rounded_corners(self._window)

        try:
            _invoke_native(native, _bind)
        except Exception:
            pass

    def attach(self, window: webview.Window) -> None:
        self._window = window
        self._hooked_hwnd = 0
        self._bind_native_hooks(window)

    # ----- window -----

    def fit(self, width: int, height: int) -> None:
        """Resize the window to the content and keep it in the bottom-right corner."""
        if self._window is None:
            return
        left, top, right, bottom = _work_area()
        width, height = int(width), int(height)
        self._window.resize(width, height)
        self._window.move(int(right - width - MARGIN), int(bottom - height - MARGIN))
        _apply_rounded_corners(self._window, width, height)
        self._fit_event.set()

    def fit_viewer(self, target_width: int | None = None) -> dict[str, int]:
        """Resize the window centered on screen; expand width up to the document width when requested."""
        left, top, right, bottom = _work_area()
        work_w = max(460.0, right - left)
        work_h = max(460.0, bottom - top)
        base = max(460, min(int(work_w * 0.5), int(work_h * 0.72)))
        width = base
        if target_width is not None:
            max_w = max(base, int(work_w - 2 * MARGIN))
            width = max(base, min(int(target_width), max_w))
        height = base
        if self._window is not None:
            x = int(left + (work_w - width) / 2)
            y = int(top + (work_h - height) / 2)
            self._window.resize(width, height)
            self._window.move(x, y)
            _apply_rounded_corners(self._window, width, height)
        return {"width": width, "height": height}

    def start_window_drag(self) -> list[int]:
        """Record the window's physical position before dragging its header bar."""
        if self._window is None:
            return [0, 0]
        native, hwnd = _native_form(self._window)
        if native is not None and hwnd:
            scale = float(getattr(native, "_scale", None) or _scale())
            rect = wintypes.RECT()
            try:
                if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    self._drag_origin = (int(rect.left), int(rect.top), scale)
                    return [int(rect.left), int(rect.top)]
            except (AttributeError, OSError):
                pass
        left = int(getattr(self._window, "x", 0) or 0)
        top = int(getattr(self._window, "y", 0) or 0)
        self._drag_origin = (left, top, 1.0)
        return [left, top]

    def drag_window(self, dx: float, dy: float) -> None:
        """Reposition the window relative to the drag start point (logical DIP delta)."""
        if self._window is None:
            return
        if self._drag_origin is None:
            self.start_window_drag()
        origin = self._drag_origin
        if origin is None:
            return
        x0, y0, scale = origin
        native, hwnd = _native_form(self._window)
        if native is not None and hwnd:
            target_x = int(x0 + round(float(dx) * scale))
            target_y = int(y0 + round(float(dy) * scale))

            def _move() -> None:
                try:
                    ctypes.windll.user32.SetWindowPos(
                        hwnd, 0, target_x, target_y, 0, 0, 0x0001 | 0x0004 | 0x0010,
                    )
                except (AttributeError, OSError):
                    pass

            try:
                _invoke_native(native, _move)
            except (AttributeError, OSError):
                pass
            return
        self._window.move(int(x0 + round(float(dx))), int(y0 + round(float(dy))))

    def show(self, operation: str | None = None) -> None:
        """Called by the tray menu: show the window, optionally starting an operation."""
        if self._window is None:
            return
        with self._anim_lock:
            self._anim_gen += 1
            gen = self._anim_gen
            self._want_visible = True
        self._bind_native_hooks(self._window)
        native, _hwnd = _native_form(self._window)
        was_visible = bool(_invoke_native(native, lambda: native.Visible)) if native is not None else False
        animate = bool(app_settings.load().get("window_animation", True)) and not was_visible
        self._fit_event.clear()
        if native is not None and not was_visible:
            _step_native(native, 0.0, None)
        fitted = False
        target_top = None
        try:
            self._window.show()
            try:
                self._window.evaluate_js(
                    f"if (typeof openFrom === 'function') openFrom({json.dumps(operation)})"
                )
            except Exception:
                pass
            if native is None:
                return
            if was_visible:
                _apply_rounded_corners(self._window)
                _step_native(native, 1.0, None)
                if callable(getattr(native, "Activate", None)):
                    _invoke_native(native, native.Activate)
                return
            fitted = self._fit_event.wait(3.0)
            if gen != self._anim_gen or not self._want_visible:
                return
            _apply_rounded_corners(self._window)
            if fitted:
                target_top = int(_invoke_native(native, lambda: native.Top) or 0)
                if animate:
                    scale = float(getattr(native, "_scale", None) or _scale())
                    slide_px = max(16, int(24 * scale))
                    steps = 9
                    for idx in range(1, steps + 1):
                        if gen != self._anim_gen or not self._want_visible:
                            return
                        progress = idx / steps
                        eased = 1.0 - (1.0 - progress) ** 3
                        _step_native(native, eased, target_top + round(slide_px * (1.0 - eased)))
                        if idx < steps:
                            time.sleep(0.015)
        finally:
            if native is not None and self._want_visible and gen == self._anim_gen:
                _apply_rounded_corners(self._window)
                _step_native(native, 1.0, target_top if fitted else None)
                if callable(getattr(native, "Activate", None)):
                    try:
                        _invoke_native(native, native.Activate)
                    except Exception:
                        pass

    def hide_window(self, animate: bool = True) -> None:
        if self._window is None:
            return
        with self._anim_lock:
            self._anim_gen += 1
            gen = self._anim_gen
            self._want_visible = False
        native, _hwnd = _native_form(self._window)
        if native is None:
            self._window.hide()
            return
        was_visible = bool(_invoke_native(native, lambda: native.Visible))
        should_anim = bool(animate) and bool(app_settings.load().get("window_animation", True)) and was_visible
        start_top = int(_invoke_native(native, lambda: native.Top) or 0)
        if should_anim:
            scale = float(getattr(native, "_scale", None) or _scale())
            slide_px = max(16, int(24 * scale))
            steps = 9
            for idx in range(1, steps + 1):
                if gen != self._anim_gen:
                    return
                progress = idx / steps
                eased = progress ** 2
                _step_native(native, max(0.0, 1.0 - eased), start_top + round(slide_px * eased))
                if idx < steps:
                    time.sleep(0.015)
        if gen != self._anim_gen:
            return
        _step_native(native, 0.0, None)
        self._window.hide()
        if gen == self._anim_gen:
            _step_native(native, 1.0, start_top)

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
        if self._on_quit is not None:
            try:
                self._on_quit()
            except Exception:
                pass
        if self._window is not None:
            self._window.destroy()

    def get_app_info(self) -> dict:
        try:
            folder = str(downloads_dir())
        except OSError:
            folder = ""
        settings = app_settings.load()
        return app_info.collect_app_info(
            root=BASE,
            operations_count=len(OPERATIONS),
            categories_count=len(CATEGORIES),
            download_folder=folder,
            viewer_mode=str(settings.get("viewer_mode", app_settings.DEFAULT_VIEWER_MODE)),
            conversions=conversions,
        )

    def start_update_check(self) -> None:
        """Check GitHub Releases in a daemon thread without blocking startup."""
        threading.Thread(target=self.check_for_updates, daemon=True).start()

    def get_update_status(self) -> dict:
        with self._lock:
            return {**self._update_info, "download": dict(self._update_job)}

    def check_for_updates(self) -> dict:
        info = app_updater.check_for_update()
        with self._lock:
            self._update_info = info
            payload = {**info, "download": dict(self._update_job)}
        if self._window is not None:
            try:
                self._window.evaluate_js(
                    "if (typeof refreshUpdateUi === 'function') refreshUpdateUi()"
                )
            except Exception:
                pass
        return payload

    def open_release_page(self) -> None:
        with self._lock:
            url = self._update_info.get("release_url") or app_updater.RELEASES_PAGE_URL
        webbrowser.open(str(url))

    def start_update_install(self) -> bool:
        with self._lock:
            if self._update_job.get("state") == "downloading":
                return False
            url = str(self._update_info.get("installer_url") or "")
            name = str(self._update_info.get("installer_name") or "")
            release_url = str(self._update_info.get("release_url") or app_updater.RELEASES_PAGE_URL)
            if not url:
                webbrowser.open(release_url)
                return False
            self._update_job = {"state": "downloading", "percent": 0, "message": "Baixando atualização…"}

        def _worker() -> None:
            try:
                def _on_progress(pct: int | None) -> None:
                    with self._lock:
                        msg = f"Baixando {pct}%…" if isinstance(pct, int) else "Baixando atualização…"
                        self._update_job = {
                            "state": "downloading",
                            "percent": pct if isinstance(pct, int) else 0,
                            "message": msg,
                        }

                setup_path = app_updater.download_installer(url, name, progress=_on_progress)
                app_updater.launch_installer(setup_path)
                with self._lock:
                    self._update_job = {
                        "state": "launched",
                        "percent": 100,
                        "message": "Instalador iniciado.",
                    }
            except Exception as exc:
                with self._lock:
                    self._update_job = {
                        "state": "error",
                        "percent": 0,
                        "message": str(exc) or type(exc).__name__,
                    }

        threading.Thread(target=_worker, daemon=True).start()
        return True

    # ----- catalog and operations -----

    def get_catalog(self) -> list[dict]:
        lang = str(app_settings.load().get("language") or "pt-BR")

        def serialize_op(op_id: str, icon_overrides: dict[str, str]) -> dict:
            op = OPERATIONS[op_id]
            return {
                "id": op.id,
                "label": i18n.tr_operation(op.label, lang),
                "icon": icon_overrides.get(op.id, op.icon),
                "color": op.color,
                "badge": op.badge,
            }

        def serialize_group(group, fallback_color: str) -> dict:
            color = group.color or fallback_color
            overrides = dict(group.op_icons)
            return {
                "id": group.id,
                "label": i18n.tr_category_or_group(group.label, lang),
                "icon": group.icon,
                "color": color,
                "badge": group.badge,
                "groups": [serialize_group(child, color) for child in group.groups],
                "operations": [serialize_op(operation_id, overrides) for operation_id in group.operations],
            }

        return [
            {
                "id": category.id,
                "label": i18n.tr_category_or_group(category.label, lang),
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
        paths = list(selected or [])
        if paths:
            with self._lock:
                self._viewed_paths.update(str(p) for p in paths)
        return paths

    def form(self, operation_id: str, paths: list[str]) -> list[dict]:
        if paths:
            with self._lock:
                self._viewed_paths.update(str(p) for p in paths)
        lang = str(app_settings.load().get("language") or "pt-BR")
        fields = form_fields(OPERATIONS[operation_id], [Path(path) for path in paths])
        if lang != "pt-BR":
            for fld in fields:
                fld["label"] = i18n.tr_field(fld["label"], lang)
                if fld.get("help"):
                    fld["help"] = i18n.tr_help(fld["help"], lang)
        return fields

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
        lang = str(app_settings.load().get("language") or "pt-BR")
        return [
            {"key": key, "label": i18n.tr_entity(key, label, lang)}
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

    def image_preview(self, path: str, max_width: int = 1200) -> dict:
        """Return EXIF-corrected image metadata and a scaled PNG data URL for the visual image editor."""
        from PIL import Image, ImageOps

        src_path = Path(path)
        if not src_path.is_file():
            raise ValueError("imagem não encontrada")
        with Image.open(src_path) as raw:
            img = ImageOps.exif_transpose(raw)
            orig_w, orig_h = max(1, img.width), max(1, img.height)
            rgba = img.convert("RGBA")
            limit = max(320, min(2000, int(max_width or 1200)))
            if max(rgba.size) > limit:
                rgba.thumbnail((limit, limit), Image.LANCZOS)
            buffer = io.BytesIO()
            rgba.save(buffer, format="PNG")
            encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
            return {
                "src": f"data:image/png;base64,{encoded}",
                "width": orig_w,
                "height": orig_h,
                "name": src_path.name,
            }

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

    def _record_home_usage(self, item_id: str | None) -> None:
        if item_id in app_settings.HOME_ITEM_IDS:
            with self._lock:
                app_settings.record_home_usage(item_id)

    def start(self, operation_id: str, paths: list[str], values: dict[str, str]) -> bool:
        """Run the operation in a background thread; poll job_status() for the result."""
        with self._lock:
            if self._job.get("state") == "running":
                return False
            self._job = {"state": "running"}
        self._record_home_usage(_OP_TO_CATEGORY.get(operation_id))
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
                allowed = {item["path"] for item in self._history} | self._viewed_paths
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

    def pick_viewer_file(self) -> str:
        """Pick a file to open in EasyFiles' built-in viewers."""
        file_types = (
            "Arquivos visualizáveis (*.pdf;*.docx;*.pptx;*.xlsx;*.xlsm;*.md;*.markdown;*.html;*.htm;*.txt;*.csv;*.tsv;*.json;*.jsonl;*.log;*.xml;*.yaml;*.yml;*.ini;*.cfg;*.conf;*.toml)",
            "Documentos PDF (*.pdf)",
            "Documentos Word (*.docx)",
            "Apresentações PowerPoint (*.pptx)",
            "Planilhas Excel (*.xlsx;*.xlsm)",
            "Planilhas CSV e TSV (*.csv;*.tsv)",
            "Arquivos JSON (*.json;*.jsonl)",
            "Arquivos de texto (*.txt;*.log;*.ini;*.cfg;*.conf;*.toml;*.xml;*.yaml;*.yml)",
            "Arquivos Markdown (*.md;*.markdown)",
            "Páginas HTML (*.html;*.htm)",
            "Todos os arquivos (*.*)",
        )
        with self._dialog():
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False, file_types=file_types,
            )
        if not selected:
            return ""
        chosen = str(Path(selected[0]))
        with self._lock:
            self._viewed_paths.add(chosen)
            app_settings.record_home_usage("visualizar")
        return chosen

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

    def has_external_word_app(self) -> bool:
        return conversions.has_external_word_app()

    def has_external_powerpoint_app(self) -> bool:
        return conversions.has_external_powerpoint_app()

    def has_external_markdown_app(self) -> bool:
        return conversions.has_external_markdown_app()

    def has_external_pdf_app(self) -> bool:
        return conversions.has_external_pdf_app()

    def has_external_excel_app(self) -> bool:
        return conversions.has_external_excel_app()

    def has_external_text_app(self) -> bool:
        return conversions.has_external_text_app()

    def read_word_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há documento Word disponível para visualizar.")
        if path.suffix.lower() != ".docx":
            raise ValueError("O visualizador interno suporta apenas arquivos .docx.")
        return docx_viewer.render_docx_preview(path)

    def read_powerpoint_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há apresentação disponível para visualizar.")
        if path.suffix.lower() != ".pptx":
            raise ValueError("O visualizador interno suporta apenas apresentações .pptx.")
        return pptx_viewer.render_pptx_preview(path)

    def read_markdown_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há arquivo Markdown disponível para visualizar.")
        if path.suffix.lower() not in (".md", ".markdown"):
            raise ValueError("O visualizador interno suporta apenas arquivos .md.")
        return conversions.render_markdown_preview(path)

    def read_excel_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há planilha disponível para visualizar.")
        if path.suffix.lower() not in (".xlsx", ".xlsm"):
            raise ValueError("O visualizador interno suporta apenas arquivos .xlsx/.xlsm.")
        return conversions.render_excel_preview(path)

    def read_text_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há arquivo de texto disponível para visualizar.")
        return conversions.render_text_preview(path)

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

    # ----- pipeline -----

    def get_pipeline_catalog(self) -> dict:
        return pipeline_engine.get_pipeline_catalog()

    def get_pipeline_icons(self) -> list[str]:
        return list(pipeline_engine.PIPELINE_ICONS)

    def list_pipelines(self) -> list[dict]:
        return pipeline_engine.list_saved_pipelines()

    def save_pipeline(self, payload: dict) -> dict:
        return pipeline_engine.save_pipeline_record(payload)

    def delete_pipeline(self, pipeline_id: str) -> list[dict]:
        return pipeline_engine.delete_pipeline_record(pipeline_id)

    def pick_pipeline_inputs(self, first_op_id: str | None = None) -> list[str]:
        """Open file dialog matching the first step of the pipeline (or any supported file)."""
        if first_op_id and first_op_id in OPERATIONS:
            op = OPERATIONS[first_op_id]
            multiple = op.pick.multiple
            file_types = op.pick.file_types
        else:
            multiple = True
            file_types = (
                "Arquivos suportados (*.pdf;*.docx;*.doc;*.pptx;*.ppt;*.xlsx;*.xls;*.png;*.jpg;*.jpeg;*.webp;*.tif;*.tiff;*.bmp;*.md;*.txt;*.html)",
                "Todos os arquivos (*.*)",
            )
        with self._dialog():
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=multiple, file_types=file_types,
            )
        return list(selected or [])

    def validate_pipeline(self, steps: list[dict], input_paths: list[str] | None = None) -> dict:
        return pipeline_engine.validate_pipeline(steps, input_paths)

    def start_pipeline(self, input_paths: list[str], steps: list[dict], output_name: str = "") -> bool:
        """Run a multi-step pipeline in a background thread; poll job_status() for progress."""
        with self._lock:
            if self._job.get("state") == "running":
                return False
            self._job = {"state": "running", "message": "Iniciando pipeline…", "percent": 0}
        self._record_home_usage("pipeline")
        threading.Thread(
            target=self._work_pipeline, args=(input_paths, steps, output_name), daemon=True,
        ).start()
        return True

    def _work_pipeline(self, input_paths: list[str], steps: list[dict], output_name: str) -> None:
        entry = None
        try:
            with conversions.office_progress_hook(self._update_job_progress):
                output = pipeline_engine.execute_pipeline(
                    input_paths, steps, output_name, progress_callback=self._update_job_progress,
                )
            final_op = OPERATIONS[steps[-1]["op_id"]]
            job = {"state": "done", "path": str(output), "op_id": final_op.id, "color": final_op.color}
            entry = {
                "op_id": final_op.id,
                "op_label": f"Pipeline ({len(steps)} etapas)",
                "icon": "pipe",
                "color": "pink",
                "path": str(output),
                "name": output.name,
                "time": datetime.now().strftime("%H:%M"),
            }
        except Exception as exc:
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
            "viewer_modes": list(app_settings.VIEWER_MODES),
            "home_modes": list(app_settings.HOME_MODES),
            "languages": list(app_settings.LANGUAGES),
            "default_home_order": list(app_settings.DEFAULT_HOME_ORDER),
            "download_dir": folder,
            "custom_download_dir": app_settings.download_dir() is not None,
        }

    def _validate_setting_value(self, key: str, value) -> bool | int | str | list[str] | dict:
        if key == "language":
            if not isinstance(value, str) or value not in app_settings.LANGUAGES:
                raise ValueError("idioma inválido")
            return value
        if key == "viewer_mode":
            if not isinstance(value, str) or value not in app_settings.VIEWER_MODES:
                raise ValueError("modo de visualizador inválido")
            return value
        if key == "custom_viewers":
            if not isinstance(value, dict):
                raise ValueError("preferências personalizadas inválidas")
            for fmt, choice in value.items():
                if fmt not in app_settings.CUSTOM_VIEWER_TYPES or choice not in app_settings.CUSTOM_VIEWER_CHOICES:
                    raise ValueError("preferência personalizada inválida")
            return app_settings.normalize_custom_viewers(value)
        if key == "home_mode":
            if not isinstance(value, str) or value not in app_settings.HOME_MODES:
                raise ValueError("modo da tela de início inválido")
            return value
        if key == "home_order":
            if not isinstance(value, (list, tuple)) or not value:
                raise ValueError("ordem da tela de início inválida")
            if any(not isinstance(item, str) or item not in app_settings.HOME_ITEM_IDS for item in value):
                raise ValueError("item inválido na tela de início")
            return app_settings.normalize_home_order(value)
        if key == "home_hidden":
            if not isinstance(value, (list, tuple)):
                raise ValueError("lista de ícones ocultos inválida")
            if any(not isinstance(item, str) or item not in app_settings.HOME_ITEM_IDS for item in value):
                raise ValueError("item inválido na tela de início")
            normalized = app_settings.normalize_home_hidden(value)
            if len(value) >= len(app_settings.HOME_ITEM_IDS):
                raise ValueError("mantenha ao menos 1 ícone na tela de início")
            return normalized
        if key == "home_usage":
            if not isinstance(value, dict):
                raise ValueError("contagem de uso inválida")
            return app_settings.normalize_home_usage(value)
        if key in ("icon_size", "text_size"):
            label = "tamanho de ícone" if key == "icon_size" else "tamanho de texto"
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{label} inválido")
            return round(value)
        return bool(value)

    def set_setting(self, key: str, value: bool | int | str) -> None:
        if key not in app_settings.DEFAULTS:
            raise ValueError(f"configuração desconhecida: {key}")
        app_settings.save({key: self._validate_setting_value(key, value)})

    def set_settings(self, updates: dict) -> dict:
        """Validate and persist a batch of settings (used by Aplicar in Configurações)."""
        if not isinstance(updates, dict):
            raise ValueError("configurações inválidas")
        to_save: dict[str, bool | int | str] = {}
        for key in app_settings.DEFAULTS:
            if key in updates:
                to_save[key] = self._validate_setting_value(key, updates[key])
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
    _left, _top, right, bottom = _work_area()
    init_w, init_h = 260, 388
    window = webview.create_window(
        WINDOW_TITLE,
        url=_serve_ui(),
        js_api=api,
        width=init_w,
        height=init_h,
        x=int(right - init_w - MARGIN),
        y=int(bottom - init_h - MARGIN),
        min_size=(180, 100),
        hidden=True,
        frameless=True,
        resizable=False,
        on_top=True,
        shadow=False,
        easy_drag=False,
        background_color=BACKGROUND,
    )
    api.attach(window)
    window.events.shown += lambda: api._bind_native_hooks(window)
    window.events.closing += api.on_closing
    api.start_update_check()
    return window
