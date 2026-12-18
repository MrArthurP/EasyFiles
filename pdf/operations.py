"""PDF-only operations shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions between file types (e.g. images <-> PDF) live in convert/conversions.py.
"""

import difflib
import math
import os
import sys
import threading
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Iterator

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_directory, output_file, with_extension
from extraction import save_images, save_tables
from page_ranges import parse_page_order, parse_pages

MM = 72 / 25.4  # PDF points per millimeter
SIGNATURE_POSITIONS = ("Inferior direita", "Inferior esquerda", "Inferior centro", "Superior direita")
SIGNATURE_FONTS: dict[str, dict[str, str]] = {
    "Manuscrita (Segoe Script)": {"file": "segoesc.ttf", "fallback": "tiit", "css": "'Segoe Script', cursive"},
    "Caneta (Ink Free)": {"file": "Inkfree.ttf", "fallback": "tiit", "css": "'Ink Free', cursive"},
    "Caligráfica (Gabriola)": {"file": "Gabriola.ttf", "fallback": "tiit", "css": "'Gabriola', cursive"},
    "Escrita à mão (Segoe Print)": {"file": "segoepr.ttf", "fallback": "tiit", "css": "'Segoe Print', cursive"},
    "Clássica Itálico (Times)": {"file": "timesi.ttf", "fallback": "tiit", "css": "'Times New Roman', serif", "style": "italic"},
    "Moderna Itálico (Segoe UI)": {"file": "segoeuii.ttf", "fallback": "heit", "css": "'Segoe UI', sans-serif", "style": "italic"},
    "Simples Itálico (Arial)": {"file": "ariali.ttf", "fallback": "heit", "css": "'Arial', sans-serif", "style": "italic"},
}
DEFAULT_SIGNATURE_FONT = "Manuscrita (Segoe Script)"
# level -> (rewrite images above this dpi, down to this dpi, JPEG quality); None keeps images untouched
COMPRESSION_LEVELS = {"Baixa": None, "Recomendada": (150, 110, 75), "Extrema": (110, 72, 50)}
OCR_MODES = ("Pular páginas com texto", "Forçar OCR em todas")
OCR_DPI = 200
OCR_MAX_PIXELS = 3200
_OCR_LOCK = threading.Lock()
_OCR_ENGINE = None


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


def remove_pages(source: Path, output_name: str, pages: str) -> Path:
    _require(pages, "as páginas a remover")
    reader = PdfReader(source)
    removed = set(parse_pages(pages, len(reader.pages)))
    if len(removed) == len(reader.pages):
        raise ValueError("não é possível remover todas as páginas")
    writer = PdfWriter()
    for number, page in enumerate(reader.pages, start=1):
        if number not in removed:
            writer.add_page(page)
    return _write(writer, output_name)


def extract_pages(source: Path, output_name: str, pages: str) -> Path:
    _require(pages, "as páginas a extrair")
    reader = PdfReader(source)
    writer = PdfWriter()
    for number in parse_pages(pages, len(reader.pages)):
        writer.add_page(reader.pages[number - 1])
    return _write(writer, output_name)


def organize_pages(source: Path, output_name: str, order: str) -> Path:
    """Build a PDF with the pages in the written order; pages not listed are dropped."""
    reader = PdfReader(source)
    writer = PdfWriter()
    for number in parse_page_order(order, len(reader.pages)):
        writer.add_page(reader.pages[number - 1])
    return _write(writer, output_name)


