"""Tray icon app: pick a PDF operation from the menu, choose the files, and save the result in Downloads."""

import ctypes
import os
import queue
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable, TypeVar

import pystray
from PIL import Image, ImageDraw, ImageFont, ImageTk

_ROOT = Path(__file__).resolve().parent
for _folder in ("main", "pdf", "convert"):
    sys.path.insert(0, str(_ROOT / _folder))

import app_settings
import conversions
import operations
from downloads import downloads_dir, output_name
from file_picker import choose_files

Handler = Callable[[tk.Tk], "Path | None"]
T = TypeVar("T")
Job = Callable[[tk.Tk], None]
# label, handler, Font Awesome icon codepoint, tile color
Operation = tuple[str, Handler, str, str]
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
    "dim": "#7E7E82",  # text of disabled settings: the text color at reduced opacity
}
# Tile colors by file type; operations that take multiple input files (merge,
# images-to-pdf) use the neutral "multi" color instead of their type's color.
COLORS = {
    "pdf": "#C81E1E",
    "word": "#2B579A",
    "powerpoint": "#D24726",
    "multi": "#6B6E76",
}
FONT_FAMILY = "Segoe UI"
WINDOW_MARGIN = 12
TILE_SIZE = 32
TILE_COLUMNS = 2
WINDOW_RADIUS = 12
FADE_MS = 160
OPEN_OFFSET = 24  # px the chooser rises from when it opens
OPEN_MS = 220
BUSY_MIN_MS = 800  # progress window stays on screen at least this long, even for quick jobs
TYPE_MS = 22  # delay per character of the tooltip typing effect
JUMP_STEP_MS = 35
APPEAR_JUMP = (-8, 0, -3, 0)  # icon offsets when tiles appear
HOVER_RISE = (-2, -4, -5)  # icon offsets when the mouse enters a tile: rise, no bounce
HOVER_DROP = (-3, -1, 0)  # icon offsets when the mouse leaves a tile: back down
APPEAR_STAGGER_MS = 70
HOVER_POLL_MS = 60  # how often a tile checks whether the mouse is over it
# Settings the user can turn on/off from the gear screen, with their menu labels.
SETTING_LABELS = [
    ("window_animation", "Subir a janela"),
    ("icon_appear_animation", "Ícones pulando ao abrir"),
    ("icon_hover_animation", "Ícones ao passar o mouse"),
    ("tooltip_typing_animation", "Texto digitando"),
]
SETTINGS = app_settings.load()
# Tooltip of the "?" next to the page-selection box (typed out like the other tooltips).
PAGES_HELP = "Ex.: 1, 2-3, 6\nvírgula separa; hífen indica intervalo\nvazio = todas as páginas"
TILE_PAD = 4
GRID_PAD = 6
CELL_SIZE = TILE_SIZE + 2 * TILE_PAD + 2 * GRID_PAD
# Width that fits the two-column grid; header and footer text are limited to it.
CHOOSER_WIDTH = TILE_COLUMNS * CELL_SIZE + 2 * (GRID_PAD + 6)
# Font Awesome 6 Free Solid codepoints (font in assets/fonts)
ICONS = {
    "file-pdf": "\uf1c1",
    "file-word": "\uf1c2",
    "file-powerpoint": "\uf1c4",
    "file-image": "\uf1c5",
    "file-export": "\uf56e",
    "file-lines": "\uf15c",
    "arrow-right-arrow-left": "\uf0ec",
    "object-group": "\uf247",
    "scissors": "\uf0c4",
    "rotate-right": "\uf2f9",
    "lock": "\uf023",
    "droplet": "\uf043",
    "list-ol": "\uf0cb",
    "images": "\uf302",
    "gear": "\uf013",
    "chevron-left": "\uf053",
    "circle-question": "\uf059",
}
_chooser: tk.Toplevel | None = None
# Accent line color of the dialogs: follows the file type selected in the chooser.
_accent_color = PALETTE["accent"]
_icon_font_cache: dict[int, "ImageFont.ImageFont"] = {}
_tile_cache: dict[tuple[str, str, int], ImageTk.PhotoImage] = {}
_glyph_cache: dict[tuple[str, str, int], ImageTk.PhotoImage] = {}


