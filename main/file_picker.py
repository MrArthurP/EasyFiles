"""Select input files when they are not supplied on the command line."""

import argparse
from pathlib import Path


def choose_files(
    *, images: bool = False, multiple: bool = False, parent=None,
    filetypes: list[tuple[str, str]] | None = None,
) -> list[Path]:
    """Open the file dialog and return the selected paths (empty when cancelled).

    Pass ``parent`` to reuse an existing Tk root; otherwise a hidden one is created.
    """
    import tkinter as tk
    from tkinter import filedialog

    filetypes = filetypes or (
        [("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp"), ("Todos os arquivos", "*.*")]
        if images
        else [("Arquivos PDF", "*.pdf"), ("Todos os arquivos", "*.*")]
    )
    options = {
        "title": "Selecione os arquivos" if multiple else "Selecione o arquivo",
        "filetypes": filetypes,
    }
    owns_root = parent is None
    root = tk.Tk() if owns_root else parent
    try:
        if owns_root:
            root.withdraw()
        options["parent"] = root
        if multiple:
            selected = filedialog.askopenfilenames(**options)
        else:
            selected_file = filedialog.askopenfilename(**options)
            selected = (selected_file,) if selected_file else ()
    finally:
        if owns_root:
            root.destroy()
    return [Path(path) for path in selected]


def select_files(
    parser: argparse.ArgumentParser, *, images: bool = False, multiple: bool = False,
    filetypes: list[tuple[str, str]] | None = None,
) -> list[Path]:
    try:
        import tkinter
    except ImportError:
        parser.error("o seletor de arquivos requer uma instalação do Python com Tkinter")

    try:
        selected = choose_files(images=images, multiple=multiple, filetypes=filetypes)
    except tkinter.TclError as exc:
        parser.error(f"não foi possível abrir o seletor de arquivos: {exc}")

    if not selected:
        parser.exit(1, "Seleção de arquivos cancelada.\n")
    return selected
