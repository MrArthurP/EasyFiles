"""Tray icon app: pick a PDF operation from the menu, choose the files, and save the result in Downloads."""

import ctypes
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from typing import Callable

import pystray
from PIL import Image, ImageTk

_ROOT = Path(__file__).resolve().parent
for _folder in ("main", "pdf", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))

import conversions
import operations
from downloads import output_name
from file_picker import choose_files

Handler = Callable[[tk.Tk], "Path | None"]
Job = Callable[[tk.Tk], None]
jobs: "queue.Queue[Job | None]" = queue.Queue()

PALETTE = {
    "border": "#3A3D47",
    "panel": "#1E1F24",
    "header": "#2A2C33",
    "hover": "#34363F",
    "text": "#F2F2F5",
    "muted": "#9A9DA8",
    "accent": "#C81E1E",
    "accent_hover": "#A81818",
}
FONT_FAMILY = "Segoe UI"
WINDOW_MARGIN = 12
_chooser: tk.Toplevel | None = None



def make_icon() -> Image.Image:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return Image.open(base / "assets" / "EF.png").convert("RGBA").resize((64, 64), Image.LANCZOS)


def _pick(
    root: tk.Tk, *, images: bool = False, multiple: bool = False,
    filetypes: list[tuple[str, str]] | None = None,
) -> list[Path] | None:
    return choose_files(images=images, multiple=multiple, parent=root, filetypes=filetypes) or None


def _ask_text(root: tk.Tk, title: str, prompt: str, initial: str = "", show: str | None = None) -> str | None:
    window = tk.Toplevel(root)
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.configure(bg=PALETTE["border"])
    result: dict[str, str | None] = {"value": None}

    def confirm(_: object = None) -> None:
        value = entry.get()
        if value.strip():
            result["value"] = value
            window.destroy()

    def cancel(_: object = None) -> None:
        window.destroy()

    card = tk.Frame(window, bg=PALETTE["panel"])
    card.pack(padx=1, pady=1)

    header = tk.Frame(card, bg=PALETTE["header"])
    header.pack(fill="x")
    tk.Label(
        header, text=title, bg=PALETTE["header"], fg=PALETTE["text"],
        font=(FONT_FAMILY, 12, "bold"), padx=16, pady=12,
    ).pack(side="left")
    close_button = _hover_label(header, "×", cancel, PALETTE["header"], font=(FONT_FAMILY, 14), padx=14)
    close_button.pack(side="right")

    tk.Frame(card, bg=PALETTE["accent"], height=2).pack(fill="x")
    tk.Label(
        card, text=prompt, bg=PALETTE["panel"], fg=PALETTE["muted"],
        font=(FONT_FAMILY, 9), anchor="w", padx=18, pady=10,
    ).pack(fill="x")

    field = tk.Frame(card, bg=PALETTE["border"])
    field.pack(fill="x", padx=18)
    entry = tk.Entry(
        field, bg=PALETTE["header"], fg=PALETTE["text"], insertbackground=PALETTE["text"],
        relief="flat", font=(FONT_FAMILY, 10), width=36,
    )
    entry.pack(fill="x", padx=1, pady=1, ipady=6)
    entry.insert(0, initial)
    if show:
        entry.config(show=show)
    entry.bind("<Return>", confirm)
    entry.bind("<Escape>", cancel)

    buttons = tk.Frame(card, bg=PALETTE["panel"])
    buttons.pack(fill="x", padx=18, pady=(14, 16))
    _hover_label(buttons, "Cancelar", cancel, PALETTE["panel"], fg=PALETTE["muted"], font=(FONT_FAMILY, 10), padx=14, pady=6).pack(side="left")
    _hover_label(buttons, "Confirmar", confirm, PALETTE["accent"], fg="#FFFFFF", font=(FONT_FAMILY, 10, "bold"), padx=18, pady=6, hover=PALETTE["accent_hover"]).pack(side="right")

    window.bind("<Escape>", cancel)
    _place_bottom_right(window, root)
    window.wait_visibility()
    window.grab_set()
    entry.focus_force()
    window.wait_window()
    return result["value"]


