"""Conversions between file types (images, PDF, Word, PowerPoint)."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_directory, output_file, output_name, with_extension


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
    import pymupdf

    output_name(folder_name)
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        with pymupdf.open(source) as document:
            if not document.page_count:
                raise ValueError("o PDF não contém páginas")
            for index, page in enumerate(document, start=1):
                page.get_pixmap(dpi=150, alpha=False).save(
                    str(temp_dir / f"pagina_{index:03}.png")
                )
        destination = output_directory(folder_name)
        for image in temp_dir.iterdir():
            shutil.copyfile(image, destination / image.name)
    return destination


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
    raise RuntimeError("Instale o LibreOffice para converter documentos do Word ou PowerPoint em PDF.")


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
