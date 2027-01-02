"""Lightweight, zero-dependency Windows splash screen shown while Poppings initializes.

Uses pure Win32 (User32/GDI32 via ctypes) on a dedicated daemon thread so it:
- Appears in ~20 ms — before pystray, pywebview, Pillow, PyMuPDF, or Office libs load.
- Never triggers Tkinter's cross-thread ``Tcl_AsyncDelete`` crash on shutdown.
- Draws the crisp multi-resolution ``assets/poppings.ico`` natively via ``DrawIconEx``.
"""

from __future__ import annotations

import ctypes
import os
import queue
import threading
import time
from pathlib import Path

_CARD_W = 328
_CARD_H = 216
_RADIUS = 14
_BAR_W = 256
_BAR_H = 8
_BAR_X = (_CARD_W - _BAR_W) // 2
_BAR_Y = 160

_GRAD_STOPS = (
    (0.00, (0x81, 0x8C, 0xF8)),  # Organizar (indigo)
    (0.20, (0x2D, 0xD4, 0xBF)),  # Otimizar (teal)
    (0.40, (0xA3, 0xD9, 0x77)),  # Extrair (lime)
    (0.58, (0xE2, 0xC0, 0x8D)),  # Segurança (gold)
    (0.74, (0xEC, 0x48, 0x99)),  # Pipeline (pink)
    (0.88, (0xE8, 0x79, 0xF9)),  # Converter (fuchsia)
    (1.00, (0xA7, 0x8B, 0xFA)),  # Editar (violet)
)


def _rgb(r: int, g: int, b: int) -> int:
    return (b << 16) | (g << 8) | r


