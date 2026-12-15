"""Writes extracted tables and images in the format the user chose.

Shared by the PDF, Word and PowerPoint extractors, which only find the content.
"""

import csv
import io
import json
import re
from pathlib import Path
from typing import Iterable, Iterator

from PIL import Image

from downloads import output_directory, output_file, output_name, with_extension

TABLE_FORMATS = ("xlsx", "csv", "json")
IMAGE_FORMATS = ("png", "jpg", "webp", "bmp", "tiff")

# A table is (label, rows); rows are lists of cell texts.
Table = tuple[str, list[list[str]]]


def save_tables(tables: list[Table], name: str, fmt: str) -> Path:
    """Save the tables as one .xlsx or .json file, or as one .csv per table in a new folder."""
    if fmt not in TABLE_FORMATS:
        raise ValueError(f"formato inválido: {fmt}")
    if not tables:
        raise ValueError("nenhuma tabela foi encontrada")
    if fmt == "csv":
        folder = output_directory(output_name(name))
        for index, (_, rows) in enumerate(tables, start=1):
            with (folder / f"tabela_{index:03}.csv").open("w", encoding="utf-8-sig", newline="") as file:
                csv.writer(file).writerows(rows)
        return folder
    with output_file(with_extension(name, f".{fmt}")) as (output, file):
        if fmt == "json":
            data = [{"tabela": label, "linhas": rows} for label, rows in tables]
            file.write(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        else:
            file.write(_workbook(tables))
    return output


def _workbook(tables: list[Table]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.remove(workbook.active)
    for label, rows in tables:
        title = re.sub(r"[\[\]:*?/\\]", " ", label)[:31]
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def load_images(blobs: Iterable[bytes]) -> Iterator[Image.Image]:
    """Open embedded image files, skipping the ones Pillow cannot read (e.g. some vector formats)."""
    for blob in blobs:
        try:
            image = Image.open(io.BytesIO(blob))
            image.load()
        except OSError:
            continue
        yield image


def save_images(images: Iterable[Image.Image], folder_name: str, fmt: str) -> Path:
    """Save the images as imagem_001.<fmt>, ... in a new folder."""
    if fmt not in IMAGE_FORMATS:
        raise ValueError(f"formato inválido: {fmt}")
    output_name(folder_name)
    saved: list[tuple[str, bytes]] = []
    for image in images:
        saved.append((f"imagem_{len(saved) + 1:03}.{fmt}", _encode(image, fmt)))
    if not saved:
        raise ValueError("nenhuma imagem foi encontrada")
    folder = output_directory(folder_name)
    for file_name, data in saved:
        (folder / file_name).write_bytes(data)
    return folder


def _encode(image: Image.Image, fmt: str) -> bytes:
    if fmt in ("jpg", "bmp") and image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        flat = Image.new("RGB", image.size, "white")  # these formats have no transparency
        flat.paste(image, mask=image.getchannel("A"))
        image = flat
    elif image.mode not in ("RGB", "RGBA", "L", "LA"):
        image = image.convert("RGB")
    if fmt == "jpg" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    buffer = io.BytesIO()
    options = {"quality": 95} if fmt in ("jpg", "webp") else {}
    image.save(buffer, format={"jpg": "JPEG", "tiff": "TIFF"}.get(fmt, fmt.upper()), **options)
    return buffer.getvalue()
