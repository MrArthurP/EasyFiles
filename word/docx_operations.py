"""Word-only operations (.docx) shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions to other file types (e.g. Word -> PDF) live in convert/conversions.py.
"""

import sys
from pathlib import Path
from typing import Iterator

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_file, with_extension
from text_replace import replace_in_paragraph


def _open(source: Path) -> Document:
    if source.suffix.lower() != ".docx":
        raise ValueError("somente arquivos .docx são suportados (salve o .doc como .docx)")
    return Document(source)


def _paragraphs(container, seen: set) -> Iterator[Paragraph]:
    """Paragraphs of a body, header, footer or table cell, including nested tables."""
    for paragraph in container.paragraphs:
        if id(paragraph._p) not in seen:
            seen.add(id(paragraph._p))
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


def add_page_numbers(source: Path, output_name: str) -> Path:
    document = _open(source)
    for index, section in enumerate(document.sections):
        footers = [section.footer]
        if section.different_first_page_header_footer:
            footers.append(section.first_page_footer)
        for footer in footers:
            if index > 0 and footer.is_linked_to_previous:
                continue  # shares the previous section's footer, which already has the number
            footer.is_linked_to_previous = False
            _append_page_field(footer)
    return _save(document, output_name)


def _append_page_field(footer) -> None:
    paragraph = footer.paragraphs[0] if footer.paragraphs and not footer.paragraphs[0].text else footer.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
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