def _lerp_rgb_tuple(t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    for i in range(len(_GRAD_STOPS) - 1):
        t0, c0 = _GRAD_STOPS[i]
        t1, c1 = _GRAD_STOPS[i + 1]
        if t <= t1:
            local = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return (
                int(round(c0[0] + (c1[0] - c0[0]) * local)),
                int(round(c0[1] + (c1[1] - c0[1]) * local)),
                int(round(c0[2] + (c1[2] - c0[2]) * local)),
            )
    return _GRAD_STOPS[-1][1]


_BG_REF = _rgb(0x1E, 0x1F, 0x24)
_BORDER_REF = _rgb(0x34, 0x36, 0x3E)
_TRACK_REF = _rgb(0x15, 0x16, 0x1A)
_TRACK_BORDER_REF = _rgb(0x2C, 0x2E, 0x36)
_BADGE_BG_REF = _rgb(0x15, 0x16, 0x1A)
_BADGE_HALO_REF = _rgb(0x28, 0x2A, 0x32)
_TEXT_REF = _rgb(0xF2, 0xF2, 0xF4)
_MUTED_REF = _rgb(0x9A, 0x9C, 0xA6)
_PCT_REF = _rgb(0xCB, 0xD5, 0xE1)


def _close_pyinstaller_splash() -> None:
    try:
        import pyi_splash  # type: ignore[import-not-found]

        if pyi_splash.is_alive():
            pyi_splash.close()
    except Exception:
        pass


class SplashScreen:
    """Thread-safe centered startup splash with smooth progress bar and native EF logo."""

    def __init__(
        self,
        *,
        logo_path: Path | None = None,
        title: str = "Poppings",
        version: str = "",
        initial_message: str = "Iniciando Poppings…",
        enabled: bool = True,
    ) -> None:
        self._logo_path = logo_path
        self._title = title
        self._version = version
        self._enabled = bool(enabled) and (os.name == "nt")
        self._queue: queue.Queue[tuple] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._closed = threading.Event()
        self._target_pct = 0.0
        self._message = initial_message

    def start(self, initial_percent: int = 8, message: str | None = None) -> None:
        if not self._enabled or self._thread is not None:
            return
        self._target_pct = float(max(0, min(100, int(initial_percent))))
        if message is not None:
            self._message = str(message)
        self._thread = threading.Thread(target=self._run_win32, name="PoppingsSplash", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=1.5)

    def update(self, percent: int, message: str | None = None) -> None:
        clamped = float(max(0, min(100, int(percent))))
        if clamped > self._target_pct:
            self._target_pct = clamped
        if message is not None:
            self._message = str(message)
        if not self._enabled or self._closed.is_set():
            return
        self._queue.put(("update", self._target_pct, self._message))

    def close(self, *, wait: bool = False, timeout: float = 1.5) -> None:
        if not self._enabled or self._closed.is_set():
            return
        self._queue.put(("close",))
        if wait and self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _run_win32(self) -> None:  # pragma: no cover - GUI loop exercised by smoke test
        from ctypes import wintypes

        _close_pyinstaller_splash()

        # Use PRIVATE WinDLL instances so setting .argtypes/.restype for 64-bit safety
        # never mutates the global ctypes.windll.user32 used by pywebview/winforms.
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        # Enable System DPI awareness BEFORE reading DPI/metrics or creating the window,
        # matching main/webapp.py so the splash never flips from blurry/virtualized to
        # native pixels (or jumps off-center) when webapp/pywebview loads mid-startup.
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass

        # DPI-aware sizing so card stays crisp on 125%/150% Windows displays
        scale = 1.0
        try:
            dpi = user32.GetDpiForSystem()
            if dpi and dpi > 0:
                scale = float(dpi) / 96.0
        except Exception:
            pass

        def _s(px: float) -> int:
            return int(round(px * scale))

        w = _s(_CARD_W)
        h = _s(_CARD_H)
        rad = _s(_RADIUS)

        WS_POPUP = 0x80000000
        WS_EX_TOPMOST = 0x00000008
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_LAYERED = 0x00080000
        LWA_ALPHA = 0x00000002
        WM_DESTROY = 0x0002
        WM_PAINT = 0x000F
        WM_ERASEBKGND = 0x0014
        PM_REMOVE = 0x0001
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        DI_NORMAL = 0x0003
        TRANSPARENT = 1
        NULL_BRUSH = 5
        FW_BOLD = 700
        FW_NORMAL = 400
        CLEARTYPE_QUALITY = 5
        DT_LEFT = 0x0000
        DT_CENTER = 0x0001
        DT_RIGHT = 0x0002
        DT_VCENTER = 0x0004
        DT_SINGLELINE = 0x0020
        DT_END_ELLIPSIS = 0x8000

        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
                ("hIconSm", wintypes.HICON),
            ]

        class PAINTSTRUCT(ctypes.Structure):
            _fields_ = [
                ("hdc", wintypes.HDC),
                ("fErase", wintypes.BOOL),
                ("rcPaint", wintypes.RECT),
                ("fRestore", wintypes.BOOL),
                ("fIncUpdate", wintypes.BOOL),
                ("rgbReserved", ctypes.c_byte * 32),
            ]

        class MSG(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("message", wintypes.UINT),
                ("wParam", wintypes.WPARAM),
                ("lParam", wintypes.LPARAM),
                ("time", wintypes.DWORD),
                ("pt", wintypes.POINT),
            ]

        # Configure pointer-safe return/arg types for 64-bit Windows
        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
        user32.SetWindowRgn.restype = ctypes.c_int
        user32.BeginPaint.argtypes = [wintypes.HWND, ctypes.c_void_p]
        user32.BeginPaint.restype = wintypes.HDC
        user32.EndPaint.argtypes = [wintypes.HWND, ctypes.c_void_p]
        user32.FillRect.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.HBRUSH]
        user32.DrawIconEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HICON, ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.HBRUSH, wintypes.UINT]
        user32.DrawTextW.argtypes = [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p, wintypes.UINT]
        user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.COLORREF, wintypes.BYTE, wintypes.DWORD]
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UpdateWindow.argtypes = [wintypes.HWND]
        user32.InvalidateRect.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.BOOL]
        user32.DestroyWindow.argtypes = [wintypes.HWND]
        user32.DestroyIcon.argtypes = [wintypes.HICON]
        gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
        gdi32.CreateCompatibleDC.restype = wintypes.HDC
        gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
        gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
        gdi32.CreateSolidBrush.argtypes = [wintypes.COLORREF]
        gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
        gdi32.CreatePen.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.COLORREF]
        gdi32.CreatePen.restype = wintypes.HPEN
        gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        gdi32.CreateRoundRectRgn.restype = wintypes.HRGN
        gdi32.CreateFontW.restype = wintypes.HFONT
        gdi32.GetStockObject.argtypes = [ctypes.c_int]
        gdi32.GetStockObject.restype = wintypes.HGDIOBJ
        gdi32.RoundRect.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        gdi32.SetBkMode.argtypes = [wintypes.HDC, ctypes.c_int]
        gdi32.SetTextColor.argtypes = [wintypes.HDC, wintypes.COLORREF]
        gdi32.SelectClipRgn.argtypes = [wintypes.HDC, wintypes.HRGN]
        gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
        gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        gdi32.SelectObject.restype = wintypes.HGDIOBJ
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteDC.argtypes = [wintypes.HDC]

        # Create reusable GDI assets
        bg_brush = gdi32.CreateSolidBrush(_BG_REF)
        border_pen = gdi32.CreatePen(0, max(1, _s(1)), _BORDER_REF)
        halo_brush = gdi32.CreateSolidBrush(_BADGE_HALO_REF)
        badge_brush = gdi32.CreateSolidBrush(_BADGE_BG_REF)
        track_brush = gdi32.CreateSolidBrush(_TRACK_REF)
        track_pen = gdi32.CreatePen(0, 1, _TRACK_BORDER_REF)
        null_brush = gdi32.GetStockObject(NULL_BRUSH)

        font_title = gdi32.CreateFontW(-_s(21), 0, 0, 0, FW_BOLD, 0, 0, 0, 1, 0, 0, CLEARTYPE_QUALITY, 0, "Segoe UI")
        font_ver = gdi32.CreateFontW(-_s(12), 0, 0, 0, FW_NORMAL, 0, 0, 0, 1, 0, 0, CLEARTYPE_QUALITY, 0, "Segoe UI")
        font_msg = gdi32.CreateFontW(-_s(11), 0, 0, 0, FW_NORMAL, 0, 0, 0, 1, 0, 0, CLEARTYPE_QUALITY, 0, "Segoe UI")
        font_pct = gdi32.CreateFontW(-_s(11), 0, 0, 0, FW_BOLD, 0, 0, 0, 1, 0, 0, CLEARTYPE_QUALITY, 0, "Segoe UI")

        # Resolve crisp .ico logo (prefer poppings.ico next to poppings.png)
        h_icon = None
        icon_size = _s(68)
        ico_candidates: list[Path] = []
        if self._logo_path is not None:
            ico_candidates.append(self._logo_path.with_suffix(".ico"))
            ico_candidates.append(self._logo_path.parent / "poppings.ico")
        for cand in ico_candidates:
            if cand.is_file():
                h_icon = user32.LoadImageW(None, str(cand), IMAGE_ICON, icon_size, icon_size, LR_LOADFROMFILE)
                if h_icon:
                    break

        state = {
            "display_pct": 0.0,
            "target_pct": self._target_pct,
            "msg": self._message,
            "alpha": 0.0,
            "closing": False,
        }

        def _paint_card(hdc_screen) -> None:
            mem_dc = gdi32.CreateCompatibleDC(hdc_screen)
            bmp = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
            old_bmp = gdi32.SelectObject(mem_dc, bmp)
            try:
                full_rc = wintypes.RECT(0, 0, w, h)
                user32.FillRect(mem_dc, ctypes.byref(full_rc), bg_brush)

                # Top tri-color accent hairline
                accent_x0 = _s(12)
                accent_w = w - _s(24)
                accent_h = max(2, _s(3))
                steps = 48
                for i in range(steps):
                    rx0 = accent_x0 + int(accent_w * i / steps)
                    rx1 = accent_x0 + int(accent_w * (i + 1) / steps) + 1
                    r, g, b = _lerp_rgb_tuple(i / max(1, steps - 1))
                    br = gdi32.CreateSolidBrush(_rgb(r, g, b))
                    rc = wintypes.RECT(rx0, 0, rx1, accent_h)
                    user32.FillRect(mem_dc, ctypes.byref(rc), br)
                    gdi32.DeleteObject(br)

                # Rounded outer border
                old_pen = gdi32.SelectObject(mem_dc, border_pen)
                old_br = gdi32.SelectObject(mem_dc, null_brush)
                gdi32.RoundRect(mem_dc, 0, 0, w - 1, h - 1, rad * 2, rad * 2)

                # Centered logo (render the full icon directly without a second box around it)
                cx = w // 2
                bh = _s(34)
                by0 = _s(26)
                by1 = by0 + bh * 2
                if h_icon:
                    user32.DrawIconEx(
                        mem_dc,
                        cx - icon_size // 2,
                        (by0 + by1 - icon_size) // 2,
                        h_icon,
                        icon_size,
                        icon_size,
                        0,
                        None,
                        DI_NORMAL,
                    )
                else:
                    hp = _s(4)
                    gdi32.SelectObject(mem_dc, gdi32.GetStockObject(8))  # NULL_PEN
                    gdi32.SelectObject(mem_dc, halo_brush)
                    gdi32.RoundRect(mem_dc, cx - bh - hp, by0 - hp, cx + bh + hp, by1 + hp, _s(34), _s(34))
                    gdi32.SelectObject(mem_dc, border_pen)
                    gdi32.SelectObject(mem_dc, badge_brush)
                    gdi32.RoundRect(mem_dc, cx - bh, by0, cx + bh, by1, _s(28), _s(28))
                    gdi32.SetBkMode(mem_dc, TRANSPARENT)
                    gdi32.SelectObject(mem_dc, font_title)
                    gdi32.SetTextColor(mem_dc, _rgb(0x81, 0x8C, 0xF8))
                    rc_p = wintypes.RECT(cx - bh, by0, cx + bh, by1)
                    user32.DrawTextW(mem_dc, "P", -1, ctypes.byref(rc_p), DT_CENTER | DT_VCENTER | DT_SINGLELINE)

                # Title & version
                gdi32.SetBkMode(mem_dc, TRANSPARENT)
                gdi32.SelectObject(mem_dc, font_title)
                gdi32.SetTextColor(mem_dc, _TEXT_REF)
                rc_t = wintypes.RECT(_s(16), _s(104), w - _s(16), _s(132))
                user32.DrawTextW(mem_dc, self._title, -1, ctypes.byref(rc_t), DT_CENTER | DT_VCENTER | DT_SINGLELINE)

                if self._version:
                    gdi32.SelectObject(mem_dc, font_ver)
                    gdi32.SetTextColor(mem_dc, _MUTED_REF)
                    rc_v = wintypes.RECT(_s(16), _s(131), w - _s(16), _s(149))
                    user32.DrawTextW(mem_dc, f"v{self._version}", -1, ctypes.byref(rc_v), DT_CENTER | DT_VCENTER | DT_SINGLELINE)

                # Progress bar track (pill)
                bx0 = _s(_BAR_X)
                by_t = _s(_BAR_Y)
                bx1 = bx0 + _s(_BAR_W)
                by_b = by_t + max(6, _s(_BAR_H))
                bh_bar = by_b - by_t
                gdi32.SelectObject(mem_dc, track_pen)
                gdi32.SelectObject(mem_dc, track_brush)
                gdi32.RoundRect(mem_dc, bx0, by_t, bx1, by_b, bh_bar, bh_bar)

                # Progress bar gradient fill clipped to rounded pill region
                pct = max(0.0, min(100.0, state["display_pct"]))
                inner_w = max(0, (bx1 - bx0 - 2))
                fill_w = int(round(inner_w * pct / 100.0))
                if fill_w > 0:
                    fx0 = bx0 + 1
                    fy0 = by_t + 1
                    fx1 = fx0 + fill_w
                    fy1 = by_b - 1
                    fh = fy1 - fy0
                    clip_rgn = gdi32.CreateRoundRectRgn(fx0, fy0, fx1 + 1, fy1 + 1, fh, fh)
                    gdi32.SelectClipRgn(mem_dc, clip_rgn)
                    segs = max(1, min(40, fill_w // 4))
                    for i in range(segs):
                        sx0 = fx0 + int(fill_w * i / segs)
                        sx1 = fx0 + int(fill_w * (i + 1) / segs) + 1
                        t_pos = ((sx0 - fx0) + (sx1 - sx0) * 0.5) / max(1.0, float(inner_w))
                        r, g, b = _lerp_rgb_tuple(t_pos)
                        fbr = gdi32.CreateSolidBrush(_rgb(r, g, b))
                        frc = wintypes.RECT(sx0, fy0, sx1, fy1)
                        user32.FillRect(mem_dc, ctypes.byref(frc), fbr)
                        gdi32.DeleteObject(fbr)
                    gdi32.SelectClipRgn(mem_dc, None)
                    gdi32.DeleteObject(clip_rgn)

                # Status text (left) & percentage (right)
                rc_msg = wintypes.RECT(bx0, by_b + _s(7), bx1 - _s(38), by_b + _s(27))
                gdi32.SelectObject(mem_dc, font_msg)
                gdi32.SetTextColor(mem_dc, _MUTED_REF)
                user32.DrawTextW(mem_dc, state["msg"], -1, ctypes.byref(rc_msg), DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS)

                rc_pct = wintypes.RECT(bx1 - _s(40), by_b + _s(7), bx1, by_b + _s(27))
                gdi32.SelectObject(mem_dc, font_pct)
                gdi32.SetTextColor(mem_dc, _PCT_REF)
                user32.DrawTextW(mem_dc, f"{int(round(pct))}%", -1, ctypes.byref(rc_pct), DT_RIGHT | DT_VCENTER | DT_SINGLELINE)

                gdi32.SelectObject(mem_dc, old_pen)
                gdi32.SelectObject(mem_dc, old_br)
                gdi32.BitBlt(hdc_screen, 0, 0, w, h, mem_dc, 0, 0, 0x00CC0020)  # SRCCOPY
            finally:
                gdi32.SelectObject(mem_dc, old_bmp)
                gdi32.DeleteObject(bmp)
                gdi32.DeleteDC(mem_dc)

        def _wndproc(hwnd, msg, wparam, lparam):
            if msg == WM_ERASEBKGND:
                return 1
            if msg == WM_PAINT:
                ps = PAINTSTRUCT()
                hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
                if hdc:
                    _paint_card(hdc)
                user32.EndPaint(hwnd, ctypes.byref(ps))
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        wndproc_cb = WNDPROC(_wndproc)
        h_inst = kernel32.GetModuleHandleW(None)
        class_name = f"PoppingsSplash_{threading.get_ident()}"

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = wndproc_cb
        wc.hInstance = h_inst
        wc.hCursor = user32.LoadCursorW(None, 32512)  # IDC_ARROW
        wc.hbrBackground = bg_brush
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        def _center_rect() -> tuple[int, int, int, int]:
            sw_cur = user32.GetSystemMetrics(0)
            sh_cur = user32.GetSystemMetrics(1)
            return max(0, (sw_cur - w) // 2), max(0, (sh_cur - h) // 2), sw_cur, sh_cur

        pos_x, pos_y, _sw0, _sh0 = _center_rect()

        hwnd = user32.CreateWindowExW(
            WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED,
            class_name,
            self._title,
            WS_POPUP,
            pos_x,
            pos_y,
            w,
            h,
            None,
            None,
            h_inst,
            None,
        )
        if not hwnd:
            self._ready.set()
            self._closed.set()
            return

        rgn = gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, rad * 2, rad * 2)
        if rgn:
            user32.SetWindowRgn(hwnd, rgn, True)
        user32.SetLayeredWindowAttributes(hwnd, 0, 0, LWA_ALPHA)
        user32.ShowWindow(hwnd, 5)  # SW_SHOW
        user32.UpdateWindow(hwnd)
        self._ready.set()

        # Keep the splash anchored to the exact center if display metrics change mid-boot
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        last_sw_sh = (_sw0, _sh0)

        msg = MSG()
        try:
            while True:
                while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
                    if msg.message == 0x0012:  # WM_QUIT
                        return
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))

                cx_pos, cy_pos, cur_sw, cur_sh = _center_rect()
                if (cur_sw, cur_sh) != last_sw_sh:
                    last_sw_sh = (cur_sw, cur_sh)
                    user32.SetWindowPos(hwnd, None, cx_pos, cy_pos, w, h, 0x0004 | 0x0010)  # SWP_NOZORDER | SWP_NOACTIVATE

                dirty = False
                while True:
                    try:
                        ev = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if ev[0] == "update":
                        _k, target_pct, text = ev
                        if target_pct > state["target_pct"]:
                            state["target_pct"] = target_pct
                            dirty = True
                        if text and text != state["msg"]:
                            state["msg"] = text
                            dirty = True
                    elif ev[0] == "close":
                        state["closing"] = True
                        state["target_pct"] = 100.0
                        dirty = True

                # Smooth ease toward target progress
                diff = state["target_pct"] - state["display_pct"]
                if abs(diff) > 0.25:
                    state["display_pct"] = min(state["target_pct"], state["display_pct"] + max(0.9, diff * 0.24))
                    dirty = True
                elif state["display_pct"] != state["target_pct"]:
                    state["display_pct"] = state["target_pct"]
                    dirty = True

                # Fade-in / fade-out
                if state["closing"]:
                    state["alpha"] = max(0.0, state["alpha"] - 0.14)
                    user32.SetLayeredWindowAttributes(hwnd, 0, int(round(state["alpha"] * 255)), LWA_ALPHA)
                    if state["alpha"] <= 0.02:
                        user32.DestroyWindow(hwnd)
                        break
                elif state["alpha"] < 1.0:
                    state["alpha"] = min(1.0, state["alpha"] + 0.22)
                    user32.SetLayeredWindowAttributes(hwnd, 0, int(round(state["alpha"] * 255)), LWA_ALPHA)

                if dirty:
                    user32.InvalidateRect(hwnd, None, False)
                    user32.UpdateWindow(hwnd)
                time.sleep(0.016)
        finally:
            if h_icon:
                user32.DestroyIcon(h_icon)
            for obj in (bg_brush, border_pen, halo_brush, badge_brush, track_brush, track_pen, font_title, font_ver, font_msg, font_pct):
                gdi32.DeleteObject(obj)
            user32.UnregisterClassW(class_name, h_inst)
            self._ready.set()
            self._closed.set()
