"""Tray icon app: the notification-area icon opens the EasyFiles window (HTML interface in ui/)."""

import sys
import threading
from pathlib import Path

import pystray
import webview
from PIL import Image

_ROOT = Path(__file__).resolve().parent
for _folder in ("main", "pdf", "word", "powerpoint", "convert", "pipeline"):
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

    def operation_items(operation_ids: tuple[str, ...]) -> list[pystray.MenuItem]:
        return [pystray.MenuItem(OPERATIONS[op_id].label, open_operation(op_id)) for op_id in operation_ids]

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

    category_items = [pystray.MenuItem(category.label, category_menu(category)) for category in CATEGORIES]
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
    window = create_window(api)
    if "--show" in sys.argv[1:]:
        shown = False

        def _show_on_load() -> None:
            nonlocal shown
            if not shown:
                shown = True
                api.show(None)

        window.events.loaded += _show_on_load
    icon = pystray.Icon("EasyFiles", make_icon(), "EasyFiles", build_menu(api))
    api.set_quit_callback(icon.stop)
    threading.Thread(target=icon.run, daemon=True).start()
    webview.start()  # runs the GUI loop on the main thread until the window is destroyed (Sair)


if __name__ == "__main__":
    main()