def crop_pdf(
    source: Path, output_name: str, margins_mm: tuple[float, float, float, float], pages: str = ""
) -> Path:
    """Cut margins (left, right, top, bottom, in mm, as seen on screen) from the selected pages."""
    if min(margins_mm) < 0:
        raise ValueError("as margens não podem ser negativas")
    reader = PdfReader(source)
    selected = set(parse_pages(pages, len(reader.pages)))
    writer = PdfWriter()
    for number, page in enumerate(reader.pages, start=1):
        writer.add_page(page)
        if number not in selected:
            continue
        target = writer.pages[-1]
        left, right, top, bottom = (value * MM for value in _unrotate(target.rotation % 360, *margins_mm))
        box = target.cropbox
        x0, x1 = float(box.left) + left, float(box.right) - right
        y0, y1 = float(box.bottom) + bottom, float(box.top) - top
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"as margens são maiores que a página {number}")
        target.cropbox = RectangleObject((x0, y0, x1, y1))
    return _write(writer, output_name)


def _unrotate(rotation: int, left: float, right: float, top: float, bottom: float) -> tuple[float, ...]:
    """Map margins seen on a rotated page to the page's own (unrotated) left, right, top, bottom."""
    if rotation == 90:
        return top, bottom, right, left
    if rotation == 180:
        return right, left, bottom, top
    if rotation == 270:
        return bottom, top, left, right
    return left, right, top, bottom


def extract_tables(source: Path, output_name: str, fmt: str, pages: str = "") -> Path:
    """Tables with ruling lines, one sheet / CSV file / JSON entry each."""
    tables = []
    with _open_unlocked(source) as document:
        for number in parse_pages(pages, document.page_count):
            for index, table in enumerate(document[number - 1].find_tables().tables, start=1):
                rows = [["" if cell is None else cell for cell in row] for row in table.extract()]
                tables.append((f"Pág {number} Tab {index}", rows))
    return save_tables(tables, output_name, fmt)


def extract_images(source: Path, folder_name: str, fmt: str, pages: str = "") -> Path:
    """Embedded pictures (not page renderings; use the PDF to PNG/JPG conversion for those)."""
    with _open_unlocked(source) as document:
        return save_images(_pdf_images(document, parse_pages(pages, document.page_count)), folder_name, fmt)


def _pdf_images(document, pages: list[int]) -> Iterator[Image.Image]:
    import pymupdf

    seen: set[int] = set()
    for number in pages:
        for xref, smask, *_ in document[number - 1].get_images(full=True):
            if xref in seen:
                continue
            seen.add(xref)
            try:
                pixmap = pymupdf.Pixmap(document, xref)
                if pixmap.colorspace is not None and pixmap.colorspace.n > 3:
                    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)  # CMYK -> RGB
                if smask:
                    try:
                        pixmap = pymupdf.Pixmap(pixmap, pymupdf.Pixmap(document, smask))
                    except (RuntimeError, ValueError):
                        pass  # transparency mask that does not fit the picture: keep it opaque
                mode = {1: "L", 2: "LA", 3: "RGB", 4: "RGBA"}[pixmap.n]
                yield Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)
            except (RuntimeError, ValueError, KeyError):
                continue  # unsupported picture: skip it


def unlock_pdf(source: Path, output_name: str, password: str) -> Path:
    reader = PdfReader(source)
    if not reader.is_encrypted:
        raise ValueError("o PDF não está protegido por senha")
    if not reader.decrypt(password):
        raise ValueError("senha incorreta")
    writer = PdfWriter()
    writer.append(reader)
    return _write(writer, output_name)