def make_icon() -> Image.Image:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return Image.open(base / "assets" / "EF.png").convert("RGBA").resize((64, 64), Image.LANCZOS)


def _icon_font(pixel_size: int) -> ImageFont.ImageFont:
    """Font Awesome Solid font, bundled in assets/fonts."""
    cached = _icon_font_cache.get(pixel_size)
    if cached is None:
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        cached = ImageFont.truetype(str(base / "assets" / "fonts" / "fa-solid-900.ttf"), pixel_size)
        _icon_font_cache[pixel_size] = cached
    return cached


def _tile_image(color: str, icon: str, size: int = TILE_SIZE) -> ImageTk.PhotoImage:
    """Render (and cache) a rounded, colored square with a white icon."""
    key = (color, icon, size)
    cached = _tile_cache.get(key)
    if cached is not None:
        return cached
    scale = 4
    big = size * scale
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=big // 5, fill=color)
    font = _icon_font(big // 2)
    bbox = draw.textbbox((0, 0), icon, font=font)
    width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        ((big - width) / 2 - bbox[0], (big - height) / 2 - bbox[1]),
        icon, font=font, fill="#FFFFFF",
    )
    photo = ImageTk.PhotoImage(image.resize((size, size), Image.LANCZOS))
    _tile_cache[key] = photo
    return photo


def _glyph_image(icon: str, color: str, size: int) -> ImageTk.PhotoImage:
    """Render (and cache) a transparent Font Awesome glyph for plain Tk labels."""
    key = (color, icon, size)
    cached = _glyph_cache.get(key)
    if cached is not None:
        return cached
    scale = 4
    big = size * scale
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _icon_font(big)
    bbox = draw.textbbox((0, 0), icon, font=font)
    width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((big - width) / 2 - bbox[0], (big - height) / 2 - bbox[1]), icon, font=font, fill=color)
    photo = ImageTk.PhotoImage(image.resize((size, size), Image.LANCZOS))
    _glyph_cache[key] = photo
    return photo


class _Tooltip:
    """Name shown above an icon tile while the mouse hovers over it.

    The label is placed inside the chooser window itself instead of in its own
    popup window, so it is not affected by focus changes or window clipping.
    """

    def __init__(self, widget: tk.Widget, text: str) -> None:
        self._widget = widget
        self._text = text
        self._label: tk.Label | None = None
        self._after_id: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._on_leave, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def _schedule(self, _event: object = None) -> None:
        self._after_id = self._widget.after(400, self._show)

    def _on_leave(self, _event: object = None) -> None:
        if not _pointer_inside(self._widget):
            self.hide()

    def _show(self) -> None:
        self._after_id = None
        if self._label is not None or not self._widget.winfo_exists():
            return
        window = self._widget.winfo_toplevel()
        label = tk.Label(
            window, text=self._text, bg=PALETTE["header"], fg=PALETTE["text"],
            font=(FONT_FAMILY, 9), padx=8, pady=4,
            highlightthickness=1, highlightbackground=PALETTE["border"],
        )
        self._label = label
        # Measure the full text to center the label over the tile, then clear it
        # so the text can be typed in.
        label.update_idletasks()
        width, height = label.winfo_reqwidth(), label.winfo_reqheight()
        label.config(text="")
        x = self._widget.winfo_rootx() - window.winfo_rootx()
        x += (self._widget.winfo_width() - width) // 2
        x = min(max(x, 0), max(window.winfo_width() - width, 0))
        y = self._widget.winfo_rooty() - window.winfo_rooty() - height - 6
        if y < 0:  # no room above the tile (top row): show it below instead
            y = self._widget.winfo_rooty() - window.winfo_rooty() + self._widget.winfo_height() + 6
        label.place(x=x, y=y)
        label.lift()
        if SETTINGS["tooltip_typing_animation"]:
            self._type(1)
        else:
            label.config(text=self._text)

    def _type(self, count: int) -> None:
        label = self._label
        if label is None or not label.winfo_exists():
            return
        label.config(text=self._text[:count])
        if count < len(self._text):
            label.after(TYPE_MS, self._type, count + 1)

    def hide(self, _event: object = None) -> None:
        if self._after_id is not None:
            self._widget.after_cancel(self._after_id)
            self._after_id = None
        if self._label is not None:
            self._label.destroy()
            self._label = None


