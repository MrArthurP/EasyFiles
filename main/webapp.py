"""Window and JavaScript bridge: the pywebview window that shows the HTML interface in ui/."""

import base64
import ctypes
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import webbrowser
from collections import OrderedDict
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
import eml_operations
import i18n
import operations
import pptx_viewer
from catalog import CATEGORIES, OPERATIONS, form_fields
from downloads import downloads_dir, output_directory, output_name, temporary_output_dir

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
_BATCH_EXCLUDED_OPS: frozenset[str] = frozenset({"compare", "excel_compare"})
_REORDERABLE_OPS: frozenset[str] = frozenset({"merge", "excel_merge", "images_to_pdf"})
_FILTER_EXT_RE = re.compile(r"\*\.([A-Za-z0-9]+)")
_SKIP_DIR_PREFIXES = ("$", ".")
_NON_REPAIRABLE_ERROR_MARKERS: tuple[str, ...] = (
    "informe a senha",
    "as senhas não coincidem",
    "senha incorreta",
    "senha do pdf",
    "exige senha",
    "protegido por senha",
    "wrong password",
    "password",
    "informe um nome",
    "nome inválido",
    "selecione ao menos",
    "exatamente 2",
    "margens inválidas",
    "posicione ao menos",
    "ajuste a área",
    "não encontrado",
    "não encontrada",
    "modo de ocr inválido",
    "já existe um processo",
    "pasta inválida",
    "não pode ser vazio",
    "remover todas as páginas",
    "extrair todas",
    "página inválida",
    "intervalo inválido",
)


def _is_repairable_pdf_error(operation_id: str | None, paths: list[str], exc: Exception) -> bool:
    """Return True when a PDF-processing error looks worth offering an automatic repair + retry."""
    if operation_id == "repair":
        return False
    if isinstance(exc, (FileNotFoundError, PermissionError)):
        return False
    pdf_exists = False
    for raw in paths or []:
        p = Path(str(raw or "").strip())
        if p.suffix.lower() == ".pdf" and p.is_file():
            pdf_exists = True
            break
    if not pdf_exists:
        return False
    msg = str(exc or "").lower()
    if any(marker in msg for marker in _NON_REPAIRABLE_ERROR_MARKERS):
        return False
    return True


def _repair_pdf_to_temp(source: Path, dest: Path) -> Path:
    """Rebuild a PDF into ``dest`` using MuPDF first, falling back to non-strict pypdf copy."""
    import pymupdf

    dest.parent.mkdir(parents=True, exist_ok=True)
    mupdf_error: Exception | None = None
    try:
        with operations._open_unlocked(source) as document:
            data = document.tobytes(garbage=4, clean=True, deflate=True)
        if data:
            dest.write_bytes(data)
            return dest
    except Exception as exc:
        mupdf_error = exc
        msg = str(exc).lower()
        if "senha" in msg or "password" in msg:
            raise

    try:
        from pypdf import PdfReader, PdfWriter

        reader = PdfReader(str(source), strict=False)
        if getattr(reader, "is_encrypted", False):
            raise ValueError("o PDF está protegido por senha; desbloqueie-o primeiro")
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        with dest.open("wb") as fh:
            writer.write(fh)
        # Validate the rebuilt file opens cleanly in MuPDF
        with pymupdf.open(dest) as check_doc:
            if check_doc.page_count == 0 and len(reader.pages) > 0:
                raise RuntimeError("o arquivo reparado ficou sem páginas")
        return dest
    except Exception as fallback_exc:
        if mupdf_error is not None and "senha" not in str(fallback_exc).lower():
            raise mupdf_error from fallback_exc
        raise


def _parse_operation_extensions(operation_id: str) -> tuple[str, str]:
    """Return (filter_label, tuple_or_list) -> actually (filter_label, lowercase_exts)."""
    op = OPERATIONS.get(operation_id)
    if op is None or not op.pick.file_types:
        return "Todos os arquivos", ()
    first = op.pick.file_types[0]
    exts: list[str] = []
    for match in _FILTER_EXT_RE.finditer(first):
        ext = f".{match.group(1).lower()}"
        if ext != ".*" and ext not in exts:
            exts.append(ext)
    label = first.split("(", 1)[0].strip() or "Arquivos suportados"
    return label, tuple(exts)


_PDF_RENDER_CACHE_MAX = 40
_pdf_render_cache: "OrderedDict[tuple, dict]" = OrderedDict()
_pdf_render_cache_lock = threading.Lock()


def _pdf_cache_get(key: tuple) -> dict | None:
    with _pdf_render_cache_lock:
        hit = _pdf_render_cache.get(key)
        if hit is not None:
            _pdf_render_cache.move_to_end(key)
            return hit
    return None


def _pdf_cache_put(key: tuple, value: dict) -> None:
    with _pdf_render_cache_lock:
        _pdf_render_cache[key] = value
        _pdf_render_cache.move_to_end(key)
        while len(_pdf_render_cache) > _PDF_RENDER_CACHE_MAX:
            _pdf_render_cache.popitem(last=False)


def _format_file_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.0f} KB"
    if num_bytes < 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB".replace(".", ",")
    return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB".replace(".", ",")


def _windows_drives() -> list[dict[str, str]]:
    if os.name != "nt":
        return [{"label": "Raiz (/)", "path": "/", "icon": "hard-drive"}]
    drives: list[dict[str, str]] = []
    try:
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for idx in range(26):
            if bitmask & (1 << idx):
                letter = chr(ord("A") + idx)
                root = f"{letter}:\\"
                if os.path.exists(root):
                    drives.append({"label": f"Unidade ({letter}:)", "path": root, "icon": "hard-drive"})
    except Exception:
        if os.path.exists("C:\\"):
            drives.append({"label": "Unidade (C:)", "path": "C:\\", "icon": "hard-drive"})
    return drives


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


def _disable_webview_zoom(window) -> None:
    """Prevent Edge WebView2 from zooming the whole app UI on Ctrl+Scroll / Ctrl++ / pinch."""
    native, hwnd = _native_form(window)
    if native is None or not hwnd:
        return

    def _apply() -> None:
        browser = getattr(native, "browser", None)
        wv = getattr(browser, "webview", None) if browser is not None else None
        if wv is None:
            return
        try:
            wv.ZoomFactor = 1.0
        except Exception:
            pass
        core = getattr(wv, "CoreWebView2", None)
        settings = getattr(core, "Settings", None) if core is not None else None
        if settings is None:
            return
        for attr in ("IsZoomControlEnabled", "IsPinchZoomEnabled"):
            try:
                setattr(settings, attr, False)
            except Exception:
                pass

    try:
        _invoke_native(native, _apply)
    except (AttributeError, OSError):
        pass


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





_RESIZE_EDGES = frozenset({"n", "s", "e", "w", "ne", "nw", "se", "sw"})