def sign_pdf(
    source: Path,
    output_name: str,
    text: str = "",
    position: str = SIGNATURE_POSITIONS[0],
    pages: str = "",
    font_name: str = DEFAULT_SIGNATURE_FONT,
    image_path: Path | None = None,
    placements: list[dict] | None = None,
) -> Path:
    """Stamp one or more visual signatures (styled text+date or PNG image). Not cryptographic."""
    import pymupdf

    text = text.strip()
    if image_path is not None:
        image_path = Path(image_path)
        if not image_path.is_file():
            raise FileNotFoundError(f"imagem da assinatura não encontrada: {image_path}")
        with Image.open(image_path) as probe:
            probe.verify()
    elif not text:
        raise ValueError("informe o texto da assinatura")

    if font_name not in SIGNATURE_FONTS:
        raise ValueError("fonte de assinatura inválida")

    font = None if image_path is not None else _signature_font(font_name, pymupdf)
    date_font = None if image_path is not None else pymupdf.Font("helv")

    with _open_unlocked(source) as document:
        if placements is not None:
            if not placements:
                raise ValueError("posicione ao menos uma assinatura no PDF")
            for item in placements:
                number = int(item["page"])
                if not 1 <= number <= document.page_count:
                    raise ValueError(f"página fora do intervalo: {number}")
                page = document[number - 1]
                _normalize_page_orientation(page)
                x = float(item["x"])
                y = float(item["y"])
                width = max(0.02, float(item["width"]))
                height = max(0.02, float(item["height"]))
                rect = pymupdf.Rect(
                    page.rect.x0 + x * page.rect.width,
                    page.rect.y0 + y * page.rect.height,
                    page.rect.x0 + (x + width) * page.rect.width,
                    page.rect.y0 + (y + height) * page.rect.height,
                )
                _stamp_signature(page, rect, text, font, date_font, image_path, pymupdf)
        else:
            if position not in SIGNATURE_POSITIONS:
                raise ValueError("posição da assinatura inválida")
            for number in parse_pages(pages, document.page_count):
                page = document[number - 1]
                _normalize_page_orientation(page)
                rect = _automatic_signature_rect(page.rect, text, font, position, image_path is not None)
                _stamp_signature(page, rect, text, font, date_font, image_path, pymupdf)

        if image_path is None:
            document.subset_fonts()
        data = document.tobytes(garbage=4, deflate=True)
    return _write_bytes(data, output_name)


def _normalize_page_orientation(page) -> None:
    """Bake any /Rotate into the page stream and wrap graphics state so stamps align to visual orientation."""
    if page.rotation:
        page.remove_rotation()
    page.wrap_contents()


def _signature_font(font_name: str, pymupdf):
    spec = SIGNATURE_FONTS[font_name]
    windir = Path(os.environ.get("WINDIR", "C:/Windows"))
    candidate = windir / "Fonts" / spec["file"]
    if candidate.is_file():
        return pymupdf.Font(fontfile=str(candidate))
    return pymupdf.Font(spec["fallback"])


def _automatic_signature_rect(page_rect, text: str, font, position: str, has_image: bool):
    import pymupdf

    is_landscape = page_rect.width > page_rect.height
    margin = min(36.0, page_rect.width * 0.06, page_rect.height * 0.06)
    if has_image:
        stamp_width, stamp_height = (160.0, 52.0) if is_landscape else (140.0, 52.0)
    else:
        stamp_width = max(120.0, font.text_length(text, fontsize=16) + 16.0)
        stamp_height = 38.0
    stamp_width = min(stamp_width, max(60.0, page_rect.width - 2 * margin))
    if position.endswith("esquerda"):
        x0 = page_rect.x0 + margin
    elif position.endswith("centro"):
        x0 = page_rect.x0 + (page_rect.width - stamp_width) / 2
    else:
        x0 = page_rect.x1 - margin - stamp_width
    y0 = page_rect.y1 - margin - stamp_height if position.startswith("Inferior") else page_rect.y0 + margin
    return pymupdf.Rect(x0, y0, x0 + stamp_width, y0 + stamp_height)