def _move(label: tk.Label, offsets: tuple[int, ...], delay: int = 0) -> None:
    """Move an icon through the given vertical offsets, cancelling any move still running."""
    pending = getattr(label, "_move_after", None)
    if pending is not None:
        label.after_cancel(pending)

    def step(index: int) -> None:
        if not label.winfo_exists():
            return
        label.place_configure(y=offsets[index])
        label._move_after = None
        if index + 1 < len(offsets):
            label._move_after = label.after(JUMP_STEP_MS, step, index + 1)

    label._move_after = label.after(delay, step, 0)


def _pointer_inside(widget: tk.Widget) -> bool:
    """True if the mouse pointer is over the widget's area (including its children)."""
    px, py = widget.winfo_pointerxy()
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    return x <= px < x + widget.winfo_width() and y <= py < y + widget.winfo_height()


def _icon_tile(
    parent: tk.Widget, color: str, icon: str, tooltip_text: str, command: Callable[[], None],
    delay: int = 0,
) -> tk.Widget:
    photo = _tile_image(color, icon)
    # The icon label jumps, which moves it away from the pointer and makes Enter/Leave
    # events fire again and again. So the hover state is polled from the static frame's
    # area instead of being driven by those events.
    frame = tk.Frame(parent, bg=PALETTE["panel"], cursor="hand2", width=CELL_SIZE, height=CELL_SIZE)
    label = tk.Label(frame, image=photo, bg=PALETTE["panel"])
    label.image = photo  # keep a reference so Tkinter does not garbage-collect it
    label.place(relx=0.5, rely=0.5, anchor="center")
    tooltip = _Tooltip(frame, tooltip_text)
    hovering = False

    def set_hover(active: bool) -> None:
        color_bg = PALETTE["hover"] if active else PALETTE["panel"]
        frame.config(bg=color_bg)
        label.config(bg=color_bg)

    def poll() -> None:
        nonlocal hovering
        if not frame.winfo_exists():
            return
        inside = _pointer_inside(frame)
        if inside != hovering:
            hovering = inside
            set_hover(inside)
            if SETTINGS["icon_hover_animation"]:
                _move(label, HOVER_RISE if inside else HOVER_DROP)
        frame.after(HOVER_POLL_MS, poll)

    def on_click(_: object = None) -> None:
        tooltip.hide()
        command()

    frame.bind("<Button-1>", on_click, add="+")
    label.bind("<Button-1>", on_click, add="+")
    poll()
    if SETTINGS["icon_appear_animation"]:
        _move(label, APPEAR_JUMP, delay)
    return frame