def _ask_output(root: tk.Tk, title: str, default: str) -> str | None:
    name = _ask_text(root, title, "Nome do arquivo em Downloads:", default)
    if name is None:
        return None
    name = name.strip()
    output_name(name)
    return name


def _on_single_pdf(
    root: tk.Tk, title: str, default_suffix: str, run: Callable[[Path, str], Path]
) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    name = _ask_output(root, title, f"{source.stem}_{default_suffix}")
    return run(source, name) if name else None


def merge(root: tk.Tk) -> Path | None:
    files = _pick(root, multiple=True)
    if not files:
        return None
    name = _ask_output(root, "Juntar PDFs", "juntado.pdf")
    return operations.merge_pdfs(files, name) if name else None


def split(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    folder = _ask_text(root, "Dividir em páginas", "Nome da pasta em Downloads:", f"{source.stem}_paginas")
    if folder is None:
        return None
    output_name(folder)
    return operations.split_pdf(source, folder)


def rotate(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    value = _ask_text(root, "Girar páginas", "Graus no sentido horário (90, 180 ou 270):", "90")
    if value is None:
        return None
    degrees = int(value)
    if degrees not in (90, 180, 270):
        raise ValueError("informe 90, 180 ou 270")
    source = files[0]
    name = _ask_output(root, "Girar páginas", f"{source.stem}_girado.pdf")
    return operations.rotate_pdf(source, name, degrees) if name else None


def extract_text(root: tk.Tk) -> Path | None:
    return _on_single_pdf(root, "Extrair texto", "texto.txt", operations.extract_text)


def protect(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    password = _ask_text(root, "Proteger com senha", "Senha:", show="*")
    if password is None:
        return None
    if _ask_text(root, "Proteger com senha", "Confirme a senha:", show="*") != password:
        raise ValueError("as senhas não coincidem")
    source = files[0]
    name = _ask_output(root, "Proteger com senha", f"{source.stem}_protegido.pdf")
    return operations.protect_pdf(source, name, password) if name else None


def images_to_pdf(root: tk.Tk) -> Path | None:
    images = _pick(root, images=True, multiple=True)
    if not images:
        return None
    name = _ask_output(root, "Imagens para PDF", "imagens.pdf")
    return operations.images_to_pdf(images, name) if name else None


def pdf_to_png(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    folder = _ask_text(root, "PDF para PNG", "Nome da pasta em Downloads:", f"{source.stem}_imagens")
    return conversions.pdf_to_png(source, folder.strip()) if folder else None


def pdf_to_word(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    name = _ask_output(root, "PDF para Word", f"{source.stem}.docx")
    return conversions.pdf_to_word(source, name) if name else None


def _office_to_pdf(root: tk.Tk, title: str, filetypes: list[tuple[str, str]]) -> Path | None:
    files = _pick(root, filetypes=filetypes)
    if not files:
        return None
    source = files[0]
    name = _ask_output(root, title, f"{source.stem}.pdf")
    return conversions.office_to_pdf(source, name) if name else None


def word_to_pdf(root: tk.Tk) -> Path | None:
    return _office_to_pdf(root, "Word para PDF", [("Documentos Word", "*.docx *.doc"), ("Todos os arquivos", "*.*")])


def powerpoint_to_pdf(root: tk.Tk) -> Path | None:
    return _office_to_pdf(root, "PowerPoint para PDF", [("Apresentações PowerPoint", "*.pptx *.ppt"), ("Todos os arquivos", "*.*")])


def watermark(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    text = _ask_text(root, "Marca d'água", "Texto da marca d'água:", "CONFIDENCIAL")
    if text is None:
        return None
    source = files[0]
    name = _ask_output(root, "Marca d'água", f"{source.stem}_marca.pdf")
    return operations.add_watermark(source, name, text) if name else None


def page_numbers(root: tk.Tk) -> Path | None:
    return _on_single_pdf(root, "Numerar páginas", "numerado.pdf", operations.add_page_numbers)


PDF_OPERATIONS: list[tuple[str, Handler]] = [
    ("Juntar PDFs", merge),
    ("Dividir em páginas", split),
    ("Girar páginas", rotate),
    ("Extrair texto", extract_text),
    ("Proteger com senha", protect),
    ("Marca d'água", watermark),
    ("Numerar páginas", page_numbers),
]

WORD_OPERATIONS: list[tuple[str, Handler]] = [("Word para PDF", word_to_pdf)]
POWERPOINT_OPERATIONS: list[tuple[str, Handler]] = [("PowerPoint para PDF", powerpoint_to_pdf)]
CONVERSIONS: list[tuple[str, Handler]] = [
    ("PDF para PNG", pdf_to_png),
    ("Imagens para PDF", images_to_pdf),
    ("PDF para Word", pdf_to_word),
    *WORD_OPERATIONS,
    *POWERPOINT_OPERATIONS,
]
CATEGORIES: list[tuple[str, list[tuple[str, Handler]]]] = [
    ("PDF", PDF_OPERATIONS),
    ("Word", WORD_OPERATIONS),
    ("PowerPoint", POWERPOINT_OPERATIONS),
    ("Conversor", CONVERSIONS),
]


def _execute(root: tk.Tk, label: str, handler: Handler) -> None:
    try:
        output = handler(root)
    except Exception as exc:
        messagebox.showerror(label, str(exc), parent=root)
        return
    if output is not None:
        messagebox.showinfo(label, f"Arquivo salvo em:\n{output}", parent=root)


def _work_area(root: tk.Tk) -> tuple[int, int, int, int]:
    """Área útil da tela sem a barra de tarefas: (esquerda, topo, direita, base)."""
    try:
        from ctypes import wintypes

        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
    except (AttributeError, OSError):
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def _place_bottom_right(window: tk.Toplevel, root: tk.Tk) -> None:
    """Canto inferior direito, logo acima da barra de tarefas, onde fica a bandeja."""
    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    _, _, right, bottom = _work_area(root)
    window.geometry(f"+{right - width - WINDOW_MARGIN}+{bottom - height - WINDOW_MARGIN}")


def _hover_label(
    parent: tk.Widget, text: str, command: Callable[[object], None], bg: str, *,
    fg: str | None = None, font: tuple = (FONT_FAMILY, 10), padx: int = 12, pady: int = 4,
    hover: str | None = None,
) -> tk.Label:
    base_fg = fg or PALETTE["text"]
    hover_bg = hover or PALETTE["hover"]
    label = tk.Label(parent, text=text, bg=bg, fg=base_fg, font=font, padx=padx, pady=pady, cursor="hand2")
    label.bind("<Enter>", lambda _: label.config(bg=hover_bg, fg=PALETTE["text"] if fg is None else base_fg))
    label.bind("<Leave>", lambda _: label.config(bg=bg, fg=base_fg))
    label.bind("<Button-1>", command)
    return label


def _menu_row(parent: tk.Frame, label: str, command: Callable[[], None]) -> None:
    row = tk.Label(
        parent, text=label, bg=PALETTE["panel"], fg=PALETTE["text"],
        font=(FONT_FAMILY, 10), anchor="w", padx=18, pady=8, cursor="hand2",
    )
    row.pack(fill="x")
    row.bind("<Enter>", lambda _: row.config(bg=PALETTE["hover"]))
    row.bind("<Leave>", lambda _: row.config(bg=PALETTE["panel"]))
    row.bind("<Button-1>", lambda _: command())


def _show_chooser(root: tk.Tk) -> None:
    global _chooser
    if _chooser is not None and _chooser.winfo_exists():
        _chooser.destroy()
        _chooser = None
        return

    window = tk.Toplevel(root)
    _chooser = window
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.configure(bg=PALETTE["border"])

    def close() -> None:
        global _chooser
        _chooser = None
        window.destroy()

    def choose(label: str, handler: Handler) -> None:
        close()
        _execute(root, label, handler)

    def close_if_unfocused() -> None:
        if not window.winfo_exists():
            return
        try:
            focused = window.focus_get()
        except KeyError:
            focused = None
        if focused is None:
            close()

    card = tk.Frame(window, bg=PALETTE["panel"])
    card.pack(padx=1, pady=1)

    header = tk.Frame(card, bg=PALETTE["header"])
    header.pack(fill="x")
    tk.Label(
        header, text="EasyFiles", bg=PALETTE["header"], fg=PALETTE["text"],
        font=(FONT_FAMILY, 12, "bold"), padx=16, pady=12,
    ).pack(side="left")
    close_button = tk.Label(
        header, text="×", bg=PALETTE["header"], fg=PALETTE["muted"],
        font=(FONT_FAMILY, 14), padx=14, cursor="hand2",
    )
    close_button.pack(side="right")
    close_button.bind("<Enter>", lambda _: close_button.config(fg=PALETTE["text"]))
    close_button.bind("<Leave>", lambda _: close_button.config(fg=PALETTE["muted"]))
    close_button.bind("<Button-1>", lambda _: close())

    tk.Frame(card, bg=PALETTE["accent"], height=2).pack(fill="x")
    content = tk.Frame(card, bg=PALETTE["panel"])
    content.pack(fill="x")

    def show_category(category: str | None = None) -> None:
        for child in content.winfo_children():
            child.destroy()
        tk.Label(
            content, text=f"Operações: {category}" if category else "Escolha o tipo de arquivo ou o conversor",
            bg=PALETTE["panel"], fg=PALETTE["muted"],
            font=(FONT_FAMILY, 9), anchor="w", padx=18, pady=10,
        ).pack(fill="x")
        if category is None:
            for label, _ in CATEGORIES:
                _menu_row(content, label, lambda name=label: show_category(name))
        else:
            _menu_row(content, "‹ Voltar", show_category)
            for name, handlers in CATEGORIES:
                if name == category:
                    for label, handler in handlers:
                        _menu_row(content, label, lambda l=label, h=handler: choose(l, h))
                    break
        _place_bottom_right(window, root)

    show_category()

    tk.Frame(card, bg=PALETTE["border"], height=1).pack(fill="x", pady=(8, 0))
    tk.Label(
        card, text="Resultados são salvos em Downloads", bg=PALETTE["panel"],
        fg=PALETTE["muted"], font=(FONT_FAMILY, 8), anchor="w", padx=18, pady=8,
    ).pack(fill="x")

    window.bind("<Escape>", lambda _: close())
    window.bind("<FocusOut>", lambda _: window.after(150, close_if_unfocused))

    _place_bottom_right(window, root)
    window.focus_force()



def _menu_action(label: str, handler: Handler) -> Callable[[pystray.Icon, pystray.MenuItem], None]:
    def action(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        jobs.put(lambda root: _execute(root, label, handler))

    return action


def _open_chooser(icon: pystray.Icon, item: pystray.MenuItem) -> None:
    jobs.put(_show_chooser)


def _quit(icon: pystray.Icon, item: pystray.MenuItem) -> None:
    jobs.put(None)


def _poll(root: tk.Tk, icon: pystray.Icon) -> None:
    while True:
        try:
            job = jobs.get_nowait()
        except queue.Empty:
            break
        if job is None:
            icon.stop()
            root.destroy()
            return
        job(root)
    root.after(200, _poll, root, icon)


def build_menu() -> pystray.Menu:
    category_items = [
        pystray.MenuItem(
            category,
            pystray.Menu(*(pystray.MenuItem(label, _menu_action(label, handler)) for label, handler in handlers)),
        )
        for category, handlers in CATEGORIES
    ]
    return pystray.Menu(
        # Clique esquerdo no ícone executa o item padrão; o clique direito abre o menu.
        pystray.MenuItem("Abrir EasyFiles", _open_chooser, default=True),
        pystray.Menu.SEPARATOR,
        *category_items,
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Sair", _quit),
    )


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def main() -> None:
    _enable_dpi_awareness()
    root = tk.Tk()
    root.withdraw()
    app_icon = ImageTk.PhotoImage(make_icon())
    root.iconphoto(True, app_icon)
    root.app_icon = app_icon
    icon = pystray.Icon("EasyFiles", make_icon(), "EasyFiles", build_menu())
    threading.Thread(target=icon.run, daemon=True).start()
    root.after(200, _poll, root, icon)
    root.mainloop()


if __name__ == "__main__":
    main()
