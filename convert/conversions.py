"""Conversions between file types (images, PDF, Word, PowerPoint, Excel, HTML, Markdown)."""

import io
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_directory, output_file, output_name, with_extension

BULLETS = ("•", "▪", "●", "◦", "·")


def images_to_pdf(sources: list[Path], name: str) -> Path:
    pages = []
    try:
        for source in sources:
            with Image.open(source) as image:
                pages.append(image.convert("RGB"))
        first_page, *remaining_pages = pages
        with output_file(with_extension(name, ".pdf")) as (output, file):
            first_page.save(
                file,
                format="PDF",
                save_all=True,
                append_images=remaining_pages,
                resolution=150,
            )
    finally:
        for page in pages:
            page.close()
    return output


def pdf_to_png(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "png")


def pdf_to_jpg(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "jpg")


def _pdf_to_images(source: Path, folder_name: str, extension: str) -> Path:
    import pymupdf

    output_name(folder_name)
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        with pymupdf.open(source) as document:
            if not document.page_count:
                raise ValueError("o PDF não contém páginas")
            for index, page in enumerate(document, start=1):
                page.get_pixmap(dpi=150, alpha=False).save(str(temp_dir / f"pagina_{index:03}.{extension}"))
        destination = output_directory(folder_name)
        for image in temp_dir.iterdir():
            shutil.copyfile(image, destination / image.name)
    return destination


def pdf_to_powerpoint(source: Path, name: str) -> Path:
    """One slide per page, with the page as a picture (the text is not editable)."""
    import pymupdf
    from pptx import Presentation
    from pptx.util import Emu

    name = with_extension(name, ".pptx")
    presentation = Presentation()
    with tempfile.TemporaryDirectory() as temp, pymupdf.open(source) as document:
        if not document.page_count:
            raise ValueError("o PDF não contém páginas")
        first = document[0].rect
        presentation.slide_width = Emu(round(first.width * 12700))
        presentation.slide_height = Emu(round(first.height * 12700))
        blank = presentation.slide_layouts[6]
        for index, page in enumerate(document, start=1):
            image = Path(temp) / f"pagina_{index:03}.png"
            page.get_pixmap(dpi=150, alpha=False).save(str(image))
            slide = presentation.slides.add_slide(blank)
            slide.shapes.add_picture(
                str(image), 0, 0, width=presentation.slide_width, height=presentation.slide_height
            )
    with output_file(name) as (output, file):
        presentation.save(file)
    return output


def pdf_to_excel(source: Path, name: str) -> Path:
    """Each table found in the PDF becomes a sheet."""
    import pymupdf
    from openpyxl import Workbook

    name = with_extension(name, ".xlsx")
    workbook = Workbook()
    workbook.remove(workbook.active)
    with pymupdf.open(source) as document:
        for number, page in enumerate(document, start=1):
            for index, table in enumerate(page.find_tables().tables, start=1):
                sheet = workbook.create_sheet(f"Pág {number} Tab {index}")
                for row in table.extract():
                    sheet.append([cell if cell is not None else "" for cell in row])
    if not workbook.sheetnames:
        raise ValueError("nenhuma tabela foi encontrada no PDF")
    with output_file(name) as (output, file):
        workbook.save(file)
    return output


def pdf_to_markdown(source: Path, name: str) -> Path:
    """Basic conversion: headings come from larger text, bold lines from the font weight."""
    import pymupdf

    name = with_extension(name, ".md")
    blocks: list[list[dict]] = []
    sizes: Counter = Counter()
    with pymupdf.open(source) as document:
        for page in document:
            for block in page.get_text("dict")["blocks"]:
                if block["type"] != 0:
                    continue
                lines = [line for line in block["lines"] if "".join(s["text"] for s in line["spans"]).strip()]
                for line in lines:
                    for span in line["spans"]:
                        sizes[round(span["size"])] += len(span["text"].strip())
                if lines:
                    blocks.append(lines)
    if not blocks:
        raise ValueError("o PDF não contém texto (documentos digitalizados precisam de OCR)")
    body_size = sizes.most_common(1)[0][0]
    paragraphs = [_markdown_block(lines, body_size) for lines in blocks]
    with output_file(name) as (output, file):
        file.write("\n\n".join(paragraphs).encode("utf-8"))
    return output