def _stamp_signature(page, rect, text: str, font, date_font, image_path: Path | None, pymupdf) -> None:
    if image_path is not None:
        page.insert_image(rect, filename=str(image_path), keep_proportion=True)
        return
    date_area = min(13.0, max(8.0, rect.height * 0.30))
    text_area = max(10.0, rect.height - date_area)
    line_y = rect.y0 + text_area
    fontsize = min(24.0, max(7.0, text_area * 0.68))
    measured = max(1.0, font.text_length(text, fontsize=fontsize))
    max_text_width = max(16.0, rect.width - 8.0)
    if measured > max_text_width:
        fontsize = max(6.0, fontsize * max_text_width / measured)
    writer = pymupdf.TextWriter(page.rect)
    writer.append((rect.x0 + 4.0, line_y - 4.0), text, font=font, fontsize=fontsize)
    writer.write_text(page, color=(0.08, 0.09, 0.12))
    page.draw_line(pymupdf.Point(rect.x0, line_y), pymupdf.Point(rect.x1, line_y), color=(0.2, 0.2, 0.24), width=0.6)
    date_size = max(5.5, min(8.5, date_area * 0.68))
    date_writer = pymupdf.TextWriter(page.rect)
    date_writer.append((rect.x0 + 4.0, line_y + date_size + 2.0), date.today().strftime("%d/%m/%Y"), font=date_font, fontsize=date_size)
    date_writer.write_text(page, color=(0.4, 0.4, 0.44))


def compress_pdf(source: Path, output_name: str, level: str = "Recomendada") -> Path:
    if level not in COMPRESSION_LEVELS:
        raise ValueError("nível de compressão inválido")
    with _open_unlocked(source) as document:
        settings = COMPRESSION_LEVELS[level]
        if settings:
            threshold, target, quality = settings
            document.rewrite_images(dpi_threshold=threshold, dpi_target=target, quality=quality)
        data = document.tobytes(garbage=4, clean=True, deflate=True)
    return _write_bytes(data, output_name)


def repair_pdf(source: Path, output_name: str) -> Path:
    """Reopen the PDF (MuPDF rebuilds broken references) and save a clean copy."""
    with _open_unlocked(source) as document:
        data = document.tobytes(garbage=4, clean=True, deflate=True)
    return _write_bytes(data, output_name)


def ocr_pdf(source: Path, output_name: str, mode: str = OCR_MODES[0], pages: str = "") -> Path:
    """Add an invisible, selectable OCR text layer to scanned PDF pages using RapidOCR."""
    import numpy as np
    import pymupdf

    if mode not in OCR_MODES:
        raise ValueError("modo de OCR inválido")
    font = _ocr_font(pymupdf)
    added_text = False
    with _open_unlocked(source) as document:
        selected = parse_pages(pages, document.page_count)
        engine = _ocr_engine()
        for number in selected:
            page = document[number - 1]
            existing_text = page.get_text().strip()
            if mode == OCR_MODES[0] and existing_text:
                continue
            longest = max(page.rect.width, page.rect.height, 1.0)
            effective_dpi = max(72, min(OCR_DPI, int(OCR_MAX_PIXELS * 72 / longest)))
            pix = page.get_pixmap(dpi=effective_dpi, colorspace=pymupdf.csRGB, alpha=False)
            if existing_text and not _has_visible_text(page):
                # Strip broken invisible OCR text before writing fresh OCR, while preserving images and drawings.
                page.add_redact_annot(page.rect, fill=False)
                page.apply_redactions(
                    images=pymupdf.PDF_REDACT_IMAGE_NONE,
                    graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                )
            image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)[:, :, ::-1]
            with _OCR_LOCK:
                result = engine(image)
            if result is None or result.boxes is None or result.txts is None or len(result.boxes) == 0:
                continue
            scale_x = page.rect.width / pix.width
            scale_y = page.rect.height / pix.height
            if _insert_ocr_layer(page, result.boxes, result.txts, scale_x, scale_y, font, pymupdf):
                added_text = True
        if added_text:
            document.subset_fonts()
        data = document.tobytes(garbage=4, deflate=True)
    return _write_bytes(data, output_name)


def _ocr_engine():
    global _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_ENGINE is None:
            from rapidocr import RapidOCR

            _OCR_ENGINE = RapidOCR(params={"Global.log_level": "warning"})
        return _OCR_ENGINE


def _ocr_font(pymupdf):
    windir = Path(os.environ.get("WINDIR", "C:/Windows"))
    for name in ("segoeui.ttf", "arial.ttf"):
        candidate = windir / "Fonts" / name
        if candidate.is_file():
            return pymupdf.Font(fontfile=str(candidate))
    return pymupdf.Font("helv")