def _compute_resized_rect(
    origin: tuple[int, int, int, int, float, str],
    dx: float,
    dy: float,
    *,
    min_w: int,
    min_h: int,
    max_w: int,
    max_h: int,
) -> tuple[int, int, int, int]:
    """Compute physical (x, y, w, h) for an edge/corner resize drag."""
    left, top, right, bottom, scale, edge = origin
    min_pw = max(1, round(min_w * scale))
    min_ph = max(1, round(min_h * scale))
    max_pw = max(min_pw, round(max_w * scale))
    max_ph = max(min_ph, round(max_h * scale))
    pdx = round(float(dx) * scale)
    pdy = round(float(dy) * scale)

    new_left, new_top, new_right, new_bottom = left, top, right, bottom
    if "e" in edge:
        new_right = left + max(min_pw, min(max_pw, (right - left) + pdx))
    if "w" in edge:
        width = max(min_pw, min(max_pw, (right - left) - pdx))
        new_left = right - width
    if "s" in edge:
        new_bottom = top + max(min_ph, min(max_ph, (bottom - top) + pdy))
    if "n" in edge:
        height = max(min_ph, min(max_ph, (bottom - top) - pdy))
        new_top = bottom - height
    return int(new_left), int(new_top), int(new_right - new_left), int(new_bottom - new_top)


def _capture_resize_origin(window, edge: str) -> tuple[int, int, int, int, float, str] | None:
    norm_edge = str(edge or "").strip().lower()
    if window is None or norm_edge not in _RESIZE_EDGES:
        return None
    native, hwnd = _native_form(window)
    if native is not None and hwnd:
        rect = wintypes.RECT()
        try:
            if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                scale = float(getattr(native, "_scale", None) or _scale())
                return (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom), scale, norm_edge)
        except (AttributeError, OSError):
            pass
    left = int(getattr(window, "x", 0) or 0)
    top = int(getattr(window, "y", 0) or 0)
    width = max(1, int(getattr(window, "width", 540) or 540))
    height = max(1, int(getattr(window, "height", 380) or 380))
    return (left, top, left + width, top + height, 1.0, norm_edge)


