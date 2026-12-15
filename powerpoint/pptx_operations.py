"""PowerPoint-only operations (.pptx) shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions to other file types (e.g. PowerPoint -> PDF) live in convert/conversions.py.
"""

import sys
from pathlib import Path
from typing import Iterator

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.shapes.picture import Picture
from pptx.shapes.placeholder import PlaceholderPicture

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_file, with_extension
from extraction import load_images, save_images, save_tables
from text_replace import replace_in_paragraph


def _open(source: Path) -> Presentation:
    if source.suffix.lower() != ".pptx":
        raise ValueError("somente arquivos .pptx são suportados (salve o .ppt como .pptx)")
    return Presentation(source)


def _all_shapes(shapes) -> Iterator:
    """Shapes of a slide, including the ones inside groups."""
    for shape in shapes:
        yield shape
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _all_shapes(shape.shapes)


def _text_frames(shapes) -> Iterator:
    """Text frames of shapes, including grouped shapes and table cells."""
    for shape in _all_shapes(shapes):
        if shape.has_text_frame:
            yield shape.text_frame
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    yield cell.text_frame


def extract_tables(source: Path, output_name: str, fmt: str) -> Path:
    presentation = _open(source)
    tables = []
    for number, slide in enumerate(presentation.slides, start=1):
        slide_tables = [shape.table for shape in _all_shapes(slide.shapes) if shape.has_table]
        for index, table in enumerate(slide_tables, start=1):
            rows = [["" if cell.is_spanned else cell.text for cell in row.cells] for row in table.rows]
            tables.append((f"Slide {number} Tab {index}", rows))
    return save_tables(tables, output_name, fmt)


def extract_images(source: Path, folder_name: str, fmt: str) -> Path:
    presentation = _open(source)
    pictures = {}
    for slide in presentation.slides:
        for shape in _all_shapes(slide.shapes):
            if isinstance(shape, (Picture, PlaceholderPicture)):
                pictures.setdefault(shape.image.sha1, shape.image.blob)  # the same picture can repeat
    return save_images(load_images(pictures.values()), folder_name, fmt)


def replace_text(source: Path, output_name: str, find: str, replace: str) -> Path:
    if not find:
        raise ValueError("informe o texto a procurar")
    presentation = _open(source)
    total = sum(
        replace_in_paragraph(paragraph, find, replace)
        for slide in presentation.slides
        for frame in _text_frames(slide.shapes)
        for paragraph in frame.paragraphs
    )
    if total == 0:
        raise ValueError("o texto não foi encontrado na apresentação")
    return _save(presentation, output_name)


def extract_text(source: Path, output_name: str) -> Path:
    presentation = _open(source)
    blocks: list[str] = []
    for number, slide in enumerate(presentation.slides, start=1):
        lines = [frame.text for frame in _text_frames(slide.shapes) if frame.text.strip()]
        blocks.append("\n".join([f"--- Slide {number} ---", *lines]))
    with output_file(with_extension(output_name, ".txt")) as (output, file):
        file.write("\n\n".join(blocks).encode("utf-8"))
    return output


def remove_notes(source: Path, output_name: str) -> Path:
    presentation = _open(source)
    cleared = 0
    for slide in presentation.slides:
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            slide.notes_slide.notes_text_frame.text = ""
            cleared += 1
    if cleared == 0:
        raise ValueError("a apresentação não tem notas do apresentador")
    return _save(presentation, output_name)


def _save(presentation: Presentation, output_name: str) -> Path:
    with output_file(with_extension(output_name, ".pptx")) as (output, file):
        presentation.save(file)
    return output