def _tile_grid(
    parent: tk.Widget, items: list[tuple[str, str, str, Callable[[], None]]],
) -> None:
    """Lay out icon tiles (icon, color, tooltip, command) in a fixed-width grid."""
    grid = tk.Frame(parent, bg=PALETTE["panel"])
    grid.pack(padx=GRID_PAD + 6, pady=(4, GRID_PAD + 6))
    for index, (icon, color, tooltip_text, command) in enumerate(items):
        tile = _icon_tile(
            grid, color, icon, tooltip_text, command, delay=index * APPEAR_STAGGER_MS,
        )
        tile.grid(row=index // TILE_COLUMNS, column=index % TILE_COLUMNS, padx=GRID_PAD, pady=GRID_PAD)


def _pick(
    root: tk.Tk, *, images: bool = False, multiple: bool = False,
    filetypes: list[tuple[str, str]] | None = None,
) -> list[Path] | None:
    return choose_files(images=images, multiple=multiple, parent=root, filetypes=filetypes) or None


def _ask_text(
    root: tk.Tk, title: str, prompt: str, initial: str = "", show: str | None = None,
    help_text: str | None = None, allow_empty: bool = False,
) -> str | None:
    window = tk.Toplevel(root)
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.attributes("-alpha", 0.0)
    window.configure(bg=PALETTE["border"])
    result: dict[str, str | None] = {"value": None}

    def confirm(_: object = None) -> None:
        value = entry.get()
        if value.strip() or allow_empty:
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

    tk.Frame(card, bg=_accent_color, height=2).pack(fill="x")
    prompt_row = tk.Frame(card, bg=PALETTE["panel"])
    prompt_row.pack(fill="x", padx=18, pady=10)
    tk.Label(
        prompt_row, text=prompt, bg=PALETTE["panel"], fg=PALETTE["muted"],
        font=(FONT_FAMILY, 9), anchor="w",
    ).pack(side="left")
    if help_text:
        help_icon = tk.Label(
            prompt_row, image=_glyph_image(ICONS["circle-question"], PALETTE["muted"], 14),
            bg=PALETTE["panel"], cursor="hand2",
        )
        help_icon.pack(side="left", padx=(6, 0))
        _Tooltip(help_icon, help_text)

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
    _fade_in(window)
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


def _ask_pages(root: tk.Tk, title: str) -> str | None:
    """Ask which pages to use; an empty answer means all pages."""
    return _ask_text(root, title, "Páginas:", help_text=PAGES_HELP, allow_empty=True)


def _busy(root: tk.Tk, job: Callable[..., T], *args: object) -> T:
    """Run a slow operation in a worker thread while a progress window keeps animating."""
    outcome: dict[str, object] = {}

    def work() -> None:
        try:
            outcome["value"] = job(*args)
        except BaseException as exc:
            outcome["error"] = exc

    window = tk.Toplevel(root)
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.attributes("-alpha", 0.0)
    window.configure(bg=PALETTE["border"])
    card = tk.Frame(window, bg=PALETTE["panel"])
    card.pack(padx=1, pady=1)
    header = tk.Frame(card, bg=PALETTE["header"])
    header.pack(fill="x")
    tk.Label(
        header, text="Processando", bg=PALETTE["header"], fg=PALETTE["text"],
        font=(FONT_FAMILY, 12, "bold"), padx=16, pady=12,
    ).pack(side="left")
    tk.Frame(card, bg=_accent_color, height=2).pack(fill="x")
    body = tk.Frame(card, bg=PALETTE["panel"])
    body.pack(fill="x", padx=18, pady=(14, 16))
    track_width, block_width = 320, 80
    track = tk.Canvas(body, width=track_width, height=6, bg=PALETTE["header"], highlightthickness=0)
    track.pack(fill="x")
    block = track.create_rectangle(0, 0, block_width, 6, fill=_accent_color, width=0)
    _place_bottom_right(window, root)
    _fade_in(window)
    window.wait_visibility()
    window.grab_set()

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    started = time.monotonic()
    position, step = 0, 8
    while thread.is_alive() or time.monotonic() - started < BUSY_MIN_MS / 1000:
        if not 0 <= position + step <= track_width - block_width:
            step = -step
        position += step
        track.coords(block, position, 0, position + block_width, 6)
        window.update()
        thread.join(0.03)
    window.destroy()
    if "error" in outcome:
        raise outcome["error"]  # type: ignore[misc]
    return outcome["value"]  # type: ignore[return-value]


def _on_single_pdf(
    root: tk.Tk, title: str, default_suffix: str, run: Callable[[Path, str, str], Path]
) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    pages = _ask_pages(root, title)
    if pages is None:
        return None
    name = _ask_output(root, title, f"{source.stem}_{default_suffix}")
    return _busy(root, run, source, name, pages) if name else None


def merge(root: tk.Tk) -> Path | None:
    files = _pick(root, multiple=True)
    if not files:
        return None
    name = _ask_output(root, "Juntar PDFs", "juntado.pdf")
    return _busy(root, operations.merge_pdfs, files, name) if name else None


def split(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    pages = _ask_pages(root, "Dividir em páginas")
    if pages is None:
        return None
    folder = _ask_text(root, "Dividir em páginas", "Nome da pasta em Downloads:", f"{source.stem}_paginas")
    if folder is None:
        return None
    output_name(folder)
    return _busy(root, operations.split_pdf, source, folder, pages)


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
    pages = _ask_pages(root, "Girar páginas")
    if pages is None:
        return None
    name = _ask_output(root, "Girar páginas", f"{source.stem}_girado.pdf")
    return _busy(root, operations.rotate_pdf, source, name, degrees, pages) if name else None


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
    return _busy(root, operations.protect_pdf, source, name, password) if name else None


def images_to_pdf(root: tk.Tk) -> Path | None:
    images = _pick(root, images=True, multiple=True)
    if not images:
        return None
    name = _ask_output(root, "Imagens para PDF", "imagens.pdf")
    return _busy(root, conversions.images_to_pdf, images, name) if name else None


def pdf_to_png(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    folder = _ask_text(root, "PDF para PNG", "Nome da pasta em Downloads:", f"{source.stem}_imagens")
    return _busy(root, conversions.pdf_to_png, source, folder.strip()) if folder else None


def pdf_to_word(root: tk.Tk) -> Path | None:
    files = _pick(root)
    if not files:
        return None
    source = files[0]
    name = _ask_output(root, "PDF para Word", f"{source.stem}.docx")
    return _busy(root, conversions.pdf_to_word, source, name) if name else None


def _office_to_pdf(root: tk.Tk, title: str, filetypes: list[tuple[str, str]]) -> Path | None:
    files = _pick(root, filetypes=filetypes)
    if not files:
        return None
    source = files[0]
    name = _ask_output(root, title, f"{source.stem}.pdf")
    return _busy(root, conversions.office_to_pdf, source, name) if name else None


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
    pages = _ask_pages(root, "Marca d'água")
    if pages is None:
        return None
    name = _ask_output(root, "Marca d'água", f"{source.stem}_marca.pdf")
    return _busy(root, operations.add_watermark, source, name, text, pages) if name else None


def page_numbers(root: tk.Tk) -> Path | None:
    return _on_single_pdf(root, "Numerar páginas", "numerado.pdf", operations.add_page_numbers)


PDF_OPERATIONS: list[Operation] = [
    ("Juntar PDFs", merge, ICONS["object-group"], COLORS["multi"]),  # combines several PDFs
    ("Dividir em páginas", split, ICONS["scissors"], COLORS["pdf"]),
    ("Girar páginas", rotate, ICONS["rotate-right"], COLORS["pdf"]),
    ("Extrair texto", extract_text, ICONS["file-lines"], COLORS["pdf"]),
    ("Proteger com senha", protect, ICONS["lock"], COLORS["pdf"]),
    ("Marca d'água", watermark, ICONS["droplet"], COLORS["pdf"]),
    ("Numerar páginas", page_numbers, ICONS["list-ol"], COLORS["pdf"]),
]

WORD_OPERATIONS: list[Operation] = [("Word para PDF", word_to_pdf, ICONS["file-word"], COLORS["word"])]
POWERPOINT_OPERATIONS: list[Operation] = [
    ("PowerPoint para PDF", powerpoint_to_pdf, ICONS["file-powerpoint"], COLORS["powerpoint"]),
]
CONVERSIONS: list[Operation] = [
    ("PDF para PNG", pdf_to_png, ICONS["file-image"], COLORS["pdf"]),
    ("Imagens para PDF", images_to_pdf, ICONS["images"], COLORS["multi"]),  # combines several images
    ("PDF para Word", pdf_to_word, ICONS["file-export"], COLORS["pdf"]),
    *WORD_OPERATIONS,
    *POWERPOINT_OPERATIONS,
]
# name, tile color, tile icon, operations
CATEGORIES: list[tuple[str, str, str, list[Operation]]] = [
    ("PDF", COLORS["pdf"], ICONS["file-pdf"], PDF_OPERATIONS),
    ("Word", COLORS["word"], ICONS["file-word"], WORD_OPERATIONS),
    ("PowerPoint", COLORS["powerpoint"], ICONS["file-powerpoint"], POWERPOINT_OPERATIONS),
    ("Conversor", COLORS["multi"], ICONS["arrow-right-arrow-left"], CONVERSIONS),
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


def _round_corners(window: tk.Toplevel, radius: int) -> None:
    """Clip an overrideredirect window to rounded corners (Windows only)."""
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
    except AttributeError:
        return
    window.update_idletasks()
    hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
    width, height = window.winfo_width(), window.winfo_height()
    region = gdi32.CreateRoundRectRgn(0, 0, width, height, radius * 2, radius * 2)
    user32.SetWindowRgn(hwnd, region, True)  # the system owns the region after this call


def _fade_in(window: tk.Toplevel, steps: int = 8) -> None:
    """Animate the window from transparent to opaque."""
    if not SETTINGS["window_animation"]:
        window.attributes("-alpha", 1.0)
        return

    def step(index: int) -> None:
        if not window.winfo_exists():
            return
        window.attributes("-alpha", index / steps)
        if index < steps:
            window.after(FADE_MS // steps, step, index + 1)

    step(1)


def _slide_in(window: tk.Toplevel, steps: int = 10) -> None:
    """Make the window rise into place while fading in (ease-out)."""
    if not SETTINGS["window_animation"]:
        window.attributes("-alpha", 1.0)
        return
    window.update_idletasks()
    x, y = window.winfo_x(), window.winfo_y()

    def step(index: int) -> None:
        if not window.winfo_exists():
            return
        progress = index / steps
        eased = 1 - (1 - progress) ** 3
        window.attributes("-alpha", progress)
        window.geometry(f"+{x}+{round(y + OPEN_OFFSET * (1 - eased))}")
        if index < steps:
            window.after(OPEN_MS // steps, step, index + 1)

    step(0)


def _place_bottom_right(window: tk.Toplevel, root: tk.Tk) -> None:
    """Canto inferior direito, logo acima da barra de tarefas, onde fica a bandeja."""
    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    _, _, right, bottom = _work_area(root)
    window.geometry(f"+{right - width - WINDOW_MARGIN}+{bottom - height - WINDOW_MARGIN}")
    _round_corners(window, WINDOW_RADIUS)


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


def _menu_row(
    parent: tk.Frame, label: str, command: Callable[[], None],
    state: str | None = None, state_color: str | None = None,
) -> None:
    """Clickable row: label on the left and an optional state text on the right."""
    row = tk.Frame(parent, bg=PALETTE["panel"], cursor="hand2")
    row.pack(fill="x")
    labels = [tk.Label(
        row, text=label, bg=PALETTE["panel"], fg=PALETTE["text"],
        font=(FONT_FAMILY, 10), anchor="w", padx=GRID_PAD + 6, pady=8, cursor="hand2",
    )]
    labels[0].pack(side="left", fill="x", expand=True)
    if state is not None:
        labels.append(tk.Label(
            row, text=state, bg=PALETTE["panel"], fg=state_color or PALETTE["text"],
            font=(FONT_FAMILY, 10), padx=GRID_PAD + 6, pady=8, cursor="hand2",
        ))
        labels[1].pack(side="right")

    def set_bg(color: str) -> None:
        row.config(bg=color)
        for child in labels:
            child.config(bg=color)

    def on_leave(_: object) -> None:
        # Moving onto a child label also sends a Leave to the row, so check the real position.
        if not _pointer_inside(row):
            set_bg(PALETTE["panel"])

    for widget in (row, *labels):
        widget.bind("<Enter>", lambda _: set_bg(PALETTE["hover"]))
        widget.bind("<Leave>", on_leave)
        widget.bind("<Button-1>", lambda _: command())


def download_folder_label() -> str:
    """Short name of the folder shown in settings; the full path is kept out of the narrow row."""
    chosen = app_settings.download_dir()
    if chosen is None:
        return "Downloads"
    return chosen.name or str(chosen)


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

    def choose(label: str, handler: Handler, color: str) -> None:
        global _accent_color
        _accent_color = color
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
        font=(FONT_FAMILY, 12, "bold"), padx=12, pady=12,
    ).pack(side="left")
    close_button = tk.Label(
        header, text="×", bg=PALETTE["header"], fg=PALETTE["muted"],
        font=(FONT_FAMILY, 14), padx=10, cursor="hand2",
    )
    close_button.pack(side="right")
    close_button.bind("<Enter>", lambda _: close_button.config(fg=PALETTE["text"]))
    close_button.bind("<Leave>", lambda _: close_button.config(fg=PALETTE["muted"]))
    close_button.bind("<Button-1>", lambda _: close())

    gear_muted = _glyph_image(ICONS["gear"], PALETTE["muted"], 18)
    gear_text = _glyph_image(ICONS["gear"], PALETTE["text"], 18)
    gear_button = tk.Label(header, image=gear_muted, bg=PALETTE["header"], padx=10, pady=12, cursor="hand2")
    gear_button.image = (gear_muted, gear_text)
    gear_button.pack(side="right")
    gear_button.bind("<Enter>", lambda _: gear_button.config(image=gear_text))
    gear_button.bind("<Leave>", lambda _: gear_button.config(image=gear_muted))

    accent_line = tk.Frame(card, bg=PALETTE["accent"], height=2)
    accent_line.pack(fill="x")
    # The content is built in a new frame and only then the old one is removed, so the
    # window never shows an empty intermediate state (that was the blink on the gear).
    body = tk.Frame(card, bg=PALETTE["panel"])
    body.pack(fill="x")
    current: dict[str, tk.Frame | None] = {"frame": None}

    def swap_content(build: Callable[[tk.Frame], None]) -> None:
        new = tk.Frame(body, bg=PALETTE["panel"])
        build(new)
        new.pack(fill="x")
        if current["frame"] is not None:
            current["frame"].destroy()
        current["frame"] = new
        _place_bottom_right(window, root)

    def back_row(parent: tk.Frame, command: Callable[[], None]) -> None:
        """Arrow-only button that goes back to the previous screen."""
        muted = _glyph_image(ICONS["chevron-left"], PALETTE["muted"], 16)
        bright = _glyph_image(ICONS["chevron-left"], PALETTE["text"], 16)
        button = tk.Label(parent, image=muted, bg=PALETTE["panel"], padx=GRID_PAD + 6, pady=8, cursor="hand2")
        button.image = (muted, bright)
        button.pack(anchor="w")
        button.bind("<Enter>", lambda _: button.config(image=bright))
        button.bind("<Leave>", lambda _: button.config(image=muted))
        button.bind("<Button-1>", lambda _: command())

    def show_category(category: str | None = None) -> None:
        color = next((c for n, c, _g, _o in CATEGORIES if n == category), PALETTE["accent"])
        accent_line.config(bg=color)

        def build(frame: tk.Frame) -> None:
            if category is None:
                items = [
                    (glyph, cat_color, name, (lambda n=name: show_category(n)))
                    for name, cat_color, glyph, _operations in CATEGORIES
                ]
                _tile_grid(frame, items)
                return
            back_row(frame, show_category)
            for name, _color, _glyph, category_operations in CATEGORIES:
                if name == category:
                    items = [
                        (glyph, op_color, label, (lambda l=label, h=handler, c=op_color: choose(l, h, c)))
                        for label, handler, glyph, op_color in category_operations
                    ]
                    _tile_grid(frame, items)
                    break

        swap_content(build)

    def show_settings() -> None:
        accent_line.config(bg=PALETTE["accent"])

        def build(frame: tk.Frame) -> None:
            back_row(frame, show_category)
            for key, label in SETTING_LABELS:
                on = SETTINGS[key]
                _menu_row(
                    frame, label, lambda k=key: toggle_setting(k),
                    state="ligada" if on else "desligada",
                    state_color=PALETTE["text"] if on else PALETTE["dim"],
                )
            _menu_row(frame, "Pasta de downloads", pick_download_dir, state=download_folder_label())

        swap_content(build)

    def toggle_setting(key: str) -> None:
        SETTINGS[key] = not SETTINGS[key]
        app_settings.save(SETTINGS)
        show_settings()

    def pick_download_dir() -> None:
        # The folder dialog takes focus, which would close this window; close it first.
        close()
        folder = filedialog.askdirectory(
            parent=root, title="Pasta de downloads", initialdir=str(downloads_dir()),
        )
        if folder:
            app_settings.set_download_dir(Path(folder))

    gear_button.bind("<Button-1>", lambda _: show_settings())

    show_category()

    window.bind("<Escape>", lambda _: close())
    window.bind("<FocusOut>", lambda _: window.after(150, close_if_unfocused))

    _place_bottom_right(window, root)
    _slide_in(window)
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
            pystray.Menu(
                *(pystray.MenuItem(label, _menu_action(label, handler)) for label, handler, _glyph, _color in operations_)
            ),
        )
        for category, _color, _glyph, operations_ in CATEGORIES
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
