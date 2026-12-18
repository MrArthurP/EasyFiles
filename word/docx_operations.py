"""Word-only operations (.docx) shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions to other file types (e.g. Word -> PDF) live in convert/conversions.py.
"""

import re
import sys
from pathlib import Path
from typing import Iterator

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_file, with_extension
from extraction import load_images, save_images, save_tables
from text_replace import replace_in_paragraph


def _open(source: Path) -> Document:
    if source.suffix.lower() != ".docx":
        raise ValueError("somente arquivos .docx são suportados (salve o .doc como .docx)")
    return Document(source)


def _paragraphs(container, seen: set) -> Iterator[Paragraph]:
    """Paragraphs of a body, header, footer or table cell, including nested tables."""
    for paragraph in container.paragraphs:
        if paragraph._p not in seen:  # keep the elements themselves: an id() could be reused by another proxy
            seen.add(paragraph._p)
            yield paragraph
    for table in container.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from _paragraphs(cell, seen)


def _all_paragraphs(document: Document) -> Iterator[Paragraph]:
    seen: set = set()
    yield from _paragraphs(document, seen)
    for section in document.sections:
        for part in (section.header, section.footer, section.first_page_header, section.first_page_footer):
            # A part linked to the previous section is that section's content (or does not exist).
            if not part.is_linked_to_previous:
                yield from _paragraphs(part, seen)


def replace_text(source: Path, output_name: str, find: str, replace: str) -> Path:
    if not find:
        raise ValueError("informe o texto a procurar")
    document = _open(source)
    total = sum(replace_in_paragraph(paragraph, find, replace) for paragraph in _all_paragraphs(document))
    if total == 0:
        raise ValueError("o texto não foi encontrado no documento")
    return _save(document, output_name)


def extract_text(source: Path, output_name: str) -> Path:
    document = _open(source)
    lines: list[str] = []
    for item in document.iter_inner_content():
        if isinstance(item, Table):
            for row in item.rows:
                cells: list[str] = []
                for cell in row.cells:
                    if cell.text not in cells[-1:]:  # merged cells repeat the same text
                        cells.append(cell.text)
                lines.append("\t".join(cells))
        else:
            lines.append(item.text)
    with output_file(with_extension(output_name, ".txt")) as (output, file):
        file.write("\n".join(lines).encode("utf-8"))
    return output


def extract_tables(source: Path, output_name: str, fmt: str) -> Path:
    document = _open(source)
    tables = []
    for index, table in enumerate(document.tables, start=1):
        rows = []
        for row in table.rows:
            seen: set = set()
            cells = []
            for cell in row.cells:
                cells.append("" if cell._tc in seen else cell.text)  # a merged cell repeats across columns
                seen.add(cell._tc)
            rows.append(cells)
        tables.append((f"Tabela {index}", rows))
    return save_tables(tables, output_name, fmt)


def extract_images(source: Path, folder_name: str, fmt: str) -> Path:
    document = _open(source)
    parts = {rel.target_part.partname: rel.target_part for rel in document.part.rels.values() if rel.reltype == RT.IMAGE}
    ordered = [parts[name] for name in sorted(parts, key=_natural)]  # image2 before image10
    return save_images(load_images(part.blob for part in ordered), folder_name, fmt)


def _natural(name) -> list:
    return [int(piece) if piece.isdigit() else piece for piece in re.split(r"(\d+)", str(name))]


def add_page_numbers(
    source: Path,
    output_name: str,
    position: str = "Inferior centro",
    font_name: str = "Arial",
    font_size: int = 10,
) -> Path:
    alignments = {
        "esquerda": WD_ALIGN_PARAGRAPH.LEFT,
        "centro": WD_ALIGN_PARAGRAPH.CENTER,
        "direita": WD_ALIGN_PARAGRAPH.RIGHT,
    }
    align_key = next((key for key in alignments if position.endswith(key)), None)
    if align_key is None or not (position.startswith("Inferior ") or position.startswith("Superior ")):
        raise ValueError("posição da numeração inválida")
    alignment = alignments[align_key]
    size = max(8, min(24, int(font_size)))

    document = _open(source)
    for index, section in enumerate(document.sections):
        targets = (
            [section.header, section.first_page_header]
            if position.startswith("Superior ") and section.different_first_page_header_footer
            else [section.header]
            if position.startswith("Superior ")
            else [section.footer, section.first_page_footer]
            if section.different_first_page_header_footer
            else [section.footer]
        )
        for target in targets:
            if index > 0 and target.is_linked_to_previous:
                continue  # shares the previous section's header/footer, which already has the number
            target.is_linked_to_previous = False
            _append_page_field(target, alignment, font_name, size)
    return _save(document, output_name)


def _append_page_field(container, alignment, font_name: str, font_size: int) -> None:
    paragraph = container.paragraphs[0] if container.paragraphs and not container.paragraphs[0].text else container.add_paragraph()
    paragraph.alignment = alignment
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        run = paragraph.add_run()
        run.font.name = font_name
        run.font.size = Pt(font_size)
        if kind:
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), kind)
        else:
            element = OxmlElement("w:instrText")
            element.set(qn("xml:space"), "preserve")
            element.text = text
        run._r.append(element)


def _save(document: Document, output_name: str) -> Path:
    with output_file(with_extension(output_name, ".docx")) as (output, file):
        document.save(file)
    return output
