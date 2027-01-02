"""Tray icon app: the notification-area icon opens the Poppings window (HTML interface in ui/)."""

import ctypes
import os
import sys
import threading
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
for _folder in ("main", "pdf", "word", "powerpoint", "excel", "convert", "pipeline"):
    sys.path.insert(0, str(_ROOT / _folder))

BASE = Path(getattr(sys, "_MEIPASS", _ROOT))
_WAKE_EVENT_NAME = "Local\\Poppings_ShowWindow_Event"
_APP_USER_MODEL_ID = "Poppings.Desktop"


def _icon_ico_path() -> Path:
    return BASE / "assets" / "poppings.ico"


def _set_app_user_model_id() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(_APP_USER_MODEL_ID)
    except Exception:
        pass


def make_icon():
    from PIL import Image, ImageDraw

    for candidate in (BASE / "assets" / "poppings.png", _icon_ico_path()):
        try:
            if candidate.is_file():
                return Image.open(candidate).convert("RGBA").resize((64, 64), Image.LANCZOS)
        except OSError:
            continue

    # Last-resort fallback so a transient temp-dir lock never prevents the tray from starting.
    img = Image.new("RGBA", (64, 64), (30, 31, 36, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((2, 2, 62, 62), radius=12, outline=(129, 140, 248, 255), width=3)
    draw.pieslice((12, 14, 52, 50), start=180, end=360, fill=(255, 255, 255, 255))
    draw.line((32, 32, 32, 49), fill=(255, 255, 255, 255), width=4)
    draw.arc((24, 44, 34, 54), start=0, end=180, fill=(255, 255, 255, 255), width=4)
    return img


def build_menu(api, categories=None, operations=None):
    import pystray

    if categories is None or operations is None:
        from catalog import CATEGORIES, OPERATIONS

        categories = CATEGORIES if categories is None else categories
        operations = OPERATIONS if operations is None else operations

    def open_operation(op_id: str):
        return lambda icon, item: api.show(op_id)

    def quit_app(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        api.quit()
        icon.stop()

    def operation_items(operation_ids: tuple[str, ...]) -> list[pystray.MenuItem]:
        return [pystray.MenuItem(operations[op_id].label, open_operation(op_id)) for op_id in operation_ids]

    def group_menu(group) -> pystray.Menu:
        items = [pystray.MenuItem(child.label, group_menu(child)) for child in group.groups]
        items.extend(operation_items(group.operations))
        return pystray.Menu(*items)

    def category_menu(category) -> pystray.Menu:
        if len(category.groups) == 1 and not category.groups[0].groups:
            return pystray.Menu(*operation_items(category.operations))
        return pystray.Menu(*(
            pystray.MenuItem(group.label, group_menu(group))
            for group in category.groups
        ))

    category_items = [pystray.MenuItem(category.label, category_menu(category)) for category in categories]
    return pystray.Menu(
        # Clique esquerdo no ícone executa o item padrão; o clique direito abre o menu.
        pystray.MenuItem("Abrir Poppings", lambda icon, item: api.show(None), default=True),
        pystray.Menu.SEPARATOR,
        *category_items,
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", quit_app),
    )


def _claim_single_instance(show_existing: bool) -> int | None:
    """Ensure only one tray instance runs; return event handle for primary instance, else None."""
    if os.name != "nt":
        return None
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateEventW(None, False, False, _WAKE_EVENT_NAME)
    if not handle:
        return None
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        if show_existing:
            kernel32.SetEvent(handle)
        kernel32.CloseHandle(handle)
        return None
    return int(handle)


def main() -> None:
    show_on_start = "--tray" not in sys.argv[1:] and "--hidden" not in sys.argv[1:]
    wake_handle = _claim_single_instance(show_existing=show_on_start)
    if os.name == "nt" and wake_handle is None:
        return

    if os.name == "nt":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
        _set_app_user_model_id()

    from app_info import APP_VERSION
    from splash import SplashScreen

    splash = SplashScreen(
        logo_path=BASE / "assets" / "poppings.png",
        title="Poppings",
        version=APP_VERSION,
        initial_message="Iniciando Poppings…",
        enabled=show_on_start,
    )
    splash.start(10, "Iniciando Poppings…")

    try:
        splash.update(25, "Preparando bandeja do sistema…")
        import pystray

        splash.update(45, "Carregando catálogo de ferramentas…")
        from catalog import CATEGORIES, OPERATIONS

        splash.update(65, "Carregando visualizadores e conversores…")
        import webview
        from webapp import WebApi, create_window

        splash.update(82, "Inicializando janela principal…")
        api = WebApi()
        window = create_window(api)
        icon = pystray.Icon("Poppings", make_icon(), "Poppings", build_menu(api, CATEGORIES, OPERATIONS))
        api.set_quit_callback(icon.stop)
        threading.Thread(target=icon.run, daemon=True).start()

        if wake_handle is not None:
            def _watch_wake_event() -> None:
                kernel32 = ctypes.windll.kernel32
                while not api.quitting:
                    wait_rc = kernel32.WaitForSingleObject(wake_handle, 500)
                    if wait_rc == 0 and not api.quitting:
                        api.show(None)

            threading.Thread(target=_watch_wake_event, daemon=True).start()

        def _startup() -> None:
            if show_on_start:
                splash.update(92, "Carregando interface…")
                window.events.shown.wait(15)
                window.events.loaded.wait(15)
                splash.update(100, "Pronto!")
                time.sleep(0.18)
                splash.close(wait=False)
                api.show(None)
            else:
                splash.close(wait=False)

        ico_path = _icon_ico_path()
        webview.start(
            _startup,
            icon=str(ico_path) if ico_path.is_file() else None,
        )  # runs the GUI loop on the main thread until the window is destroyed (Sair)
    finally:
        splash.close(wait=True, timeout=0.8)
        if wake_handle is not None:
            ctypes.windll.kernel32.CloseHandle(wake_handle)


if __name__ == "__main__":
    main()