def _has_visible_text(page) -> bool:
    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                if span["text"].strip() and span.get("alpha", 255) > 0:
                    return True
    return False


def _insert_ocr_layer(page, boxes, texts, scale_x: float, scale_y: float, font, pymupdf) -> bool:
    inserted = False
    for box, text in zip(boxes, texts):
        clean = text.strip()
        if not clean:
            continue
        p0 = (float(box[0][0]) * scale_x, float(box[0][1]) * scale_y)
        p1 = (float(box[1][0]) * scale_x, float(box[1][1]) * scale_y)
        p3 = (float(box[3][0]) * scale_x, float(box[3][1]) * scale_y)
        box_width = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        box_height = math.hypot(p3[0] - p0[0], p3[1] - p0[1])
        if box_width <= 0 or box_height <= 0:
            continue
        fontsize = max(4.0, box_height * 0.82)
        origin = pymupdf.Point(p3[0] + 0.15 * (p0[0] - p3[0]), p3[1] + 0.15 * (p0[1] - p3[1]))
        angle_deg = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        measured = max(1.0, font.text_length(clean, fontsize=fontsize))
        sx = max(0.5, min(2.0, box_width / measured))
        writer = pymupdf.TextWriter(page.rect)
        writer.append(origin, clean, font=font, fontsize=fontsize)
        writer.write_text(
            page,
            render_mode=3,
            morph=(origin, pymupdf.Matrix(sx, 1) * pymupdf.Matrix(-angle_deg)),
        )
        inserted = True
    return inserted


def redact_pdf(source: Path, output_name: str, texts: str, pages: str = "") -> Path:
    """Permanently remove every occurrence of the given texts (separated by ';') from the pages."""
    terms = [term.strip() for term in texts.split(";") if term.strip()]
    if not terms:
        raise ValueError("informe o texto a ocultar")
    found = 0
    with _open_unlocked(source) as document:
        for number in parse_pages(pages, document.page_count):
            page = document[number - 1]
            hits = 0
            for term in terms:
                for area in page.search_for(term):
                    page.add_redact_annot(area, fill=(0, 0, 0))
                    hits += 1
            if hits:
                page.apply_redactions()
                found += hits
        if not found:
            raise ValueError("o texto não foi encontrado no PDF")
        data = document.tobytes(garbage=4, deflate=True)
    return _write_bytes(data, output_name)


def compare_pdfs(first: Path, second: Path, output_name: str) -> Path:
    """Write an HTML page with the text of both PDFs side by side, highlighting the differences."""
    table = difflib.HtmlDiff(wrapcolumn=70).make_file(
        _page_lines(first), _page_lines(second), first.name, second.name,
        context=True, numlines=2, charset="utf-8",
    )
    with output_file(with_extension(output_name, ".html")) as (output, file):
        file.write(table.encode("utf-8"))
    return output


def _page_lines(source: Path) -> list[str]:
    lines: list[str] = []
    for number, page in enumerate(PdfReader(source).pages, start=1):
        lines.append(f"--- Página {number} ---")
        lines.extend((page.extract_text() or "").splitlines())
    return lines


def _require(value: str, what: str) -> None:
    if not value.strip():
        raise ValueError(f"informe {what}")


def _open_unlocked(source: Path):
    import pymupdf

    try:
        document = pymupdf.open(source)
    except pymupdf.FileDataError as exc:
        raise ValueError("não foi possível ler o PDF; o arquivo pode estar muito danificado") from exc
    if document.needs_pass:
        document.close()
        raise ValueError("o PDF está protegido por senha; desbloqueie-o primeiro")
    return document


def _write_bytes(data: bytes, output_name: str) -> Path:
    with output_file(with_extension(output_name, ".pdf")) as (output, file):
        file.write(data)
    return output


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
