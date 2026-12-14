"""PDF-only operations shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions between file types (e.g. images <-> PDF) live in convert/conversions.py.
"""

import sys
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_directory, output_file, with_extension
from page_ranges import parse_pages


def merge_pdfs(sources: list[Path], output_name: str) -> Path:
    writer = PdfWriter()
    for source in sources:
        writer.append(PdfReader(source))
    return _write(writer, output_name)


def split_pdf(source: Path, output_dir_name: str, pages: str = "") -> Path:
    reader = PdfReader(source)
    output_dir = output_directory(output_dir_name)
    for index in parse_pages(pages, len(reader.pages)):
        writer = PdfWriter()
        writer.add_page(reader.pages[index - 1])
        with (output_dir / f"pagina_{index:03}.pdf").open("xb") as file:
            writer.write(file)
    return output_dir


def rotate_pdf(source: Path, output_name: str, degrees: int, pages: str = "") -> Path:
    if degrees not in (90, 180, 270):
        raise ValueError("os graus devem ser 90, 180 ou 270")
    reader = PdfReader(source)
    selected = set(parse_pages(pages, len(reader.pages)))
    writer = PdfWriter()
    for number, page in enumerate(reader.pages, start=1):
        if number in selected:
            page.rotate(degrees)
        writer.add_page(page)
    return _write(writer, output_name)


def extract_text(source: Path, output_name: str, pages: str = "") -> Path:
    reader = PdfReader(source)
    text = "\n\f\n".join(
        reader.pages[number - 1].extract_text() or "" for number in parse_pages(pages, len(reader.pages))
    )
    with output_file(with_extension(output_name, ".txt")) as (output, file):
        file.write(text.encode("utf-8"))
    return output


def protect_pdf(source: Path, output_name: str, password: str) -> Path:
    if not password:
        raise ValueError("a senha não pode estar vazia")
    writer = PdfWriter()
    writer.append(PdfReader(source))
    writer.encrypt(password)
    return _write(writer, output_name)


def add_watermark(source: Path, output_name: str, text: str, pages: str = "") -> Path:
    reader = PdfReader(source)
    selected = set(parse_pages(pages, len(reader.pages)))
    writer = PdfWriter()
    for number, page in enumerate(reader.pages, start=1):
        writer.add_page(page)
        if number in selected:
            width = float(page.mediabox.width)
            height = float(page.mediabox.height)
            overlay = PdfReader(_make_watermark(width, height, text)).pages[0]
            writer.pages[-1].merge_page(overlay)
    return _write(writer, output_name)


def add_page_numbers(source: Path, output_name: str, pages: str = "") -> Path:
    reader = PdfReader(source)
    selected = set(parse_pages(pages, len(reader.pages)))
    writer = PdfWriter()
    for number, page in enumerate(reader.pages, start=1):
        writer.add_page(page)
        if number in selected:
            width = float(page.mediabox.width)
            height = float(page.mediabox.height)
            overlay = PdfReader(_make_page_number(width, height, number)).pages[0]
            writer.pages[-1].merge_page(overlay)
    return _write(writer, output_name)


def _write(writer: PdfWriter, output_name: str) -> Path:
    with output_file(with_extension(output_name, ".pdf")) as (output, file):
        writer.write(file)
    return output


def _make_watermark(width: float, height: float, text: str) -> BytesIO:
    buffer = BytesIO()
    watermark = canvas.Canvas(buffer, pagesize=(width, height))
    watermark.saveState()
    watermark.setFillColorRGB(0.65, 0.65, 0.65)
    watermark.setFont("Helvetica-Bold", 36)
    watermark.translate(width / 2, height / 2)
    watermark.rotate(45)
    watermark.drawCentredString(0, 0, text)
    watermark.restoreState()
    watermark.save()
    buffer.seek(0)
    return buffer


def _make_page_number(width: float, height: float, number: int) -> BytesIO:
    buffer = BytesIO()
    numbering = canvas.Canvas(buffer, pagesize=(width, height))
    numbering.setFont("Helvetica", 10)
    numbering.drawCentredString(width / 2, 20, str(number))
    numbering.save()
    buffer.seek(0)
    return buffer