def _apply_resize_bounds(
    window,
    origin: tuple[int, int, int, int, float, str] | None,
    dx: float,
    dy: float,
    *,
    min_w: int,
    min_h: int,
) -> tuple[int, int, int, int] | None:
    if window is None or origin is None:
        return None
    wl, wt, wr, wb = _work_area()
    max_w = max(min_w, int((wr - wl) - 8))
    max_h = max(min_h, int((wb - wt) - 8))
    nx, ny, nw, nh = _compute_resized_rect(
        origin, dx, dy, min_w=min_w, min_h=min_h, max_w=max_w, max_h=max_h,
    )
    native, hwnd = _native_form(window)
    if native is not None and hwnd:
        def _set() -> None:
            try:
                ctypes.windll.user32.SetWindowPos(
                    hwnd, 0, nx, ny, nw, nh, 0x0004 | 0x0010,
                )
            except (AttributeError, OSError):
                pass
        try:
            _invoke_native(native, _set)
        except (AttributeError, OSError):
            pass
        _apply_rounded_corners(window)
        return (nx, ny, nw, nh)
    window.move(nx, ny)
    window.resize(nw, nh)
    _apply_rounded_corners(window, nw, nh)
    return (nx, ny, nw, nh)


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
        self._history: list[dict] = app_settings.load_history()
        self._viewed_paths: set[str] = {str(item["path"]) for item in self._history if item.get("path")}
        self._on_quit = None
        self._hooked_hwnd = 0
        self._drop_bound = False
        self._ui_base_url = ""
        self._picker_window = None
        self._picker_api = None
        self._picker_config: dict | None = None
        self._picker_drop_bound = False
        self._picker_drag_paths: list[str] = []
        self._picker_hooked_hwnd = 0
        self._picker_corner_handler = None
        self._pipeline_session_dir: Path | None = None
        self._corner_handler = None
        self._drag_origin: tuple[int, int, float] | None = None
        self._resize_origin: tuple[int, int, int, int, float, str] | None = None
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
            _disable_webview_zoom(self._window)

        try:
            _invoke_native(native, _bind)
        except Exception:
            pass

    def _bind_picker_native_hooks(self, window) -> None:
        native, hwnd = _native_form(window)
        if native is None or not hwnd or self._picker_hooked_hwnd == hwnd:
            return
        self._picker_hooked_hwnd = hwnd

        def _on_shape(_sender=None, _args=None) -> None:
            _apply_rounded_corners(window)

        self._picker_corner_handler = _on_shape

        def _bind() -> None:
            for event_name in ("Shown", "SizeChanged", "VisibleChanged", "DpiChanged"):
                event = getattr(native, event_name, None)
                if event is not None and callable(getattr(event, "__iadd__", None)):
                    try:
                        event += _on_shape
                        setattr(native, event_name, event)
                    except Exception:
                        pass
            _apply_rounded_corners(window)
            _disable_webview_zoom(window)

        try:
            _invoke_native(native, _bind)
        except Exception:
            pass

    def _bind_picker_drop_handlers(self, window) -> None:
        if window is None or self._picker_drop_bound:
            return
        try:
            from webview.dom import DOMEventHandler

            events = window.dom.document.events
            if getattr(events, "drop", None) is None:
                return
        except Exception:
            return

        def _on_drop(event) -> None:
            try:
                dt = event.get("dataTransfer") if isinstance(event, dict) else None
                raw_files = dt.get("files", []) if isinstance(dt, dict) else []
                full_paths = [
                    str(item.get("pywebviewFullPath") or "").strip()
                    for item in raw_files
                    if isinstance(item, dict) and item.get("pywebviewFullPath")
                ]
                if not raw_files and not full_paths:
                    return
                authorized = self.authorize_paths(full_paths)
                payload = json.dumps({"paths": authorized, "droppedCount": len(raw_files)})
                window.evaluate_js(
                    f"if (window.onExternalFilesDropped) window.onExternalFilesDropped({payload})"
                )
            except Exception:
                return

        try:
            events.drop += DOMEventHandler(_on_drop, prevent_default=True, stop_propagation=False)
            self._picker_drop_bound = True
        except Exception:
            pass

    def _picker_window_bounds(self) -> tuple[int, int, int, int]:
        left, top, right, bottom = _work_area()
        main_w = 260
        if self._window is not None:
            try:
                mw = getattr(self._window, "width", None)
                if isinstance(mw, (int, float)) and mw > 0:
                    main_w = int(mw)
            except Exception:
                pass
        main_left = right - main_w - MARGIN
        pw = int(min(920, max(560, (right - left) - main_w - 48)))
        ph = int(min(560, max(380, (bottom - top) - 48)))
        px = int(max(left + 12, min(main_left - pw - 16, (left + right - pw) / 2)))
        py = int(max(top + 12, (top + bottom - ph) / 2))
        return px, py, pw, ph

    def _build_picker_payload(self, config: dict | None) -> dict:
        cfg = dict(config or {})
        settings = app_settings.load()
        return {
            "request_id": cfg.get("request_id", ""),
            "op_id": cfg.get("op_id", ""),
            "title": cfg.get("title", "Selecionar arquivos"),
            "color": cfg.get("color", "multi"),
            "single_select": bool(cfg.get("single_select", False)),
            "initial_paths": list(cfg.get("initial_paths") or []),
            "initial_dir": str(cfg.get("initial_dir") or ""),
            "auto_preview": bool(cfg.get("auto_preview", False)),
            "custom_exts": list(cfg["custom_exts"]) if isinstance(cfg.get("custom_exts"), list) else None,
            "places": self.get_picker_places(),
            "file_types": self.get_picker_file_types(),
            "text_size": int(settings.get("text_size", app_settings.DEFAULT_TEXT_SIZE)),
            "window_animation": bool(settings.get("window_animation", True)),
        }

    def _notify_main_picker_result(self, action: str, paths: list[str] | None = None) -> None:
        cfg = self._picker_config or {}
        req_id = cfg.get("request_id", "")
        self._picker_config = None
        if self._window is None:
            return
        payload = json.dumps({"requestId": req_id, "action": action, "paths": list(paths or [])})
        try:
            self._window.evaluate_js(
                f"if (window.onPickerWindowResult) window.onPickerWindowResult({payload})"
            )
        except Exception:
            pass

    def open_picker_window(self, config: dict) -> bool:
        """Open (or reuse) a separate file-picker window while keeping the small corner window visible."""
        if not self._ui_base_url:
            return False
        payload = self._build_picker_payload(config)
        self._picker_config = payload
        px, py, pw, ph = self._picker_window_bounds()

        if self._picker_window is not None:
            try:
                self._picker_window.resize(pw, ph)
                self._picker_window.move(px, py)
                self._picker_window.show()
                _apply_rounded_corners(self._picker_window, pw, ph)
                self._picker_window.evaluate_js(
                    f"if (window.resetPicker) window.resetPicker({json.dumps(payload)})"
                )
                return True
            except Exception:
                self._picker_window = None
                self._picker_drop_bound = False
                self._picker_hooked_hwnd = 0

        if self._picker_api is None:
            self._picker_api = _PickerBridge(self)

        win = webview.create_window(
            "Selecionar arquivos — EasyFiles",
            url=f"{self._ui_base_url}/picker.html",
            js_api=self._picker_api,
            width=pw,
            height=ph,
            x=px,
            y=py,
            min_size=(540, 360),
            hidden=False,
            frameless=True,
            resizable=False,
            on_top=True,
            shadow=False,
            easy_drag=False,
            background_color=BACKGROUND,
        )
        if win is None:
            return False
        self._picker_window = win

        def _on_picker_closing() -> bool:
            if self.quitting:
                return True
            self.close_picker_window(notify_cancel=True)
            return False

        win.events.shown += lambda: self._bind_picker_native_hooks(win)
        win.events.loaded += lambda: (self._bind_picker_drop_handlers(win), _disable_webview_zoom(win))
        win.events.closing += _on_picker_closing
        return True

    def close_picker_window(self, notify_cancel: bool = False) -> None:
        if self._picker_window is not None:
            try:
                self._picker_window.hide()
            except Exception:
                pass
        if notify_cancel and self._picker_config is not None:
            self._notify_main_picker_result("cancel")
        else:
            self._picker_config = None

    def sync_picker_selection(self, paths: list[str]) -> None:
        if self._picker_window is None or self._picker_config is None:
            return
        try:
            payload = json.dumps(list(paths or []))
            self._picker_window.evaluate_js(
                f"if (window.syncPickerSelection) window.syncPickerSelection({payload})"
            )
        except Exception:
            pass

    def set_drag_paths(self, paths: list[str]) -> None:
        with self._lock:
            self._picker_drag_paths = [str(p) for p in (paths or []) if str(p).strip()]

    def take_drag_paths(self) -> list[str]:
        with self._lock:
            paths = list(self._picker_drag_paths)
            self._picker_drag_paths = []
        return paths

    def _bind_drop_handlers(self, window=None) -> None:
        """Bind pywebview DOM drop event so external OS files provide full local paths."""
        target = window or self._window
        if target is None or self._drop_bound:
            return
        try:
            from webview.dom import DOMEventHandler

            dom = getattr(target, "dom", None)
            document = getattr(dom, "document", None)
            events = getattr(document, "events", None)
            if events is None or getattr(events, "drop", None) is None:
                return
        except Exception:
            return

        def _on_drop(event) -> None:
            try:
                dt = event.get("dataTransfer") if isinstance(event, dict) else None
                raw_files = dt.get("files", []) if isinstance(dt, dict) else []
                full_paths = [
                    str(item.get("pywebviewFullPath") or "").strip()
                    for item in raw_files
                    if isinstance(item, dict) and item.get("pywebviewFullPath")
                ]
                if not raw_files and not full_paths:
                    return
                authorized = self.authorize_paths(full_paths)
                payload = json.dumps({"paths": authorized, "droppedCount": len(raw_files)})
                target.evaluate_js(
                    f"if (window.onExternalFilesDropped) window.onExternalFilesDropped({payload})"
                )
            except Exception:
                return

        try:
            events.drop += DOMEventHandler(_on_drop, prevent_default=True, stop_propagation=False)
            self._drop_bound = True
        except Exception:
            pass

    def attach(self, window: webview.Window) -> None:
        self._window = window
        self._hooked_hwnd = 0
        self._drop_bound = False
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

    def fit_viewer(self, target_width: int | None = None, target_height: int | None = None) -> dict[str, int]:
        """Resize the window centered on screen; expand width/height up to the work area when requested."""
        left, top, right, bottom = _work_area()
        work_w = max(460.0, right - left)
        work_h = max(460.0, bottom - top)
        base = max(460, min(int(work_w * 0.5), int(work_h * 0.72)))
        width = base
        if target_width is not None:
            max_w = max(base, int(work_w - 2 * MARGIN))
            width = max(base, min(int(target_width), max_w))
        height = base
        if target_height is not None:
            max_h = max(460, int(work_h - 2 * MARGIN))
            height = max(460, min(int(target_height), max_h))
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

    def start_window_resize(self, edge: str) -> list[int] | None:
        """Record the window bounds before resizing a viewer window from an edge or corner."""
        self._resize_origin = _capture_resize_origin(self._window, edge)
        if self._resize_origin is None:
            return None
        l, t, r, b, _s, _e = self._resize_origin
        return [l, t, r - l, b - t]

    def resize_window(self, dx: float, dy: float) -> None:
        """Resize the viewer window relative to the drag start point (logical DIP delta)."""
        _apply_resize_bounds(
            self._window, self._resize_origin, dx, dy, min_w=540, min_h=380,
        )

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
        self._cleanup_pipeline_session()
        if self._picker_window is not None:
            try:
                self._picker_window.destroy()
            except Exception:
                pass
            self._picker_window = None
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

        def serialize_op(
            op_id: str,
            icon_overrides: dict[str, str],
            color_overrides: dict[str, str],
        ) -> dict:
            op = OPERATIONS[op_id]
            pair_only = op.id in _BATCH_EXCLUDED_OPS
            _filter_label, allowed_exts = _parse_operation_extensions(op.id)
            return {
                "id": op.id,
                "label": i18n.tr_operation(op.label, lang),
                "icon": icon_overrides.get(op.id, op.icon),
                "color": color_overrides.get(op.id, op.color),
                "badge": op.badge,
                "multiple": bool(op.pick.multiple),
                "batch_capable": not op.pick.multiple and not pair_only,
                "reorderable": op.id in _REORDERABLE_OPS,
                "pair_only": pair_only,
                "allowed_exts": list(allowed_exts),
            }

        def serialize_group(group, fallback_color: str) -> dict:
            color = group.color or fallback_color
            overrides = dict(group.op_icons)
            color_overrides = dict(group.op_colors)
            return {
                "id": group.id,
                "label": i18n.tr_category_or_group(group.label, lang),
                "icon": group.icon,
                "color": color,
                "badge": group.badge,
                "groups": [serialize_group(child, color) for child in group.groups],
                "operations": [
                    serialize_op(operation_id, overrides, color_overrides)
                    for operation_id in group.operations
                ],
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
                dialog_type, allow_multiple=True, file_types=operation.pick.file_types,
            )
        paths = list(selected or [])
        if paths:
            with self._lock:
                self._viewed_paths.update(str(p) for p in paths)
        return paths

    def add_files(self, operation_id: str) -> list[str]:
        """Open the native file dialog to append files from any directory."""
        return self.pick(operation_id)

    def authorize_paths(self, paths: list[str]) -> list[str]:
        """Validate chosen file paths and register them for internal viewers."""
        clean: list[str] = []
        seen: set[str] = set()
        for raw in paths or []:
            p_str = str(raw or "").strip()
            if not p_str or p_str in seen:
                continue
            path = Path(p_str)
            if path.is_file():
                resolved = str(path)
                clean.append(resolved)
                seen.add(resolved)
        if clean:
            with self._lock:
                self._viewed_paths.update(clean)
        return clean

    def get_picker_places(self) -> list[dict[str, str]]:
        """Return quick-access folders and local drives for the in-app checkbox file explorer."""
        places: list[dict[str, str]] = []
        seen: set[str] = set()

        def _add(label: str, path: Path | None, icon: str) -> None:
            if path is None:
                return
            try:
                if not path.is_dir():
                    return
                key = str(path).rstrip("\\/").lower()
                if key in seen:
                    return
                seen.add(key)
                places.append({"label": label, "path": str(path), "icon": icon})
            except OSError:
                return

        home = Path.home()
        try:
            dl = downloads_dir()
        except OSError:
            dl = home / "Downloads"
        _add("Downloads", dl, "download")
        _add("Área de Trabalho", home / "Desktop", "desktop")
        _add("Documentos", home / "Documents", "file-lines")
        _add("Imagens", home / "Pictures", "images")
        _add("Usuário", home, "house")
        for drive in _windows_drives():
            key = drive["path"].rstrip("\\/").lower()
            if key not in seen:
                seen.add(key)
                places.append(drive)
        return places

    def get_picker_file_types(self) -> list[dict]:
        """Return every file-type group EasyFiles can process for the explorer filter popover."""
        return [
            {"id": "pdf", "label": "PDF", "icon": "file-pdf", "color": "#E5484D", "exts": [".pdf"]},
            {"id": "word", "label": "Word", "icon": "file-word", "color": "#3B82F6", "exts": [".docx", ".doc"]},
            {"id": "powerpoint", "label": "PowerPoint", "icon": "file-powerpoint", "color": "#F97316", "exts": [".pptx", ".ppt"]},
            {"id": "excel", "label": "Excel", "icon": "file-excel", "color": "#22C55E", "exts": [".xlsx", ".xls", ".xlsm"]},
            {"id": "images", "label": "Imagens", "icon": "file-image", "color": "#06B6D4", "exts": [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico"]},
            {"id": "csv", "label": "CSV / TSV", "icon": "table", "color": "#FACC15", "exts": [".csv", ".tsv"]},
            {"id": "json", "label": "JSON", "icon": "file-code", "color": "#FACC15", "exts": [".json", ".jsonl"]},
            {"id": "txt", "label": "TXT", "icon": "file-lines", "color": "#B8C0CC", "exts": [".txt", ".log"]},
            {"id": "markdown", "label": "Markdown", "icon": "hashtag", "color": "#B8C0CC", "exts": [".md", ".markdown"]},
            {"id": "html", "label": "HTML", "icon": "code", "color": "#38BDF8", "exts": [".html", ".htm"]},
            {"id": "eml", "label": "E-mail (.eml)", "icon": "envelope", "color": "#FB7185", "exts": [".eml"]},
            {"id": "references", "label": "Referências", "icon": "book-open", "color": "#B8C0CC", "exts": [".bib", ".ris", ".xml", ".nbib", ".rdf", ".enw"]},
        ]

    def list_picker_dir(
        self,
        path: str = "",
        operation_id: str = "",
        show_all: bool = False,
        custom_exts: list[str] | None = None,
    ) -> dict:
        """List subfolders and matching files inside ``path`` for the checkbox file explorer."""
        filter_label, op_exts = _parse_operation_extensions(operation_id)
        if custom_exts is not None:
            raw_exts = [str(e).strip().lower() for e in custom_exts if str(e).strip()]
            has_wildcard = any(e in ("*", ".*", "*.*") for e in raw_exts)
            allowed_exts = () if has_wildcard else tuple(
                e if e.startswith(".") else f".{e}" for e in raw_exts
            )
            use_filter = not show_all and not has_wildcard and bool(allowed_exts)
        else:
            allowed_exts = op_exts
            use_filter = not show_all and bool(allowed_exts)

        target_str = str(path or "").strip()
        if not target_str:
            try:
                folder = downloads_dir()
            except OSError:
                folder = Path.home()
        else:
            folder = Path(target_str).expanduser()

        if not folder.exists() or not folder.is_dir():
            raise ValueError(f"Pasta não encontrada: {folder}")

        folders: list[dict] = []
        files: list[dict] = []
        ext_set = set(allowed_exts)
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    name = entry.name
                    if name.startswith(_SKIP_DIR_PREFIXES):
                        continue
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            st = entry.stat(follow_symlinks=False)
                            folders.append({
                                "name": name,
                                "path": entry.path,
                                "is_dir": True,
                                "size": "",
                                "size_bytes": -1,
                                "created": datetime.fromtimestamp(st.st_ctime).strftime("%d/%m/%Y %H:%M"),
                                "created_ts": float(st.st_ctime),
                                "modified": datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
                                "modified_ts": float(st.st_mtime),
                                "ext": "",
                            })
                        else:
                            ext = os.path.splitext(name)[1].lower()
                            if use_filter and ext not in ext_set:
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            st = entry.stat(follow_symlinks=False)
                            files.append({
                                "name": name,
                                "path": entry.path,
                                "is_dir": False,
                                "size": _format_file_size(st.st_size),
                                "size_bytes": int(st.st_size),
                                "created": datetime.fromtimestamp(st.st_ctime).strftime("%d/%m/%Y %H:%M"),
                                "created_ts": float(st.st_ctime),
                                "modified": datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
                                "modified_ts": float(st.st_mtime),
                                "ext": ext,
                            })
                    except OSError:
                        continue
        except PermissionError as exc:
            raise ValueError("Sem permissão para abrir esta pasta.") from exc

        folders.sort(key=lambda item: item["name"].casefold())
        files.sort(key=lambda item: item["name"].casefold())

        # Breadcrumbs
        resolved = folder.resolve()
        breadcrumbs: list[dict[str, str]] = []
        parts = resolved.parts
        if parts:
            acc = Path(parts[0])
            breadcrumbs.append({"label": parts[0].rstrip("\\/") or parts[0], "path": str(acc)})
            for part in parts[1:]:
                acc = acc / part
                breadcrumbs.append({"label": part, "path": str(acc)})

        parent = str(resolved.parent) if resolved.parent != resolved else ""
        return {
            "current": str(resolved),
            "parent": parent,
            "breadcrumbs": breadcrumbs,
            "filter_label": filter_label,
            "allowed_exts": list(op_exts),
            "folders": folders,
            "files": files,
        }

    def preview_picker_file(self, path: str) -> dict:
        """Build a fast local preview payload for a file selected in the in-app explorer."""
        target = Path(str(path or "").strip())
        if not target.is_file():
            raise ValueError("Arquivo não encontrado.")
        st = target.stat()
        ext = target.suffix.lower()
        base = {
            "name": target.name,
            "path": str(target),
            "ext": ext,
            "size": _format_file_size(st.st_size),
            "created": datetime.fromtimestamp(st.st_ctime).strftime("%d/%m/%Y %H:%M"),
            "modified": datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
        }
        try:
            if ext == ".pdf":
                cache_key = ("picker", str(target), st.st_mtime_ns, st.st_size, 1, 560)
                cached = _pdf_cache_get(cache_key)
                if cached is not None:
                    return {**base, **cached}
                import pymupdf

                with operations._open_unlocked(target) as document:
                    if not document.page_count:
                        return {**base, "kind": "info", "message": "PDF sem páginas."}
                    page = document[0]
                    scale = max(0.35, min(2.0, 560 / max(float(page.rect.width), 1.0)))
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
                    encoded = base64.b64encode(pix.tobytes("png")).decode("ascii")
                    count = document.page_count
                    payload = {
                        "kind": "image",
                        "src": f"data:image/png;base64,{encoded}",
                        "meta": f"{count} {'página' if count == 1 else 'páginas'}",
                    }
                    _pdf_cache_put(cache_key, payload)
                    return {**base, **payload}
            if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico"):
                with Image.open(target) as img:
                    orig_w, orig_h = img.size
                    thumb = img.copy()
                    thumb.thumbnail((560, 560))
                    buf = io.BytesIO()
                    thumb.convert("RGBA" if "A" in thumb.mode else "RGB").save(buf, format="PNG")
                    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
                    return {
                        **base,
                        "kind": "image",
                        "src": f"data:image/png;base64,{encoded}",
                        "meta": f"{orig_w} × {orig_h} px",
                    }
            if ext == ".docx":
                preview = docx_viewer.render_docx_preview(target)
                return {**base, "kind": "html", "html": preview["html"], "meta": "Documento Word"}
            if ext == ".pptx":
                preview = pptx_viewer.render_pptx_preview(target)
                count = preview.get("page_count") or 1
                slide_w = float(preview.get("viewer_width") or 860)
                scale = max(0.22, min(1.0, 236.0 / max(slide_w - 40.0, 1.0)))
                ppt_html = preview["html"]
                fit_css = (
                    f"<style>.ppt-deck{{align-items:flex-start !important;zoom:{scale:.3f};}}</style>"
                )
                ppt_html = ppt_html.replace("</head>", f"{fit_css}</head>", 1) if "</head>" in ppt_html else fit_css + ppt_html
                return {**base, "kind": "html", "html": ppt_html, "meta": f"{count} {'slide' if count == 1 else 'slides'}"}
            if ext in (".xlsx", ".xlsm"):
                preview = conversions.render_excel_preview(target, max_rows=60, max_cols=14)
                first_html = preview["sheets"][0]["html"] if preview.get("sheets") else ""
                count = preview.get("sheet_count") or 1
                return {**base, "kind": "html", "html": first_html, "meta": f"{count} {'aba' if count == 1 else 'abas'}"}
            if ext in (".md", ".markdown"):
                preview = conversions.render_markdown_preview(target)
                return {**base, "kind": "html", "html": preview["html"], "meta": "Markdown"}
            if ext == ".eml":
                preview = eml_operations.render_eml_preview(target)
                return {**base, "kind": "html", "html": preview["html"], "meta": "E-mail (.eml)"}
            if ext in (".html", ".htm"):
                raw_html = target.read_text(encoding="utf-8", errors="replace")
                return {**base, "kind": "html", "html": raw_html, "meta": "Página HTML", "white_bg": True}
            if ext in (
                ".txt", ".csv", ".tsv", ".json", ".jsonl", ".log", ".xml", ".yaml", ".yml",
                ".ini", ".cfg", ".conf", ".toml", ".bib", ".ris", ".nbib", ".rdf", ".enw",
            ):
                preview = conversions.render_text_preview(target)
                return {**base, "kind": "html", "html": preview["html"], "meta": ext.lstrip(".").upper()}
        except Exception as exc:
            return {**base, "kind": "info", "message": f"Pré-visualização indisponível: {exc}"}
        return {**base, "kind": "info", "message": "Sem pré-visualização disponível para este formato."}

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

    def load_png_image(self, path: str) -> dict[str, str]:
        """Load a chosen PNG image from disk and return its path, file name, and base64 preview."""
        src = Path(str(path or "").strip())
        if not src.is_file():
            return {"path": "", "name": "", "preview": ""}
        resolved = src.resolve()
        return {"path": str(resolved), "name": resolved.name, "preview": _png_preview_data_url(resolved)}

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
        target = Path(path)
        st = target.stat()
        width_key = int(max_width or 900)
        cache_key = ("page", str(target), st.st_mtime_ns, st.st_size, int(page_number), width_key)
        cached = _pdf_cache_get(cache_key)
        if cached is not None:
            return cached
        import pymupdf

        with operations._open_unlocked(target) as document:
            if not 1 <= page_number <= document.page_count:
                raise ValueError(f"página fora do intervalo: {page_number}")
            page = document[page_number - 1]
            scale = max(0.5, min(4.0, width_key / max(float(page.rect.width), 1.0)))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
            encoded = base64.b64encode(pix.tobytes("png")).decode("ascii")
            payload = {
                "src": f"data:image/png;base64,{encoded}",
                "width": float(page.rect.width),
                "height": float(page.rect.height),
            }
            _pdf_cache_put(cache_key, payload)
            return payload

    def pdf_thumbnails(self, path: str, max_width: int = 180) -> dict:
        """Render lightweight PNG thumbnails for every page in one PDF open (cached by mtime/size)."""
        target_path = Path(path)
        target = max(96, min(320, int(max_width or 180)))
        st = target_path.stat()
        cache_key = ("thumbs", str(target_path), st.st_mtime_ns, st.st_size, 0, target)
        cached = _pdf_cache_get(cache_key)
        if cached is not None:
            return cached
        import pymupdf

        pages: list[dict] = []
        with operations._open_unlocked(target_path) as document:
            for index, page in enumerate(document, start=1):
                scale = max(0.18, min(1.5, target / max(float(page.rect.width), 1.0)))
                pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
                encoded = base64.b64encode(pix.tobytes("png")).decode("ascii")
                pages.append({
                    "page": index,
                    "width": pix.width,
                    "height": pix.height,
                    "src": f"data:image/png;base64,{encoded}",
                })
            payload = {"page_count": document.page_count, "pages": pages}
            _pdf_cache_put(cache_key, payload)
            return payload

    def pptx_slides_preview(self, path: str) -> dict:
        """Render per-slide HTML previews for the visual PowerPoint organizer."""
        return pptx_viewer.render_pptx_slides(Path(path))

    def docx_sections_preview(self, path: str, split_mode: str = "Automático") -> dict:
        """Render per-section HTML previews for the visual Word organizer."""
        return docx_viewer.render_docx_sections(Path(path), split_mode=split_mode or "Automático")

    def xlsx_sheets_preview(self, path: str) -> dict:
        """Render per-sheet HTML previews for the visual Excel tab selector."""
        preview = conversions.render_excel_preview(Path(path), max_rows=100, max_cols=20)
        sheets = [
            {"index": i, "title": str(sh.get("title") or sh.get("name") or f"Aba {i}"), "html": sh.get("html", "")}
            for i, sh in enumerate(preview.get("sheets") or [], start=1)
        ]
        return {"name": preview.get("name") or Path(path).name, "sheet_count": len(sheets), "sheets": sheets}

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

    def record_viewer_usage(self) -> None:
        """Record usage of the Quick Viewer tile for dynamic home-screen sorting."""
        self._record_home_usage("visualizar")

    def pick_viewer_file(self) -> str:
        """Pick a file to open in EasyFiles' built-in viewers."""
        file_types = (
            "Arquivos visualizáveis (*.pdf;*.docx;*.pptx;*.xlsx;*.xlsm;*.md;*.markdown;*.html;*.htm;*.eml;*.txt;*.csv;*.tsv;*.json;*.jsonl;*.log;*.xml;*.yaml;*.yml;*.ini;*.cfg;*.conf;*.toml)",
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

    def _append_history(self, entry: dict) -> None:
        record = dict(entry)
        record.setdefault("date", datetime.now().strftime("%d/%m/%Y"))
        self._history.insert(0, record)
        if len(self._history) > app_settings.MAX_HISTORY_ITEMS:
            self._history = self._history[:app_settings.MAX_HISTORY_ITEMS]
        app_settings.save_history(self._history)

    def clear_history(self) -> list[dict]:
        """Clear persisted history records without deleting any files from disk."""
        with self._lock:
            self._history.clear()
        app_settings.clear_history()
        return []

    def path_info(self, target_path: str) -> dict:
        """Return whether ``target_path`` exists and is a directory so the UI can open it in the picker."""
        raw = str(target_path or "").strip()
        if not raw:
            return {"exists": False, "is_dir": False, "path": "", "parent": ""}
        p = Path(raw).expanduser().resolve()
        return {
            "exists": p.exists(),
            "is_dir": p.is_dir(),
            "path": str(p),
            "parent": str(p.parent),
        }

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

    def read_eml_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há arquivo de e-mail disponível para visualizar.")
        if path.suffix.lower() != ".eml":
            raise ValueError("O visualizador interno suporta apenas arquivos .eml.")
        return eml_operations.render_eml_preview(path)

    def read_eml_meta(self, target_path: str) -> dict:
        if not target_path:
            raise ValueError("Informe o caminho do arquivo .eml.")
        path = Path(str(target_path)).expanduser().resolve()
        if path.suffix.lower() != ".eml" or not path.is_file():
            raise ValueError("Selecione um arquivo .eml válido.")
        return eml_operations.read_eml_meta(path)

    def read_excel_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há planilha disponível para visualizar.")
        if path.suffix.lower() not in (".xlsx", ".xlsm"):
            raise ValueError("O visualizador interno suporta apenas arquivos .xlsx/.xlsm.")
        return conversions.render_excel_preview(path)

    def read_text_html(self, target_path: str | None = None) -> dict:
        path = self._resolve_recorded_path(target_path, "Não há arquivo de texto disponível para visualizar.")
        return conversions.render_text_preview(path)

    def _update_job_progress(self, message: str, percent: int | None = None, files_label: str | None = None) -> None:
        with self._lock:
            if self._job.get("state") != "running":
                return
            next_label = self._job.get("files_label", "") if files_label is None else files_label
            job: dict = {"state": "running", "message": message, "percent": percent}
            if next_label:
                job["files_label"] = next_label
            if "files_done" in self._job:
                job["files_done"] = self._job["files_done"]
                job["files_total"] = self._job["files_total"]
            self._job = job

    def _update_job_files_label(self, done: int, total: int, label: str) -> None:
        with self._lock:
            if self._job.get("state") != "running":
                return
            self._job = {
                **self._job,
                "files_done": int(done),
                "files_total": int(total),
                "files_label": str(label or ""),
            }

    def _work(self, operation, paths: list[str], values: dict[str, str]) -> None:
        entry = None
        try:
            clean_paths = [Path(path) for path in paths if str(path).strip()]
            if not clean_paths:
                raise ValueError("selecione ao menos um arquivo")

            is_batch = len(clean_paths) > 1 and not operation.pick.multiple
            warnings: list[str] = []
            with conversions.office_progress_hook(self._update_job_progress):
                if is_batch:
                    if operation.id in _BATCH_EXCLUDED_OPS:
                        raise ValueError("esta operação exige exatamente 2 arquivos")
                    raw_name = (values.get("name") or values.get("folder") or "").strip()
                    folder_base = Path(raw_name).stem if raw_name else f"{operation.id}_lote"
                    safe_folder = output_name(folder_base or f"{operation.id}_lote")
                    batch_dir = output_directory(safe_folder)
                    succeeded = 0
                    total = len(clean_paths)
                    first_error: Exception | None = None
                    try:
                        with temporary_output_dir(batch_dir):
                            for idx, src in enumerate(clean_paths, start=1):
                                pct = int(((idx - 1) / total) * 100)
                                self._update_job_progress(f"Arquivo {idx}/{total}: {src.name}…", pct)
                                defaults = {
                                    field["key"]: field["value"]
                                    for field in form_fields(operation, [src])
                                }
                                item_values = dict(values)
                                for out_key in ("name", "folder"):
                                    if out_key in defaults:
                                        item_values[out_key] = defaults[out_key]
                                try:
                                    operation.run([src], item_values)
                                    succeeded += 1
                                except Exception as item_exc:
                                    if first_error is None:
                                        first_error = item_exc
                                    warnings.append(f"{src.name}: {item_exc}")
                    except Exception:
                        if succeeded == 0 and batch_dir.exists() and not any(batch_dir.iterdir()):
                            batch_dir.rmdir()
                        raise
                    if succeeded == 0:
                        if batch_dir.exists() and not any(batch_dir.iterdir()):
                            batch_dir.rmdir()
                        raise first_error or RuntimeError("Não foi possível processar os arquivos.")
                    output = batch_dir
                    self._update_job_progress(f"Concluído ({succeeded}/{total}).", 100)
                else:
                    output = operation.run(clean_paths, values)

            job = {"state": "done", "path": str(output)}
            if warnings:
                job["warnings"] = warnings
            entry = {
                "op_id": operation.id,
                "op_label": f"{operation.label} ({len(clean_paths)} arq.)" if is_batch else operation.label,
                "icon": operation.icon,
                "color": operation.color,
                "path": str(output),
                "name": output.name,
                "time": datetime.now().strftime("%H:%M"),
            }
        except Exception as exc:  # shown to the user in the interface
            job = {"state": "error", "message": str(exc) or type(exc).__name__}
            if _is_repairable_pdf_error(operation.id, paths, exc):
                job["can_repair_pdf"] = True
        with self._lock:
            self._job = job
            if entry is not None:
                self._append_history(entry)

    def start_repair_and_retry(self, operation_id: str, paths: list[str], values: dict[str, str]) -> bool:
        """Repair any PDF input into a temp folder and retry the failed operation."""
        operation = OPERATIONS[operation_id]
        with self._lock:
            if self._job.get("state") == "running":
                return False
            self._job = {"state": "running", "message": "Reparando PDF…", "percent": 10}
        threading.Thread(
            target=self._work_repair_and_retry_op, args=(operation, list(paths), dict(values)), daemon=True,
        ).start()
        return True

    def _repair_pdf_inputs(self, paths: list[str], temp_root: Path) -> tuple[list[str], int]:
        repaired_paths: list[str] = []
        repaired_count = 0
        pdf_targets = [Path(p) for p in paths if str(p).strip().lower().endswith(".pdf") and Path(p).is_file()]
        total_pdfs = max(1, len(pdf_targets))
        for idx, raw in enumerate(paths):
            src = Path(str(raw or "").strip())
            if src.suffix.lower() == ".pdf" and src.is_file():
                pct = 5 + int((repaired_count / total_pdfs) * 35)
                self._update_job_progress(f"Reparando {src.name}…", pct)
                dest = temp_root / str(idx) / src.name
                _repair_pdf_to_temp(src, dest)
                repaired_paths.append(str(dest))
                repaired_count += 1
            else:
                repaired_paths.append(str(raw))
        return repaired_paths, repaired_count

    def _work_repair_and_retry_op(self, operation, paths: list[str], values: dict[str, str]) -> None:
        try:
            with tempfile.TemporaryDirectory(prefix="easyfiles_repair_") as repair_tmp:
                repaired_paths, repaired_count = self._repair_pdf_inputs(paths, Path(repair_tmp))
                if repaired_count == 0:
                    raise ValueError("nenhum arquivo PDF válido encontrado para reparar")
                self._update_job_progress("Processando arquivo reparado…", 45)
                self._work(operation, repaired_paths, values)
        except Exception as exc:
            with self._lock:
                self._job = {
                    "state": "error",
                    "message": str(exc) or type(exc).__name__,
                    "can_repair_pdf": False,
                    "repair_attempted": True,
                }
            return
        with self._lock:
            if self._job.get("state") == "done":
                self._job["repaired"] = True
            else:
                self._job["can_repair_pdf"] = False
                self._job["repair_attempted"] = True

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

    def _cleanup_pipeline_session(self) -> None:
        with self._lock:
            session_dir = self._pipeline_session_dir
            self._pipeline_session_dir = None
        if session_dir is not None:
            shutil.rmtree(session_dir, ignore_errors=True)

    def cancel_pipeline_session(self) -> None:
        """Clean up temporary files created by a paused interactive pipeline run."""
        self._cleanup_pipeline_session()

    def start_pipeline_segment(
        self,
        input_paths: list[str],
        steps: list[dict],
        output_name: str = "",
        is_final: bool = True,
    ) -> bool:
        """Run a pipeline segment; pauses in temp dir when ``is_final=False``, saves to Downloads otherwise."""
        with self._lock:
            if self._job.get("state") == "running":
                return False
            if self._pipeline_session_dir is None:
                self._pipeline_session_dir = Path(tempfile.mkdtemp(prefix="easyfiles_pipe_"))
            session_dir = self._pipeline_session_dir
            self._job = {"state": "running", "message": "Executando etapa do pipeline…", "percent": 0}
        if is_final:
            self._record_home_usage("pipeline")
        threading.Thread(
            target=self._work_pipeline_segment,
            args=(list(input_paths), list(steps), output_name, bool(is_final), session_dir),
            daemon=True,
        ).start()
        return True

    def _build_pipeline_error_job(
        self,
        steps: list[dict],
        input_paths: list[str],
        exc: Exception,
    ) -> dict:
        if isinstance(exc, pipeline_engine.PipelineStepError):
            op_id = exc.op_id
            op_label = exc.op_label
            failed_file = exc.failed_file
            remaining_files = int(exc.remaining_files)
            orig_exc = exc.original_error or exc
        else:
            op_id = str(steps[0].get("op_id") or "") if steps else ""
            op_label = OPERATIONS[op_id].label if op_id in OPERATIONS else ""
            failed_file = input_paths[0] if len(input_paths) == 1 else ""
            remaining_files = 0
            orig_exc = exc
        target_list = [failed_file] if failed_file else list(input_paths)
        can_repair = _is_repairable_pdf_error(op_id, target_list, orig_exc)
        can_skip = remaining_files > 0 and bool(failed_file)
        return {
            "state": "error",
            "is_pipeline": True,
            "message": str(exc) or type(exc).__name__,
            "op_id": op_id,
            "failed_step_label": op_label,
            "failed_file": failed_file,
            "failed_file_name": Path(failed_file).name if failed_file else "",
            "remaining_count": remaining_files,
            "can_skip": can_skip,
            "can_repair_pdf": can_repair,
        }

    def _work_pipeline_segment(
        self,
        input_paths: list[str],
        steps: list[dict],
        output_name: str,
        is_final: bool,
        session_dir: Path,
    ) -> None:
        entry = None
        paused_outputs: list[Path] = []
        try:
            with conversions.office_progress_hook(self._update_job_progress):
                output = pipeline_engine.execute_pipeline(
                    input_paths,
                    steps,
                    output_name,
                    progress_callback=self._update_job_progress,
                    final_output=is_final,
                    temp_dir=session_dir,
                    file_progress_callback=self._update_job_files_label,
                    out_paths=paused_outputs,
                )
            final_op = OPERATIONS[steps[-1]["op_id"]]
            if is_final:
                job = {"state": "done", "path": str(output), "op_id": final_op.id, "color": final_op.color}
                entry = {
                    "op_id": final_op.id,
                    "op_label": f"Pipeline ({len(steps)} etapas)" if len(steps) > 1 else final_op.label,
                    "icon": "pipe",
                    "color": "pink",
                    "path": str(output),
                    "name": output.name,
                    "time": datetime.now().strftime("%H:%M"),
                }
                self._cleanup_pipeline_session()
            else:
                resolved = [str(p) for p in paused_outputs] if paused_outputs else [str(output)]
                with self._lock:
                    for item_path in resolved:
                        self._viewed_paths.add(item_path)
                job = {"state": "paused", "path": resolved[0], "paths": resolved, "op_id": final_op.id}
        except Exception as exc:
            job = self._build_pipeline_error_job(steps, input_paths, exc)
            if not (job.get("can_repair_pdf") or job.get("can_skip")):
                self._cleanup_pipeline_session()
        with self._lock:
            self._job = job
            if entry is not None:
                self._append_history(entry)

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
                    input_paths,
                    steps,
                    output_name,
                    progress_callback=self._update_job_progress,
                    file_progress_callback=self._update_job_files_label,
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
            job = self._build_pipeline_error_job(steps, input_paths, exc)
        with self._lock:
            self._job = job
            if entry is not None:
                self._append_history(entry)

    def start_repair_and_retry_pipeline(
        self,
        input_paths: list[str],
        steps: list[dict],
        output_name: str = "",
        target_file: str = "",
    ) -> bool:
        """Repair failing (or all) PDF inputs into a temp folder and retry the failed pipeline."""
        with self._lock:
            if self._job.get("state") == "running":
                return False
            self._job = {"state": "running", "message": "Reparando PDF…", "percent": 10}
        threading.Thread(
            target=self._work_repair_and_retry_pipeline,
            args=(list(input_paths), list(steps), output_name, str(target_file or "")),
            daemon=True,
        ).start()
        return True

    def _replace_with_repaired_pdf(self, paths: list[str], temp_root: Path, target_file: str) -> tuple[list[str], int]:
        if not target_file:
            return self._repair_pdf_inputs(paths, temp_root)
        target_norm = str(Path(target_file))
        repaired_paths: list[str] = []
        repaired_count = 0
        for idx, raw in enumerate(paths):
            src = Path(str(raw or "").strip())
            if str(src) == target_norm and src.suffix.lower() == ".pdf" and src.is_file():
                self._update_job_progress(f"Reparando {src.name}…", 20)
                dest = temp_root / str(idx) / src.name
                _repair_pdf_to_temp(src, dest)
                repaired_paths.append(str(dest))
                repaired_count += 1
            else:
                repaired_paths.append(str(raw))
        return repaired_paths, repaired_count

    def _work_repair_and_retry_pipeline(
        self,
        input_paths: list[str],
        steps: list[dict],
        output_name: str,
        target_file: str = "",
    ) -> None:
        try:
            with tempfile.TemporaryDirectory(prefix="easyfiles_repair_") as repair_tmp:
                repaired_paths, repaired_count = self._replace_with_repaired_pdf(
                    input_paths, Path(repair_tmp), target_file,
                )
                if repaired_count == 0:
                    raise ValueError("nenhum arquivo PDF válido encontrado para reparar")
                self._update_job_progress("Reexecutando pipeline com PDF reparado…", 45)
                self._work_pipeline(repaired_paths, steps, output_name)
        except Exception as exc:
            with self._lock:
                self._job = {
                    "state": "error",
                    "is_pipeline": True,
                    "message": str(exc) or type(exc).__name__,
                    "can_repair_pdf": False,
                    "repair_attempted": True,
                }
            return
        with self._lock:
            if self._job.get("state") == "done":
                self._job["repaired"] = True
            else:
                self._job["can_repair_pdf"] = False
                self._job["repair_attempted"] = True

    def start_repair_and_retry_pipeline_segment(
        self,
        input_paths: list[str],
        steps: list[dict],
        output_name: str = "",
        is_final: bool = True,
        target_file: str = "",
    ) -> bool:
        """Repair PDF(s) and retry the paused/interactive pipeline segment keeping session temp files."""
        with self._lock:
            if self._job.get("state") == "running":
                return False
            if self._pipeline_session_dir is None:
                self._pipeline_session_dir = Path(tempfile.mkdtemp(prefix="easyfiles_pipe_"))
            session_dir = self._pipeline_session_dir
            self._job = {"state": "running", "message": "Reparando PDF…", "percent": 10}
        threading.Thread(
            target=self._work_repair_and_retry_segment,
            args=(list(input_paths), list(steps), output_name, bool(is_final), session_dir, str(target_file or "")),
            daemon=True,
        ).start()
        return True

    def _work_repair_and_retry_segment(
        self,
        input_paths: list[str],
        steps: list[dict],
        output_name: str,
        is_final: bool,
        session_dir: Path,
        target_file: str = "",
    ) -> None:
        try:
            repair_root = session_dir / f"repair_{uuid4().hex[:6]}"
            repair_root.mkdir(parents=True, exist_ok=True)
            repaired_paths, repaired_count = self._replace_with_repaired_pdf(
                input_paths, repair_root, target_file,
            )
            if repaired_count == 0:
                raise ValueError("nenhum arquivo PDF válido encontrado para reparar")
            self._update_job_progress("Reexecutando etapa com PDF reparado…", 45)
            self._work_pipeline_segment(repaired_paths, steps, output_name, is_final, session_dir)
        except Exception as exc:
            with self._lock:
                self._job = {
                    "state": "error",
                    "is_pipeline": True,
                    "message": str(exc) or type(exc).__name__,
                    "can_repair_pdf": False,
                    "repair_attempted": True,
                }
            return
        with self._lock:
            if self._job.get("state") == "done":
                self._job["repaired"] = True
            elif self._job.get("state") == "error":
                self._job["can_repair_pdf"] = False
                self._job["repair_attempted"] = True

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


class _PickerBridge:
    """JavaScript API exposed to the standalone file-picker window (``ui/picker.html``)."""

    def __init__(self, owner: WebApi) -> None:
        self._owner = owner
        self._drag_origin: tuple[int, int, float] | None = None
        self._resize_origin: tuple[int, int, int, int, float, str] | None = None

    def get_init(self) -> dict:
        return dict(self._owner._picker_config or {})

    def list_dir(
        self,
        path: str = "",
        operation_id: str = "",
        show_all: bool = False,
        custom_exts: list[str] | None = None,
    ) -> dict:
        return self._owner.list_picker_dir(path, operation_id, show_all, custom_exts)

    def preview_file(self, path: str) -> dict:
        return self._owner.preview_picker_file(path)

    def set_drag_paths(self, paths: list[str]) -> None:
        self._owner.set_drag_paths(paths)

    def confirm(self, paths: list[str]) -> None:
        authorized = self._owner.authorize_paths(paths)
        self._owner.close_picker_window(notify_cancel=False)
        self._owner._notify_main_picker_result("confirm", authorized)

    def cancel(self) -> None:
        self._owner.close_picker_window(notify_cancel=False)
        self._owner._notify_main_picker_result("cancel")

    def start_window_drag(self) -> list[int] | None:
        win = self._owner._picker_window
        if win is None:
            return None
        native, hwnd = _native_form(win)
        if native is not None and hwnd:
            rect = wintypes.RECT()
            if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                scale = float(getattr(native, "_scale", None) or _scale())
                self._drag_origin = (int(rect.left), int(rect.top), scale)
                return [int(rect.left), int(rect.top)]
        x = int(getattr(win, "x", 0) or 0)
        y = int(getattr(win, "y", 0) or 0)
        self._drag_origin = (x, y, 1.0)
        return [x, y]

    def drag_window(self, dx: float, dy: float) -> None:
        win = self._owner._picker_window
        if win is None or self._drag_origin is None:
            return
        start_x, start_y, scale = self._drag_origin
        native, hwnd = _native_form(win)
        if native is not None and hwnd:
            nx = start_x + round(dx * scale)
            ny = start_y + round(dy * scale)
            ctypes.windll.user32.SetWindowPos(hwnd, 0, nx, ny, 0, 0, 0x0001 | 0x0004 | 0x0010)
            return
        win.move(start_x + round(dx), start_y + round(dy))

    def start_window_resize(self, edge: str) -> list[int] | None:
        """Record the picker window bounds before resizing from an edge or corner."""
        self._resize_origin = _capture_resize_origin(self._owner._picker_window, edge)
        if self._resize_origin is None:
            return None
        l, t, r, b, _s, _e = self._resize_origin
        return [l, t, r - l, b - t]

    def resize_window(self, dx: float, dy: float) -> None:
        """Resize the picker window relative to the drag start point (logical DIP delta)."""
        _apply_resize_bounds(
            self._owner._picker_window, self._resize_origin, dx, dy, min_w=540, min_h=360,
        )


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
    ui_url = _serve_ui()
    api._ui_base_url = ui_url.rsplit("/", 1)[0]
    window = webview.create_window(
        WINDOW_TITLE,
        url=ui_url,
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
    window.events.loaded += lambda: (api._bind_drop_handlers(window), _disable_webview_zoom(window))
    window.events.shown += lambda: api._bind_native_hooks(window)
    window.events.closing += api.on_closing
    api.start_update_check()
    return window
