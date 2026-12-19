"""Helpers for saving results in the user's Downloads folder."""

import argparse
import contextvars
import ctypes
import os
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator
from uuid import UUID

import app_settings


def output_name(value: str) -> str:
    if not value or value in (".", "..") or any(char in value for char in "/\\:"):
        raise argparse.ArgumentTypeError("informe apenas o nome, sem pastas")
    return value


def with_extension(name: str, extension: str) -> str:
    output_name(name)
    if not name.lower().endswith(extension.lower()):
        return name + extension
    return name


_TEMP_OUTPUT_DIR: contextvars.ContextVar[Path | None] = contextvars.ContextVar(
    "easyfiles_temp_output_dir", default=None,
)


@contextmanager
def temporary_output_dir(directory: Path) -> Iterator[Path]:
    """Temporarily redirect ``downloads_dir()`` to ``directory`` (used for intermediate pipeline steps)."""
    token = _TEMP_OUTPUT_DIR.set(Path(directory))
    try:
        yield Path(directory)
    finally:
        _TEMP_OUTPUT_DIR.reset(token)


def downloads_dir() -> Path:
    override = _TEMP_OUTPUT_DIR.get()
    if override is not None:
        return override
    chosen = app_settings.download_dir()
    if chosen is not None:
        return chosen
    if os.name != "nt":
        return Path.home() / "Downloads"

    folder_id = (ctypes.c_ubyte * 16).from_buffer_copy(
        UUID("374DE290-123F-4565-9164-39C4925E467B").bytes_le
    )
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    ole32 = ctypes.WinDLL("ole32")
    shell32.SHGetKnownFolderPath.argtypes = (
        ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint32, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_wchar_p),
    )
    shell32.SHGetKnownFolderPath.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = (ctypes.c_void_p,)
    path = ctypes.c_wchar_p()
    result = shell32.SHGetKnownFolderPath(folder_id, 0, None, ctypes.byref(path))
    if result != 0:
        raise OSError(f"Não foi possível localizar a pasta Downloads (HRESULT {result:#x})")
    try:
        if not path.value:
            raise OSError("O Windows retornou uma pasta Downloads vazia")
        return Path(path.value)
    finally:
        ole32.CoTaskMemFree(path)


def candidates(name: str) -> Iterator[Path]:
    directory = downloads_dir()
    directory.mkdir(parents=True, exist_ok=True)
    original = Path(name)
    yield directory / original
    index = 1
    while True:
        yield directory / f"{original.stem} ({index}){original.suffix}"
        index += 1


@contextmanager
def output_file(name: str) -> Iterator[tuple[Path, BinaryIO]]:
    for path in candidates(name):
        try:
            file = path.open("xb")
        except FileExistsError:
            continue
        completed = False
        try:
            with file:
                yield path, file
            completed = True
        finally:
            if not completed:
                path.unlink()
        return


def output_directory(name: str) -> Path:
    for path in candidates(name):
        try:
            path.mkdir()
            return path
        except FileExistsError:
            continue
    raise RuntimeError("Não foi possível criar a pasta de saída")