def _markdown_block(lines: list[dict], body_size: int) -> str:
    text = " ".join("".join(span["text"] for span in line["spans"]).strip() for line in lines)
    spans = [span for line in lines for span in line["spans"] if span["text"].strip()]
    ratio = max(span["size"] for span in spans) / body_size
    if ratio >= 1.6:
        return f"# {text}"
    if ratio >= 1.3:
        return f"## {text}"
    if ratio >= 1.12:
        return f"### {text}"
    if text.startswith(BULLETS):
        items: list[str] = []
        for line_text in _line_texts(lines):
            if line_text.startswith(BULLETS):
                items.append(line_text[1:].strip())
            elif items:
                items[-1] += " " + line_text  # wrapped line of the previous item
        return "\n".join(f"- {item}" for item in items)
    if all(span["flags"] & 16 for span in spans):  # bold
        return f"**{text}**"
    return text


def _line_texts(lines: list[dict]) -> list[str]:
    return ["".join(span["text"] for span in line["spans"]).strip() for line in lines]


def html_to_pdf(source: Path, name: str) -> Path:
    """Render a local HTML file (simple HTML and CSS; pictures and styles next to it are used)."""
    import pymupdf

    name = with_extension(name, ".pdf")
    raw = source.read_bytes()
    try:
        html = raw.decode("utf-8")
    except UnicodeDecodeError:
        html = raw.decode("cp1252", errors="replace")
    story = pymupdf.Story(html=html, archive=pymupdf.Archive(str(source.parent)))
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    page = pymupdf.paper_rect("a4")
    content = page + (36, 36, -36, -36)
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()
    with output_file(name) as (output, file):
        file.write(buffer.getvalue())
    return output


def _keep_word_spaces() -> None:
    # pdf2docx drops whitespace-only spans without style, so the space between
    # words disappears and words are glued together ("Resolvingissues").
    from pdf2docx.image.ImageSpan import ImageSpan
    from pdf2docx.text.Spans import Spans
    from pdf2docx.text.TextSpan import TextSpan

    if getattr(Spans.restore, "keeps_spaces", False):
        return

    def restore(self, raws: list):
        for raw_span in raws:
            if "image" in raw_span:
                span = ImageSpan(raw_span)
            else:
                span = TextSpan(raw_span)
                if not span.text and not span.style:
                    span = None
            self.append(span)
        return self

    restore.keeps_spaces = True
    Spans.restore = restore


def pdf_to_word(source: Path, name: str) -> Path:
    from pdf2docx import Converter

    _keep_word_spaces()
    name = with_extension(name, ".docx")
    with tempfile.TemporaryDirectory() as temp:
        converted = Path(temp) / "convertido.docx"
        converter = Converter(str(source))
        try:
            converter.convert(str(converted))
        finally:
            converter.close()
        with converted.open("rb") as source_file, output_file(name) as (output, target):
            shutil.copyfileobj(source_file, target)
    return output


def _libreoffice() -> str:
    executable = shutil.which("soffice")
    if executable:
        return executable
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        directory = os.environ.get(variable)
        if directory:
            candidate = Path(directory) / "LibreOffice" / "program" / "soffice.exe"
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError("Instale o LibreOffice para converter documentos do Word, PowerPoint ou Excel em PDF.")


def office_to_pdf(source: Path, name: str) -> Path:
    name = with_extension(name, ".pdf")
    executable = _libreoffice()
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        result = subprocess.run(
            [
                executable, f"-env:UserInstallation={(temp_dir / 'profile').as_uri()}",
                "--headless", "--convert-to", "pdf", "--outdir", str(temp_dir),
                str(source.resolve()),
            ],
            capture_output=True, text=True, timeout=180, check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        converted = temp_dir / f"{source.stem}.pdf"
        if result.returncode != 0 or not converted.is_file():
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Falha ao converter o documento com o LibreOffice. {detail}")
        with converted.open("rb") as source_file, output_file(name) as (output, target):
            shutil.copyfileobj(source_file, target)
    return output
