"""Tray icon app: the notification-area icon opens the EasyFiles window (HTML interface in ui/)."""

import sys
import threading
from pathlib import Path

import pystray
import webview
from PIL import Image

_ROOT = Path(__file__).resolve().parent
for _folder in ("main", "pdf", "word", "powerpoint", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))

from catalog import CATEGORIES, OPERATIONS  # noqa: E402
from webapp import WebApi, create_window  # noqa: E402

BASE = Path(getattr(sys, "_MEIPASS", _ROOT))


def make_icon() -> Image.Image:
    return Image.open(BASE / "assets" / "EF.png").convert("RGBA").resize((64, 64), Image.LANCZOS)


def build_menu(api: WebApi) -> pystray.Menu:
    def open_operation(op_id: str):
        return lambda icon, item: api.show(op_id)

    def quit_app(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        api.quit()
        icon.stop()

    category_items = [
        pystray.MenuItem(
            category.label,
            pystray.Menu(*(pystray.MenuItem(OPERATIONS[op_id].label, open_operation(op_id)) for op_id in category.operations)),
        )
        for category in CATEGORIES
    ]
    return pystray.Menu(
        # Clique esquerdo no ícone executa o item padrão; o clique direito abre o menu.
        pystray.MenuItem("Abrir EasyFiles", lambda icon, item: api.show(None), default=True),
        pystray.Menu.SEPARATOR,
        *category_items,
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", quit_app),
    )


def main() -> None:
    api = WebApi()
    create_window(api)
    icon = pystray.Icon("EasyFiles", make_icon(), "EasyFiles", build_menu(api))
    threading.Thread(target=icon.run, daemon=True).start()
    webview.start()  # runs the GUI loop on the main thread until the window is destroyed (Sair)


if __name__ == "__main__":
    main()
