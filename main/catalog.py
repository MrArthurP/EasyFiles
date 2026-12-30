"""Operations offered by the app: what each one asks the user and which function runs it.

The HTML interface reads this catalog; it has no tkinter or pywebview dependency.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Callable

_EXCEL_DIR = str(Path(__file__).resolve().parent.parent / "excel")
if _EXCEL_DIR not in sys.path:
    sys.path.insert(0, _EXCEL_DIR)

import conversions
import docx_operations
import eml_operations
import excel_operations
import extraction
import operations
import pptx_operations
import references
from downloads import output_name
from extraction import IMAGE_FORMATS, TABLE_FORMATS
from references import (
    REFERENCE_FORMAT_HELP,
    REFERENCE_FORMATS,
    REFERENCE_LAYOUT_HELP,
    REFERENCE_LAYOUTS,
    REFERENCE_STYLE_HELP,
    REFERENCE_STYLES,
)
from operations import (
    DEFAULT_ANONYMIZE_ENTITIES,
    DEFAULT_NUMBER_FONT,
    DEFAULT_SIGNATURE_FONT,
    DEFAULT_WATERMARK_FONT,
    PAGE_NUMBER_POSITIONS,
    REDACT_MODES,
    SIGNATURE_FONTS,
    SIGNATURE_POSITIONS,
    TEXT_FONTS,
    WATERMARK_PATTERNS,
    WATERMARK_POSITIONS,
)

# Pages syntax shown by the "?" button next to the pages field.
PAGES_HELP = (
    "Intervalos e listas: 1-5, 6, 9 (vírgula ou ; separa)\n"
    "Atalhos: f = primeira • l = última (ex.: 3-l)\n"
    "Pares/ímpares: o = ímpares • e = pares (ex.: 1-3o, 2-6e)\n"
    "Deixe vazio para aplicar em todas as páginas"
)

PDF_TYPES = ("Arquivos PDF (*.pdf)", "Todos os arquivos (*.*)")
IMAGE_TYPES = ("Imagens (*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.tif;*.tiff;*.webp)", "Todos os arquivos (*.*)")
PNG_TYPES = ("Imagens PNG (*.png)", "Todos os arquivos (*.*)")
JPG_TYPES = ("Imagens JPG (*.jpg;*.jpeg)", "Todos os arquivos (*.*)")
WEBP_TYPES = ("Imagens WEBP (*.webp)", "Todos os arquivos (*.*)")
TIFF_TYPES = ("Imagens TIFF (*.tif;*.tiff)", "Todos os arquivos (*.*)")
BMP_TYPES = ("Imagens BMP (*.bmp)", "Todos os arquivos (*.*)")
WORD_TYPES = ("Documentos Word (*.docx;*.doc)", "Todos os arquivos (*.*)")
POWERPOINT_TYPES = ("Apresentações PowerPoint (*.pptx;*.ppt)", "Todos os arquivos (*.*)")
EXCEL_TYPES = ("Planilhas Excel (*.xlsx;*.xls)", "Todos os arquivos (*.*)")
XLSX_TYPES = ("Planilhas Excel (*.xlsx)", "Todos os arquivos (*.*)")
HTML_TYPES = ("Páginas HTML (*.html;*.htm)", "Todos os arquivos (*.*)")
CSV_TYPES = ("Arquivos CSV e TSV (*.csv;*.tsv)", "Todos os arquivos (*.*)")
JSON_TYPES = ("Arquivos JSON (*.json)", "Todos os arquivos (*.*)")
XML_TYPES = ("Arquivos XML (*.xml)", "Todos os arquivos (*.*)")
TXT_TYPES = ("Arquivos de texto (*.txt)", "Todos os arquivos (*.*)")
EML_TYPES = ("Emails (*.eml)", "Todos os arquivos (*.*)")
REF_TYPES = ("Documentos com referências (*.pdf;*.docx;*.txt;*.md;*.markdown;*.html;*.htm)", "Todos os arquivos (*.*)")
REF_TEXT_TYPES = ("Arquivos de texto e marcação (*.txt;*.md;*.markdown;*.html;*.htm)", "Todos os arquivos (*.*)")
MD_TYPES = ("Arquivos Markdown (*.md;*.markdown)", "Todos os arquivos (*.*)")
DOCX_TYPES = ("Documentos Word (*.docx)", "Todos os arquivos (*.*)")
PPTX_TYPES = ("Apresentações PowerPoint (*.pptx)", "Todos os arquivos (*.*)")

PAGES_REQUIRED_HELP = (
    "Intervalos e listas: 1-5, 6, 9 (vírgula ou ; separa)\n"
    "Atalhos: f = primeira • l = última (ex.: 3-l)\n"
    "Pares/ímpares: o = ímpares • e = pares (ex.: 1-3o, 2-6e)"
)
TABLE_FORMAT_HELP = "xlsx, json, md, html e txt geram um arquivo\ncsv gera uma pasta, com um arquivo por tabela"
ORDER_HELP = (
    "As páginas saem na ordem escrita; 5-1 ou l-f inverte\n"
    "Atalhos: f = primeira • l = última • o = ímpares • e = pares\n"
    "Ex.: 3, 1, 2-4, l ou 1-5o, 1-5e (não citadas são removidas)"
)
MARGINS_HELP = "Ex.: 10, 10, 5, 5\nesquerda, direita, superior, inferior (mm)\num só número vale para os quatro lados"


@dataclass(frozen=True)
class Pick:
    """Which files the operation needs, and the file dialog filters for them."""

    multiple: bool
    file_types: tuple[str, ...]


@dataclass(frozen=True)
class Field:
    """One input of the operation form. ``{stem}`` in ``default`` becomes the first file's name."""

    key: str
    label: str
    kind: str  # "text", "password", "pages", "name", "folder" or "choice"
    default: str = ""
    options: tuple[str, ...] = ()
    help: str = ""


@dataclass(frozen=True)
class Operation:
    id: str
    label: str
    icon: str  # Font Awesome name, see ICONS in ui/app.js
    color: str  # "pdf", "word", "powerpoint", "excel" or "multi" (neutral, for several input files)
    pick: Pick
    fields: tuple[Field, ...]
    run: Callable[[list[Path], dict[str, str]], Path]
    badge: str | None = None


@dataclass(frozen=True)
class Group:
    """A set of related operations inside a category (e.g. "Juntar" in Organizar)."""

    id: str
    label: str
    icon: str
    operations: tuple[str, ...]
    color: str | None = None
    groups: tuple["Group", ...] = ()
    badge: str | None = None
    op_icons: tuple[tuple[str, str], ...] = ()
    op_colors: tuple[tuple[str, str], ...] = ()

    @property
    def all_operations(self) -> tuple[str, ...]:
        nested = tuple(op_id for child in self.groups for op_id in child.all_operations)
        return (*self.operations, *nested)


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    icon: str
    color: str
    groups: tuple[Group, ...]

    @property
    def operations(self) -> tuple[str, ...]:
        return tuple(op_id for group in self.groups for op_id in group.all_operations)


def _name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("informe um nome")
    try:
        return output_name(value)
    except argparse.ArgumentTypeError as exc:
        raise ValueError(str(exc)) from exc


def _degrees(value: str) -> int:
    if value not in ("90", "180", "270"):
        raise ValueError("informe 90, 180 ou 270")
    return int(value)


def _merge(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.merge_pdfs(paths, _name(values["name"]))


def _split(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.split_pdf(paths[0], _name(values["folder"]), values["pages"])


def _rotate(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.rotate_pdf(paths[0], _name(values["name"]), _degrees(values["degrees"]), values["pages"])


def _extract_text(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.extract_text(paths[0], _name(values["name"]), values["pages"])


def _protect(paths: list[Path], values: dict[str, str]) -> Path:
    if not values["password"]:
        raise ValueError("informe a senha")
    if values["password"] != values["confirm"]:
        raise ValueError("as senhas não coincidem")
    return operations.protect_pdf(paths[0], _name(values["name"]), values["password"])


def _watermark(paths: list[Path], values: dict[str, str]) -> Path:
    image_raw = (values.get("image_path") or "").strip()
    image_path = Path(image_raw) if image_raw else None
    text = values.get("text", "")
    if image_path is None and not text.strip():
        raise ValueError("informe o texto da marca d'água")
    return operations.add_watermark(
        paths[0],
        _name(values["name"]),
        text,
        values.get("pages", ""),
        pattern=values.get("pattern") or WATERMARK_PATTERNS[0],
        position=values.get("position") or WATERMARK_POSITIONS[0],
        font_name=values.get("font") or DEFAULT_WATERMARK_FONT,
        font_size=int(values.get("size") or 36),
        opacity=int(values.get("opacity") or 35),
        image_path=image_path,
        image_scale=int(values.get("image_scale") or 40),
    )


def _page_numbers(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.add_page_numbers(
        paths[0],
        _name(values["name"]),
        values.get("pages", ""),
        position=values.get("position") or PAGE_NUMBER_POSITIONS[0],
        font_name=values.get("font") or DEFAULT_NUMBER_FONT,
        font_size=int(values.get("size") or 10),
    )


def _pdf_to_png(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_png(paths[0], _name(values["folder"]))


def _pdf_to_webp(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_webp(paths[0], _name(values["folder"]))


def _pdf_to_tiff(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_tiff(paths[0], _name(values["folder"]))


def _pdf_to_bmp(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_bmp(paths[0], _name(values["folder"]))


def _pdf_to_ico(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_ico(paths[0], _name(values["folder"]))


def _pdf_to_html(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_html(
        paths[0],
        _name(values["name"]),
        mode=values.get("mode") or conversions.PDF_HTML_MODES[0],
    )


def _images_to_pdf(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.images_to_pdf(paths, _name(values["name"]))


def _pdf_to_word(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_word(paths[0], _name(values["name"]))


def _office_to_pdf(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.office_to_pdf(paths[0], _name(values["name"]))


def _word_replace(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.replace_text(paths[0], _name(values["name"]), values["find"], values["replace"])


def _word_extract_text(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.extract_text(paths[0], _name(values["name"]))


def _word_strip_metadata(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.strip_metadata(paths[0], _name(values["name"]))


def _word_merge(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.merge_documents(paths, _name(values["name"]))


def _word_split(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.split_document(paths[0], _name(values["folder"]), values.get("split_mode", "Automático"))


def _word_remove_sections(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.remove_sections(
        paths[0], _name(values["name"]), values["pages"], values.get("split_mode", "Automático"),
    )


def _word_extract_sections(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.extract_sections(
        paths[0], _name(values["name"]), values["pages"], values.get("split_mode", "Automático"),
    )


def _word_organize_sections(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.organize_sections(
        paths[0], _name(values["name"]), values["order"], values.get("split_mode", "Automático"),
    )


def _powerpoint_merge(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.merge_presentations(paths, _name(values["name"]))


def _powerpoint_split(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.split_slides(paths[0], _name(values["folder"]), values.get("chunk_size", "1"))


def _powerpoint_remove_slides(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.remove_slides(paths[0], _name(values["name"]), values["pages"])


def _powerpoint_extract_slides(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.extract_slides(paths[0], _name(values["name"]), values["pages"])


def _powerpoint_organize_slides(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.organize_slides(paths[0], _name(values["name"]), values["order"])


def _word_redact(paths: list[Path], values: dict[str, str]) -> Path:
    mode = values.get("mode") or "Automático"
    terms_raw = values.get("terms")
    if isinstance(terms_raw, str) and terms_raw.strip().startswith("["):
        terms = json.loads(terms_raw)
    else:
        terms = terms_raw
    if mode == "Manual" and not terms:
        raise ValueError("selecione ao menos um trecho no visualizador")
    return docx_operations.redact_docx(
        paths[0],
        _name(values["name"]),
        mode=mode,
        entities=values.get("entities"),
        terms=terms,
    )


def _word_page_numbers(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.add_page_numbers(
        paths[0],
        _name(values["name"]),
        position=values.get("position") or PAGE_NUMBER_POSITIONS[0],
        font_name=values.get("font") or DEFAULT_NUMBER_FONT,
        font_size=int(values.get("size") or 10),
    )


def _powerpoint_replace(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.replace_text(paths[0], _name(values["name"]), values["find"], values["replace"])


def _powerpoint_extract_text(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.extract_text(paths[0], _name(values["name"]))


def _powerpoint_remove_notes(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.remove_notes(paths[0], _name(values["name"]))


def _margins(value: str) -> tuple[float, float, float, float]:
    message = "margens inválidas. Ex.: 10, 10, 5, 5 (em mm, com ponto nos decimais)"
    try:
        numbers = [float(part) for part in value.split(",")]
    except ValueError:
        raise ValueError(message) from None
    if len(numbers) == 1:
        numbers *= 4
    if len(numbers) != 4:
        raise ValueError(message)
    return tuple(numbers)


def _remove_pages(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.remove_pages(paths[0], _name(values["name"]), values["pages"])


def _extract_pages(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.extract_pages(paths[0], _name(values["name"]), values["pages"])


def _organize_pages(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.organize_pages(paths[0], _name(values["name"]), values["order"])


def _compress(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.compress_pdf(paths[0], _name(values["name"]), values["level"])


def _repair(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.repair_pdf(paths[0], _name(values["name"]))


def _ocr(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.ocr_pdf(paths[0], _name(values["name"]), values["mode"], values["pages"])


def _crop(paths: list[Path], values: dict[str, str]) -> Path:
    mode = values.get("mode") or "Automático"
    if mode == "Manual":
        raw_boxes = values.get("crop_boxes")
        if isinstance(raw_boxes, str) and raw_boxes.strip():
            crop_boxes = json.loads(raw_boxes)
        elif isinstance(raw_boxes, (dict, list)):
            crop_boxes = raw_boxes
        else:
            raise ValueError("ajuste a área de corte no visualizador")
        return operations.crop_pdf(paths[0], _name(values["name"]), pages=values.get("pages", ""), crop_boxes=crop_boxes)
    return operations.crop_pdf(paths[0], _name(values["name"]), _margins(values["margins"]), values.get("pages", ""))


def _unlock(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.unlock_pdf(paths[0], _name(values["name"]), values["password"])


def _sign(paths: list[Path], values: dict[str, str]) -> Path:
    mode = values.get("mode") or "Automática"
    placements_raw = values.get("placements")
    if isinstance(placements_raw, str) and placements_raw.strip():
        placements = json.loads(placements_raw)
    elif isinstance(placements_raw, list):
        placements = placements_raw
    else:
        placements = None
    if mode == "Manual" and placements is None:
        raise ValueError("posicione ao menos uma assinatura no visualizador")
    image_raw = (values.get("image_path") or "").strip()
    image_path = Path(image_raw) if image_raw else None
    font_name = values.get("font") or DEFAULT_SIGNATURE_FONT
    return operations.sign_pdf(
        paths[0],
        _name(values["name"]),
        values.get("text", ""),
        values.get("position") or SIGNATURE_POSITIONS[0],
        values.get("pages", ""),
        font_name=font_name,
        image_path=image_path,
        placements=placements,
    )


def _redact(paths: list[Path], values: dict[str, str]) -> Path:
    mode = values.get("mode") or REDACT_MODES[0]
    placements_raw = values.get("placements")
    if isinstance(placements_raw, str) and placements_raw.strip():
        placements = json.loads(placements_raw)
    elif isinstance(placements_raw, list):
        placements = placements_raw
    else:
        placements = None
    if mode == "Manual" and placements is None:
        raise ValueError("selecione ao menos uma área no visualizador")
    return operations.redact_pdf(
        paths[0],
        _name(values["name"]),
        values.get("texts", ""),
        values.get("pages", ""),
        mode=mode,
        entities=values.get("entities"),
        placements=placements,
    )


def _compare(paths: list[Path], values: dict[str, str]) -> Path:
    if len(paths) != 2:
        raise ValueError("selecione exatamente 2 arquivos PDF")
    return operations.compare_pdfs(paths[0], paths[1], _name(values["name"]))


def _pdf_to_jpg(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_jpg(paths[0], _name(values["folder"]))


def _pdf_to_powerpoint(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_powerpoint(paths[0], _name(values["name"]))


def _pdf_to_excel(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.extract_tables(paths[0], _name(values["name"]), "xlsx")


def _pdf_tables(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.extract_tables(paths[0], _name(values["name"]), values["format"], values["pages"])


def _pdf_images(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.extract_images(paths[0], _name(values["folder"]), values["format"], values["pages"])


def _word_tables(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.extract_tables(paths[0], _name(values["name"]), values["format"])


def _word_images(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.extract_images(paths[0], _name(values["folder"]), values["format"])


def _powerpoint_tables(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.extract_tables(paths[0], _name(values["name"]), values["format"])


def _powerpoint_images(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.extract_images(paths[0], _name(values["folder"]), values["format"])


def _image_tables(paths: list[Path], values: dict[str, str]) -> Path:
    return extraction.extract_image_tables(paths[0], _name(values["name"]), values["format"])


def _image_extract_text(paths: list[Path], values: dict[str, str]) -> Path:
    return extraction.extract_image_text(paths[0], _name(values["name"]))


def _pdf_to_markdown(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_markdown(paths[0], _name(values["name"]))


def _word_to_markdown(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.word_to_markdown(paths[0], _name(values["name"]))


def _html_to_pdf(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.html_to_pdf(paths[0], _name(values["name"]))


def _html_to_word(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.html_to_word(paths[0], _name(values["name"]))


def _html_to_powerpoint(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.html_to_powerpoint(paths[0], _name(values["name"]))


def _txt_to_pdf(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.txt_to_pdf(paths[0], _name(values["name"]))


def _txt_to_word(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.txt_to_word(paths[0], _name(values["name"]))


def _txt_to_markdown(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.txt_to_markdown(paths[0], _name(values["name"]))


def _csv_convert(paths: list[Path], values: dict[str, str], target_format: str) -> Path:
    fn = {
        "xlsx": conversions.csv_to_excel,
        "json": conversions.csv_to_json,
        "md": conversions.csv_to_markdown,
        "html": conversions.csv_to_html,
        "txt": conversions.csv_to_txt,
        "pdf": conversions.csv_to_pdf,
    }[target_format]
    return fn(paths[0], _name(values["name"]))


def _extract_references(paths: list[Path], values: dict[str, str]) -> Path:
    return references.extract_references(
        paths[0],
        _name(values["name"]),
        fmt=values.get("format") or REFERENCE_FORMATS[0],
        style=values.get("style") or REFERENCE_STYLES[0],
        layout=values.get("layout") or REFERENCE_LAYOUTS[0],
    )


def _markdown_to_pdf(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.markdown_to_pdf(paths[0], _name(values["name"]))


def _markdown_to_word(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.markdown_to_word(paths[0], _name(values["name"]))


def _markdown_to_html(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.markdown_to_html(paths[0], _name(values["name"]))


def _image_convert(paths: list[Path], values: dict[str, str], target_format: str) -> Path:
    return conversions.convert_image(paths[0], _name(values["name"]), target_format)


def _excel_convert(paths: list[Path], values: dict[str, str], target_format: str) -> Path:
    fn = {
        "csv": conversions.excel_to_csv,
        "json": conversions.excel_to_json,
        "md": conversions.excel_to_markdown,
        "html": conversions.excel_to_html,
        "txt": conversions.excel_to_txt,
    }[target_format]
    return fn(paths[0], _name(values["name"]))


def _excel_merge(paths: list[Path], values: dict[str, str]) -> Path:
    return excel_operations.merge_workbooks(paths, _name(values["name"]), values.get("mode", "Abas separadas"))


def _excel_split(paths: list[Path], values: dict[str, str]) -> Path:
    return excel_operations.split_workbook(paths[0], _name(values["folder"]))


def _excel_remove_sheets(paths: list[Path], values: dict[str, str]) -> Path:
    return excel_operations.remove_sheets(paths[0], values.get("sheets", ""), _name(values["name"]))


def _excel_extract_sheets(paths: list[Path], values: dict[str, str]) -> Path:
    return excel_operations.extract_sheets(paths[0], values.get("sheets", ""), _name(values["name"]))


def _excel_compare(paths: list[Path], values: dict[str, str]) -> Path:
    if len(paths) != 2:
        raise ValueError("selecione exatamente 2 planilhas Excel")
    return excel_operations.compare_workbooks(paths[0], paths[1], _name(values["name"]))


def _excel_redact(paths: list[Path], values: dict[str, str]) -> Path:
    mode = values.get("mode") or REDACT_MODES[0]
    raw_terms = (values.get("terms") or "").strip()
    parsed_terms: list | str = raw_terms
    if raw_terms.startswith("["):
        try:
            data = json.loads(raw_terms)
            if isinstance(data, list):
                parsed_terms = data
        except ValueError:
            parsed_terms = raw_terms
    return excel_operations.redact_workbook(
        paths[0],
        values.get("entities", ""),
        _name(values["name"]),
        mode=mode,
        terms=parsed_terms,
    )


def _excel_images(paths: list[Path], values: dict[str, str]) -> Path:
    return excel_operations.extract_images(paths[0], _name(values["folder"]), values["format"])


def _csv_to_excel(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.csv_to_excel(paths[0], _name(values["name"]))


def _json_to_excel(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.json_to_excel(paths[0], _name(values["name"]))


def _single_conv(fn: Callable[[Path, str], Path]) -> Callable[[list[Path], dict[str, str]], Path]:
    return lambda paths, values: fn(paths[0], _name(values["name"]))


def _json_format(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.format_json(paths[0], _name(values["name"]), values.get("mode", "Formatar (indentado)"))


def _xml_format(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.format_xml(paths[0], _name(values["name"]), values.get("mode", "Formatar (indentado)"))


def _html_format(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.format_html(paths[0], _name(values["name"]), values.get("mode", "Formatar (indentado)"))


def _csv_format(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.format_csv(
        paths[0],
        _name(values["name"]),
        delimiter=values.get("delimiter", "Ponto e vírgula (;)"),
        encoding_mode=values.get("encoding", "UTF-8"),
        line_ending=values.get("line_ending", "CRLF (Windows)"),
        quoting=values.get("quoting", "Mínimo"),
    )


def _markdown_format(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.format_markdown(
        paths[0],
        _name(values["name"]),
        list_marker=values.get("list_marker", "Hífen (-)"),
        align_tables=values.get("align_tables", "Sim"),
    )


def _txt_format(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.format_txt(
        paths[0],
        _name(values["name"]),
        line_ending=values.get("line_ending", "LF (Unix)"),
        encoding_mode=values.get("encoding", "UTF-8"),
        blank_lines=values.get("blank_lines", "Reduzir duplicadas"),
    )


def _eml_edit(paths: list[Path], values: dict[str, str]) -> Path:
    return eml_operations.edit_eml(
        paths[0],
        _name(values["name"]),
        from_addr=values.get("from"),
        to_addr=values.get("to"),
        cc_addr=values.get("cc"),
        bcc_addr=values.get("bcc"),
        subject=values.get("subject"),
        date_text=values.get("date"),
        body_text=values.get("body"),
    )


def _eml_convert(paths: list[Path], values: dict[str, str], target_format: str) -> Path:
    fn = {
        "html": eml_operations.eml_to_html,
        "pdf": eml_operations.eml_to_pdf,
        "txt": eml_operations.eml_to_txt,
        "md": eml_operations.eml_to_markdown,
        "docx": eml_operations.eml_to_word,
    }[target_format]
    return fn(paths[0], _name(values["name"]))


def _image_compress(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.image_compress(
        paths, _name(values["name"]), values.get("quality", "75"), values.get("max_width", ""),
    )


def _image_crop(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.image_crop(
        paths,
        _name(values["name"]),
        margins=values.get("margins", ""),
        crop_box=values.get("crop_box", ""),
        rotate_deg=values.get("rotate_deg", "0"),
        flip_h=values.get("flip_h", "Não"),
        flip_v=values.get("flip_v", "Não"),
        width=values.get("width", ""),
        height=values.get("height", ""),
        keep_aspect=values.get("keep_aspect", "Sim"),
    )


def _image_resize(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.image_resize(
        paths,
        _name(values["name"]),
        values.get("width", ""),
        values.get("height", ""),
        values.get("keep_aspect", "Sim"),
        crop_box=values.get("crop_box", ""),
        rotate_deg=values.get("rotate_deg", "0"),
        flip_h=values.get("flip_h", "Não"),
        flip_v=values.get("flip_v", "Não"),
        aspect_ratio=values.get("aspect_ratio", "Livre"),
    )


def _image_rotate(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.image_rotate(
        paths,
        _name(values["name"]),
        values.get("transform", "90° horário"),
        crop_box=values.get("crop_box", ""),
        rotate_deg=values.get("rotate_deg", ""),
        flip_h=values.get("flip_h", ""),
        flip_v=values.get("flip_v", ""),
        width=values.get("width", ""),
        height=values.get("height", ""),
        keep_aspect=values.get("keep_aspect", "Sim"),
    )


def _image_strip_metadata(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.image_strip_metadata(paths, _name(values["name"]))


_IMAGE_SOURCE_SPECS: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("png", "PNG", PNG_TYPES, ("pdf", "jpg", "webp", "tiff", "bmp", "ico")),
    ("jpg", "JPG", JPG_TYPES, ("pdf", "png", "webp", "tiff", "bmp", "ico")),
    ("webp", "WEBP", WEBP_TYPES, ("pdf", "png", "jpg", "tiff", "bmp", "ico")),
    ("tiff", "TIFF", TIFF_TYPES, ("pdf", "png", "jpg", "webp", "bmp", "ico")),
    ("bmp", "BMP", BMP_TYPES, ("pdf", "png", "jpg", "webp", "tiff", "ico")),
)


def _build_image_conversions() -> tuple[tuple[Operation, ...], tuple[Group, ...]]:
    ops: list[Operation] = []
    subgroups: list[Group] = []
    for src_id, src_label, file_types, targets in _IMAGE_SOURCE_SPECS:
        op_ids: list[str] = []
        for tgt in targets:
            op_id = f"{src_id}_to_{tgt}"
            op_ids.append(op_id)
            ops.append(Operation(
                op_id,
                f"{src_label} para {tgt.upper()}",
                "file-pdf" if tgt == "pdf" else "file-image",
                "pdf" if tgt == "pdf" else "image",
                Pick(False, file_types),
                (Field("name", "Nome do arquivo em Downloads", "name", f"{{stem}}.{tgt}"),),
                partial(_image_convert, target_format=tgt),
                badge=tgt.upper(),
            ))
        subgroups.append(Group(
            f"img_{src_id}", src_label, "file-image", tuple(op_ids), color="image", badge=src_label,
        ))
    return tuple(ops), tuple(subgroups)


_IMAGE_OPS, _IMAGE_SUBGROUPS = _build_image_conversions()


PAGES = Field("pages", "Páginas", "pages", help=PAGES_HELP)
NAME_PDF = Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pdf")
TABLE_FORMAT = Field("format", "Formato das tabelas", "choice", TABLE_FORMATS[0], TABLE_FORMATS, help=TABLE_FORMAT_HELP)
TABLE_NAME = Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}_tabelas")
IMAGE_FORMAT = Field("format", "Formato das imagens", "choice", IMAGE_FORMATS[0], IMAGE_FORMATS)
IMAGE_FOLDER = Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens")
REF_FORMAT = Field("format", "Formato das referências", "choice", REFERENCE_FORMATS[0], REFERENCE_FORMATS, help=REFERENCE_FORMAT_HELP)
REF_STYLE = Field("style", "Estilo das referências", "choice", REFERENCE_STYLES[0], REFERENCE_STYLES, help=REFERENCE_STYLE_HELP)
REF_LAYOUT = Field("layout", "Estrutura do texto", "choice", REFERENCE_LAYOUTS[0], REFERENCE_LAYOUTS, help=REFERENCE_LAYOUT_HELP)
REF_NAME = Field("name", "Nome do arquivo em Downloads", "name", "{stem}_referencias")

_OPERATION_LIST = (
    Operation(
        "remove_pages", "Remover páginas", "trash-can", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("pages", "Páginas a remover", "pages", help=PAGES_REQUIRED_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_sem_paginas.pdf"),
        ),
        _remove_pages,
    ),
    Operation(
        "extract_pages", "Extrair páginas", "arrow-up-right-from-square", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("pages", "Páginas a extrair", "pages", help=PAGES_REQUIRED_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_extraido.pdf"),
        ),
        _extract_pages,
    ),
    Operation(
        "organize_pages", "Organizar páginas", "sort", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("order", "Nova ordem das páginas", "pages", help=ORDER_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_organizado.pdf"),
        ),
        _organize_pages,
    ),
    Operation(
        "compress", "Comprimir PDF", "compress", "pdf", Pick(False, PDF_TYPES),
        (
            Field("level", "Nível de compressão", "choice", "Recomendada", tuple(operations.COMPRESSION_LEVELS)),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_comprimido.pdf"),
        ),
        _compress,
    ),
    Operation(
        "repair", "Reparar PDF", "screwdriver-wrench", "pdf", Pick(False, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_reparado.pdf"),), _repair,
    ),
    Operation(
        "ocr_pdf", "OCR PDF", "magnifying-glass", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Páginas com texto", "choice", operations.OCR_MODES[0], operations.OCR_MODES),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_ocr.pdf"),
        ),
        _ocr,
    ),
    Operation(
        "crop", "Recortar PDF", "crop-simple", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("margins", "Margens a cortar (mm)", "text", "10, 10, 10, 10", help=MARGINS_HELP),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_recortado.pdf"),
        ),
        _crop,
    ),
    Operation(
        "unlock", "Desbloquear PDF", "unlock", "pdf", Pick(False, PDF_TYPES),
        (
            Field("password", "Senha do PDF", "password"),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_desbloqueado.pdf"),
        ),
        _unlock,
    ),
    Operation(
        "sign", "Assinar PDF", "signature", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("text", "Texto da assinatura", "text"),
            Field("font", "Fonte da assinatura", "choice", DEFAULT_SIGNATURE_FONT, tuple(SIGNATURE_FONTS)),
            Field("position", "Posição", "choice", SIGNATURE_POSITIONS[0], SIGNATURE_POSITIONS),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_assinado.pdf"),
        ),
        _sign,
    ),
    Operation(
        "redact", "Anonimizar PDF", "eye-slash", "pdf", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo", "choice", REDACT_MODES[0], REDACT_MODES),
            Field("entities", "Dados a anonimizar", "text", ",".join(DEFAULT_ANONYMIZE_ENTITIES)),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_anonimizado.pdf"),
        ),
        _redact,
    ),
    Operation(
        "compare", "Comparar PDFs", "code-compare", "multi", Pick(True, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "comparacao.html"),), _compare,
    ),
    Operation(
        "pdf_to_jpg", "PDF para JPG", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_jpg, badge="JPG",
    ),
    Operation(
        "pdf_to_webp", "PDF para WEBP", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_webp, badge="WEBP",
    ),
    Operation(
        "pdf_to_tiff", "PDF para TIFF", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_tiff, badge="TIFF",
    ),
    Operation(
        "pdf_to_bmp", "PDF para BMP", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_bmp, badge="BMP",
    ),
    Operation(
        "pdf_to_ico", "PDF para ICO", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_ico, badge="ICO",
    ),
    Operation(
        "pdf_to_html", "PDF para HTML", "code", "html", Pick(False, PDF_TYPES),
        (
            Field("mode", "Modo de conversão", "choice", conversions.PDF_HTML_MODES[0], conversions.PDF_HTML_MODES),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),
        ),
        _pdf_to_html,
        badge="HTML",
    ),
    Operation(
        "pdf_to_powerpoint", "PDF para PowerPoint", "display", "pdf", Pick(False, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pptx"),), _pdf_to_powerpoint,
    ),
    Operation(
        "pdf_to_excel", "PDF para Excel", "table", "pdf", Pick(False, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.xlsx"),), _pdf_to_excel,
    ),
    Operation(
        "pdf_to_markdown", "PDF para Markdown", "hashtag", "pdf", Pick(False, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),), _pdf_to_markdown,
    ),
    Operation(
        "excel_to_pdf", "Excel para PDF", "file-pdf", "excel", Pick(False, EXCEL_TYPES),
        (NAME_PDF,), _office_to_pdf, badge="PDF",
    ),
    Operation(
        "excel_to_csv", "Excel para CSV", "table", "excel", Pick(False, XLSX_TYPES),
        (Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}.csv"),),
        partial(_excel_convert, target_format="csv"),
        badge="CSV",
    ),
    Operation(
        "excel_to_json", "Excel para JSON", "code", "excel", Pick(False, XLSX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.json"),),
        partial(_excel_convert, target_format="json"),
        badge="JSON",
    ),
    Operation(
        "excel_to_markdown", "Excel para Markdown", "hashtag", "excel", Pick(False, XLSX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),),
        partial(_excel_convert, target_format="md"),
        badge="MD",
    ),
    Operation(
        "excel_to_html", "Excel para HTML", "code", "excel", Pick(False, XLSX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),),
        partial(_excel_convert, target_format="html"),
        badge="HTML",
    ),
    Operation(
        "excel_to_txt", "Excel para TXT", "file-lines", "excel", Pick(False, XLSX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),),
        partial(_excel_convert, target_format="txt"),
        badge="TXT",
    ),
    Operation(
        "excel_merge", "Juntar planilhas", "object-group", "excel", Pick(True, XLSX_TYPES),
        (
            Field("mode", "Modo", "choice", excel_operations.EXCEL_MERGE_MODES[0], excel_operations.EXCEL_MERGE_MODES),
            Field("name", "Nome do arquivo em Downloads", "name", "juntado.xlsx"),
        ),
        _excel_merge,
    ),
    Operation(
        "excel_split", "Separar abas", "scissors", "excel", Pick(False, XLSX_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_abas"),),
        _excel_split,
    ),
    Operation(
        "excel_remove_sheets", "Remover abas", "trash-can", "excel", Pick(False, XLSX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("sheets", "Abas a remover", "text", "", help=excel_operations.SHEET_SELECTION_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_editado.xlsx"),
        ),
        _excel_remove_sheets,
    ),
    Operation(
        "excel_extract_sheets", "Extrair abas", "arrow-up-right-from-square", "excel", Pick(False, XLSX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("sheets", "Abas a extrair", "text", "", help=excel_operations.SHEET_SELECTION_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_abas.xlsx"),
        ),
        _excel_extract_sheets,
    ),
    Operation(
        "excel_compare", "Comparar planilhas", "code-compare", "multi", Pick(True, XLSX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "comparacao_excel.html"),),
        _excel_compare,
    ),
    Operation(
        "excel_redact", "Anonimizar Excel", "eye-slash", "excel", Pick(False, XLSX_TYPES),
        (
            Field("mode", "Modo", "choice", REDACT_MODES[0], REDACT_MODES),
            Field("entities", "Dados a anonimizar", "text", ",".join(DEFAULT_ANONYMIZE_ENTITIES)),
            Field("terms", "Seleções manuais", "text", ""),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_anonimizado.xlsx"),
        ),
        _excel_redact,
    ),
    Operation(
        "excel_images", "Extrair imagens do Excel", "file-excel", "excel", Pick(False, XLSX_TYPES),
        (IMAGE_FORMAT, IMAGE_FOLDER),
        _excel_images,
    ),
    Operation(
        "csv_to_excel", "CSV para Excel", "file-excel", "excel", Pick(False, CSV_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.xlsx"),),
        _csv_to_excel,
        badge="XLSX",
    ),
    Operation(
        "csv_to_json", "CSV para JSON", "code", "data", Pick(False, CSV_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.json"),),
        partial(_csv_convert, target_format="json"),
        badge="JSON",
    ),
    Operation(
        "csv_to_markdown", "CSV para Markdown", "hashtag", "text", Pick(False, CSV_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),),
        partial(_csv_convert, target_format="md"),
        badge="MD",
    ),
    Operation(
        "csv_to_html", "CSV para HTML", "code", "html", Pick(False, CSV_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),),
        partial(_csv_convert, target_format="html"),
        badge="HTML",
    ),
    Operation(
        "csv_to_txt", "CSV para TXT", "file-lines", "text", Pick(False, CSV_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),),
        partial(_csv_convert, target_format="txt"),
        badge="TXT",
    ),
    Operation(
        "csv_to_pdf", "CSV para PDF", "file-pdf", "pdf", Pick(False, CSV_TYPES),
        (NAME_PDF,),
        partial(_csv_convert, target_format="pdf"),
        badge="PDF",
    ),
    Operation(
        "json_to_excel", "JSON para Excel", "file-excel", "excel", Pick(False, JSON_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.xlsx"),),
        _json_to_excel,
        badge="XLSX",
    ),
    Operation("word_to_html", "Word para HTML", "code", "html", Pick(False, DOCX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),), _single_conv(conversions.word_to_html), badge="HTML"),
    Operation("word_to_txt", "Word para TXT", "file-lines", "text", Pick(False, DOCX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),), _single_conv(conversions.word_to_txt), badge="TXT"),
    Operation("word_to_powerpoint", "Word para PowerPoint", "file-powerpoint", "powerpoint", Pick(False, DOCX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pptx"),), _single_conv(conversions.word_to_powerpoint), badge="PPTX"),
    Operation("powerpoint_to_html", "PowerPoint para HTML", "code", "html", Pick(False, PPTX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),), _single_conv(conversions.powerpoint_to_html), badge="HTML"),
    Operation("powerpoint_to_markdown", "PowerPoint para Markdown", "hashtag", "text", Pick(False, PPTX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),), _single_conv(conversions.powerpoint_to_markdown), badge="MD"),
    Operation("powerpoint_to_txt", "PowerPoint para TXT", "file-lines", "text", Pick(False, PPTX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),), _single_conv(conversions.powerpoint_to_txt), badge="TXT"),
    Operation("powerpoint_to_word", "PowerPoint para Word", "file-word", "word", Pick(False, PPTX_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.docx"),), _single_conv(conversions.powerpoint_to_word), badge="DOCX"),
    Operation("json_to_csv", "JSON para CSV", "table", "data", Pick(False, JSON_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.csv"),), _single_conv(conversions.json_to_csv), badge="CSV"),
    Operation("json_to_xml", "JSON para XML", "file-code", "data", Pick(False, JSON_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.xml"),), _single_conv(conversions.json_to_xml), badge="XML"),
    Operation("json_to_html", "JSON para HTML", "code", "html", Pick(False, JSON_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),), _single_conv(conversions.json_to_html), badge="HTML"),
    Operation("json_to_markdown", "JSON para Markdown", "hashtag", "text", Pick(False, JSON_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),), _single_conv(conversions.json_to_markdown), badge="MD"),
    Operation("json_to_pdf", "JSON para PDF", "file-pdf", "pdf", Pick(False, JSON_TYPES), (NAME_PDF,), _single_conv(conversions.json_to_pdf), badge="PDF"),
    Operation("xml_to_json", "XML para JSON", "file-code", "data", Pick(False, XML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.json"),), _single_conv(conversions.xml_to_json), badge="JSON"),
    Operation("xml_to_csv", "XML para CSV", "table", "data", Pick(False, XML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.csv"),), _single_conv(conversions.xml_to_csv), badge="CSV"),
    Operation("xml_to_excel", "XML para Excel", "file-excel", "excel", Pick(False, XML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.xlsx"),), _single_conv(conversions.xml_to_excel), badge="XLSX"),
    Operation("xml_to_html", "XML para HTML", "code", "html", Pick(False, XML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),), _single_conv(conversions.xml_to_html), badge="HTML"),
    Operation("xml_to_txt", "XML para TXT", "file-lines", "text", Pick(False, XML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),), _single_conv(conversions.xml_to_txt), badge="TXT"),
    Operation("xml_to_pdf", "XML para PDF", "file-pdf", "pdf", Pick(False, XML_TYPES), (NAME_PDF,), _single_conv(conversions.xml_to_pdf), badge="PDF"),
    Operation("txt_to_html", "TXT para HTML", "code", "html", Pick(False, TXT_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),), _single_conv(conversions.txt_to_html), badge="HTML"),
    Operation("markdown_to_txt", "Markdown para TXT", "file-lines", "text", Pick(False, MD_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),), _single_conv(conversions.markdown_to_txt), badge="TXT"),
    Operation("markdown_to_powerpoint", "Markdown para PowerPoint", "file-powerpoint", "powerpoint", Pick(False, MD_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pptx"),), _single_conv(conversions.markdown_to_powerpoint), badge="PPTX"),
    Operation("html_to_markdown", "HTML para Markdown", "hashtag", "text", Pick(False, HTML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),), _single_conv(conversions.html_to_markdown), badge="MD"),
    Operation("html_to_txt", "HTML para TXT", "file-lines", "text", Pick(False, HTML_TYPES), (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),), _single_conv(conversions.html_to_txt), badge="TXT"),
    Operation(
        "json_format", "Formatar JSON", "code", "data", Pick(False, JSON_TYPES),
        (
            Field("mode", "Modo", "choice", "Formatar (indentado)", ("Formatar (indentado)", "Minificar (compacto)")),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_formatado.json"),
        ),
        _json_format,
        badge="JSON",
    ),
    Operation(
        "xml_format", "Formatar XML", "file-code", "data", Pick(False, XML_TYPES),
        (
            Field("mode", "Modo", "choice", "Formatar (indentado)", ("Formatar (indentado)", "Minificar (compacto)")),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_formatado.xml"),
        ),
        _xml_format,
        badge="XML",
    ),
    Operation(
        "html_format", "Formatar HTML", "code", "html", Pick(False, HTML_TYPES),
        (
            Field("mode", "Modo", "choice", "Formatar (indentado)", ("Formatar (indentado)", "Minificar (compacto)")),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_formatado.html"),
        ),
        _html_format,
        badge="HTML",
    ),
    Operation(
        "csv_format", "Formatar CSV", "table", "data", Pick(False, CSV_TYPES),
        (
            Field("delimiter", "Delimitador", "choice", "Ponto e vírgula (;)", ("Ponto e vírgula (;)", "Vírgula (,)", "Tab (\\t)", "Manter")),
            Field("encoding", "Codificação", "choice", "UTF-8", ("UTF-8", "UTF-8 com BOM (Excel)", "Windows-1252")),
            Field("line_ending", "Quebra de linha", "choice", "CRLF (Windows)", ("CRLF (Windows)", "LF (Unix)")),
            Field("quoting", "Aspas", "choice", "Mínimo", ("Mínimo", "Todos os campos")),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_formatado.csv"),
        ),
        _csv_format,
        badge="CSV",
    ),
    Operation(
        "markdown_format", "Formatar Markdown", "hashtag", "text", Pick(False, MD_TYPES),
        (
            Field("list_marker", "Marcador de lista", "choice", "Hífen (-)", ("Hífen (-)", "Asterisco (*)", "Manter")),
            Field("align_tables", "Alinhar tabelas", "choice", "Sim", ("Sim", "Não")),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_formatado.md"),
        ),
        _markdown_format,
        badge="MD",
    ),
    Operation(
        "txt_format", "Formatar TXT", "file-lines", "text", Pick(False, TXT_TYPES),
        (
            Field("blank_lines", "Linhas em branco", "choice", "Reduzir duplicadas", ("Reduzir duplicadas", "Remover todas", "Manter")),
            Field("line_ending", "Quebra de linha", "choice", "LF (Unix)", ("LF (Unix)", "CRLF (Windows)")),
            Field("encoding", "Codificação", "choice", "UTF-8", ("UTF-8", "UTF-8 com BOM (Excel)", "Windows-1252")),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_formatado.txt"),
        ),
        _txt_format,
        badge="TXT",
    ),
    Operation(
        "eml_edit", "Editar e-mail", "envelope", "email", Pick(False, EML_TYPES),
        (
            Field("from", "De (From)", "text", ""),
            Field("to", "Para (To)", "text", ""),
            Field("cc", "Cc", "text", ""),
            Field("bcc", "Cco (Bcc)", "text", ""),
            Field("subject", "Assunto", "text", ""),
            Field("date", "Data", "text", ""),
            Field("body", "Corpo (texto)", "text", ""),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_editado.eml"),
        ),
        _eml_edit,
        badge="EML",
    ),
    Operation(
        "eml_to_html", "EML para HTML", "code", "html", Pick(False, EML_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),),
        partial(_eml_convert, target_format="html"),
        badge="HTML",
    ),
    Operation(
        "eml_to_pdf", "EML para PDF", "file-pdf", "pdf", Pick(False, EML_TYPES),
        (NAME_PDF,),
        partial(_eml_convert, target_format="pdf"),
        badge="PDF",
    ),
    Operation(
        "eml_to_txt", "EML para TXT", "file-lines", "text", Pick(False, EML_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.txt"),),
        partial(_eml_convert, target_format="txt"),
        badge="TXT",
    ),
    Operation(
        "eml_to_markdown", "EML para Markdown", "hashtag", "text", Pick(False, EML_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),),
        partial(_eml_convert, target_format="md"),
        badge="MD",
    ),
    Operation(
        "eml_to_word", "EML para Word", "file-word", "word", Pick(False, EML_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.docx"),),
        partial(_eml_convert, target_format="docx"),
        badge="DOCX",
    ),
    Operation(
        "image_compress", "Comprimir imagens", "compress", "image", Pick(True, IMAGE_TYPES),
        (
            Field("quality", "Qualidade (10 a 95)", "text", "75"),
            Field("max_width", "Largura máxima em px (opcional)", "text", ""),
            Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}_comprimido"),
        ),
        _image_compress,
    ),
    Operation(
        "image_crop", "Cortar imagens", "crop-simple", "image", Pick(True, IMAGE_TYPES),
        (
            Field("margins", "Margens em % (esq, sup, dir, inf)", "text", "10, 10, 10, 10"),
            Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}_cortado"),
        ),
        _image_crop,
    ),
    Operation(
        "image_resize", "Redimensionar imagens", "magnifying-glass-plus", "image", Pick(True, IMAGE_TYPES),
        (
            Field("aspect_ratio", "Proporção", "choice", conversions._IMAGE_ASPECT_RATIOS[0], conversions._IMAGE_ASPECT_RATIOS),
            Field("width", "Largura em px (opcional)", "text", ""),
            Field("height", "Altura em px (opcional)", "text", ""),
            Field("keep_aspect", "Manter proporção", "choice", "Sim", ("Sim", "Não")),
            Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}_redimensionado"),
        ),
        _image_resize,
    ),
    Operation(
        "image_rotate", "Girar / Espelhar", "rotate-right", "image", Pick(True, IMAGE_TYPES),
        (
            Field("transform", "Rotação", "choice", conversions._IMAGE_TRANSFORMS[0], conversions._IMAGE_TRANSFORMS),
            Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}_girado"),
        ),
        _image_rotate,
    ),
    Operation(
        "image_strip_metadata", "Remover metadados EXIF", "shield-halved", "image", Pick(True, IMAGE_TYPES),
        (Field("name", "Nome do arquivo ou pasta em Downloads", "name", "{stem}_sem_exif"),),
        _image_strip_metadata,
    ),
    Operation(
        "html_to_pdf", "HTML para PDF", "file-pdf", "pdf", Pick(False, HTML_TYPES),
        (NAME_PDF,), _html_to_pdf,
    ),
    Operation(
        "html_to_word", "HTML para Word", "file-word", "word", Pick(False, HTML_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.docx"),), _html_to_word,
    ),
    Operation(
        "html_to_powerpoint", "HTML para PowerPoint", "file-powerpoint", "powerpoint", Pick(False, HTML_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pptx"),), _html_to_powerpoint,
    ),
    Operation(
        "txt_to_pdf", "TXT para PDF", "file-pdf", "pdf", Pick(False, TXT_TYPES),
        (NAME_PDF,), _txt_to_pdf,
    ),
    Operation(
        "txt_to_word", "TXT para Word", "file-word", "word", Pick(False, TXT_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.docx"),), _txt_to_word,
    ),
    Operation(
        "txt_to_markdown", "TXT para Markdown", "hashtag", "text", Pick(False, TXT_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),), _txt_to_markdown,
    ),
    Operation(
        "markdown_to_pdf", "Markdown para PDF", "file-pdf", "pdf", Pick(False, MD_TYPES),
        (NAME_PDF,), _markdown_to_pdf,
    ),
    Operation(
        "markdown_to_word", "Markdown para Word", "file-word", "word", Pick(False, MD_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.docx"),), _markdown_to_word,
    ),
    Operation(
        "markdown_to_html", "Markdown para HTML", "code", "html", Pick(False, MD_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.html"),), _markdown_to_html,
    ),
    Operation(
        "merge", "Juntar PDFs", "object-group", "multi", Pick(True, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "juntado.pdf"),), _merge,
    ),
    Operation(
        "split", "Dividir em páginas", "scissors", "pdf", Pick(False, PDF_TYPES),
        (PAGES, Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_paginas")), _split,
    ),
    Operation(
        "rotate", "Girar páginas", "rotate-right", "pdf", Pick(False, PDF_TYPES),
        (
            Field("degrees", "Graus no sentido horário", "choice", "90", ("90", "180", "270")),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_girado.pdf"),
        ),
        _rotate,
    ),
    Operation(
        "extract_text", "Extrair texto do PDF", "file-lines", "pdf", Pick(False, PDF_TYPES),
        (PAGES, Field("name", "Nome do arquivo em Downloads", "name", "{stem}_texto.txt")), _extract_text,
    ),
    Operation(
        "protect", "Proteger com senha", "lock", "pdf", Pick(False, PDF_TYPES),
        (
            Field("password", "Senha", "password"),
            Field("confirm", "Confirme a senha", "password"),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_protegido.pdf"),
        ),
        _protect,
    ),
    Operation(
        "watermark", "Marca d'água", "droplet", "pdf", Pick(False, PDF_TYPES),
        (
            Field("text", "Texto da marca d'água", "text", "CONFIDENCIAL"),
            Field("font", "Fonte", "choice", DEFAULT_WATERMARK_FONT, tuple(TEXT_FONTS)),
            Field("pattern", "Padrão", "choice", WATERMARK_PATTERNS[0], WATERMARK_PATTERNS),
            Field("position", "Localização", "choice", WATERMARK_POSITIONS[0], WATERMARK_POSITIONS),
            Field("size", "Tamanho", "text", "36"),
            Field("opacity", "Opacidade", "text", "35"),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_marca.pdf"),
        ),
        _watermark,
    ),
    Operation(
        "page_numbers", "Numerar páginas", "list-ol", "pdf", Pick(False, PDF_TYPES),
        (
            Field("position", "Localização", "choice", PAGE_NUMBER_POSITIONS[0], PAGE_NUMBER_POSITIONS),
            Field("font", "Fonte", "choice", DEFAULT_NUMBER_FONT, tuple(TEXT_FONTS)),
            Field("size", "Tamanho", "text", "10"),
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_numerado.pdf"),
        ),
        _page_numbers,
    ),
    Operation(
        "pdf_tables", "Extrair tabelas do PDF", "file-pdf", "pdf", Pick(False, PDF_TYPES),
        (TABLE_FORMAT, PAGES, TABLE_NAME), _pdf_tables,
    ),
    Operation(
        "word_tables", "Extrair tabelas do Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (TABLE_FORMAT, TABLE_NAME), _word_tables,
    ),
    Operation(
        "powerpoint_tables", "Extrair tabelas do PowerPoint", "file-powerpoint", "powerpoint", Pick(False, PPTX_TYPES),
        (TABLE_FORMAT, TABLE_NAME), _powerpoint_tables,
    ),
    Operation(
        "image_tables", "Extrair tabelas de imagem", "file-image", "image", Pick(False, IMAGE_TYPES),
        (TABLE_FORMAT, TABLE_NAME), _image_tables,
    ),
    Operation(
        "pdf_references", "Extrair referências do PDF", "file-pdf", "pdf", Pick(False, PDF_TYPES),
        (REF_FORMAT, REF_STYLE, REF_LAYOUT, REF_NAME), _extract_references,
    ),
    Operation(
        "word_references", "Extrair referências do Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (REF_FORMAT, REF_STYLE, REF_NAME), _extract_references,
    ),
    Operation(
        "text_references", "Extrair referências de texto", "file-lines", "text", Pick(False, REF_TEXT_TYPES),
        (REF_FORMAT, REF_STYLE, REF_NAME), _extract_references,
    ),
    Operation(
        "pdf_images", "Extrair imagens do PDF", "file-pdf", "pdf", Pick(False, PDF_TYPES),
        (IMAGE_FORMAT, PAGES, IMAGE_FOLDER), _pdf_images,
    ),
    Operation(
        "word_images", "Extrair imagens do Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (IMAGE_FORMAT, IMAGE_FOLDER), _word_images,
    ),
    Operation(
        "powerpoint_images", "Extrair imagens do PowerPoint", "file-powerpoint", "powerpoint", Pick(False, PPTX_TYPES),
        (IMAGE_FORMAT, IMAGE_FOLDER), _powerpoint_images,
    ),
    Operation(
        "pdf_to_png", "PDF para PNG", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_png, badge="PNG",
    ),
    Operation(
        "images_to_pdf", "Imagens para PDF", "file-pdf", "pdf", Pick(True, IMAGE_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "imagens.pdf"),), _images_to_pdf,
    ),
    Operation(
        "pdf_to_word", "PDF para Word", "file-export", "pdf", Pick(False, PDF_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.docx"),), _pdf_to_word,
    ),
    Operation(
        "word_replace", "Substituir texto", "pen-to-square", "word", Pick(False, DOCX_TYPES),
        (
            Field("find", "Texto a procurar", "text"),
            Field("replace", "Substituir por", "text"),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_editado.docx"),
        ),
        _word_replace,
    ),
    Operation(
        "word_extract_text", "Extrair texto do Word", "file-lines", "word", Pick(False, DOCX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_texto.txt"),), _word_extract_text,
    ),
    Operation(
        "word_page_numbers", "Numerar páginas", "list-ol", "word", Pick(False, DOCX_TYPES),
        (
            Field("position", "Localização", "choice", PAGE_NUMBER_POSITIONS[0], PAGE_NUMBER_POSITIONS),
            Field("font", "Fonte", "choice", DEFAULT_NUMBER_FONT, tuple(TEXT_FONTS)),
            Field("size", "Tamanho", "text", "10"),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_numerado.docx"),
        ),
        _word_page_numbers,
    ),
    Operation(
        "word_to_pdf", "Word para PDF", "file-word", "word", Pick(False, WORD_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pdf"),), _office_to_pdf,
    ),
    Operation(
        "word_to_markdown", "Word para Markdown", "hashtag", "word", Pick(False, DOCX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.md"),), _word_to_markdown,
    ),
    Operation(
        "word_redact", "Anonimizar Word", "eye-slash", "word", Pick(False, DOCX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("entities", "Dados a anonimizar", "text", ",".join(DEFAULT_ANONYMIZE_ENTITIES)),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_anonimizado.docx"),
        ),
        _word_redact,
    ),
    Operation(
        "word_strip_metadata", "Remover metadados", "eraser", "word", Pick(False, DOCX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_limpo.docx"),), _word_strip_metadata,
    ),
    Operation(
        "word_merge", "Juntar Word", "file-word", "word", Pick(True, DOCX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "juntado.docx"),), _word_merge,
    ),
    Operation(
        "word_split", "Dividir Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (
            Field("split_mode", "Dividir por", "choice", "Automático", docx_operations.WORD_SPLIT_MODES),
            Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_partes"),
        ),
        _word_split,
    ),
    Operation(
        "word_remove_sections", "Remover seções do Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("split_mode", "Separar seções por", "choice", "Automático", docx_operations.WORD_SPLIT_MODES),
            Field("pages", "Seções a remover", "pages", "", help=PAGES_REQUIRED_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_sem_secoes.docx"),
        ),
        _word_remove_sections,
    ),
    Operation(
        "word_extract_sections", "Extrair seções do Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("split_mode", "Separar seções por", "choice", "Automático", docx_operations.WORD_SPLIT_MODES),
            Field("pages", "Seções a extrair", "pages", "", help=PAGES_REQUIRED_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_extraido.docx"),
        ),
        _word_extract_sections,
    ),
    Operation(
        "word_organize_sections", "Reordenar seções do Word", "file-word", "word", Pick(False, DOCX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("split_mode", "Separar seções por", "choice", "Automático", docx_operations.WORD_SPLIT_MODES),
            Field("order", "Ordem das seções", "pages", "", help=ORDER_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_organizado.docx"),
        ),
        _word_organize_sections,
    ),
    Operation(
        "powerpoint_merge", "Juntar PowerPoint", "file-powerpoint", "powerpoint", Pick(True, PPTX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "juntado.pptx"),), _powerpoint_merge,
    ),
    Operation(
        "powerpoint_split", "Dividir PowerPoint", "file-powerpoint", "powerpoint", Pick(False, PPTX_TYPES),
        (
            Field("chunk_size", "Slides por arquivo", "text", "1"),
            Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_slides"),
        ),
        _powerpoint_split,
    ),
    Operation(
        "powerpoint_remove_slides", "Remover slides", "file-powerpoint", "powerpoint", Pick(False, PPTX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("pages", "Slides a remover", "pages", "", help=PAGES_REQUIRED_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_sem_slides.pptx"),
        ),
        _powerpoint_remove_slides,
    ),
    Operation(
        "powerpoint_extract_slides", "Extrair slides", "file-powerpoint", "powerpoint", Pick(False, PPTX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("pages", "Slides a extrair", "pages", "", help=PAGES_REQUIRED_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_extraido.pptx"),
        ),
        _powerpoint_extract_slides,
    ),
    Operation(
        "powerpoint_organize_slides", "Reordenar slides", "file-powerpoint", "powerpoint", Pick(False, PPTX_TYPES),
        (
            Field("mode", "Modo", "choice", "Automático", ("Automático", "Manual")),
            Field("order", "Ordem dos slides", "pages", "", help=ORDER_HELP),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_organizado.pptx"),
        ),
        _powerpoint_organize_slides,
    ),
    Operation(
        "powerpoint_replace", "Substituir texto", "pen-to-square", "powerpoint", Pick(False, PPTX_TYPES),
        (
            Field("find", "Texto a procurar", "text"),
            Field("replace", "Substituir por", "text"),
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_editado.pptx"),
        ),
        _powerpoint_replace,
    ),
    Operation(
        "powerpoint_extract_text", "Extrair texto do PowerPoint", "file-lines", "powerpoint", Pick(False, PPTX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_texto.txt"),), _powerpoint_extract_text,
    ),
    Operation(
        "image_extract_text", "Extrair texto de imagem", "file-image", "image", Pick(False, IMAGE_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_texto.txt"),), _image_extract_text,
    ),
    Operation(
        "powerpoint_remove_notes", "Remover notas", "eraser", "powerpoint", Pick(False, PPTX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_sem_notas.pptx"),), _powerpoint_remove_notes,
    ),
    Operation(
        "powerpoint_to_pdf", "PowerPoint para PDF", "file-powerpoint", "powerpoint", Pick(False, POWERPOINT_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pdf"),), _office_to_pdf,
    ),
    *_IMAGE_OPS,
)

OPERATIONS: dict[str, Operation] = {operation.id: operation for operation in _OPERATION_LIST}

# Main screen order: tool-first hierarchy (ferramenta -> subferramenta -> ... -> tipo de arquivo).
CATEGORIES: tuple[Category, ...] = (
    Category("organize", "Organizar", "layer-group", "indigo", (
        Group(
            "org_merge", "Juntar", "object-group", ("merge", "word_merge", "powerpoint_merge", "excel_merge"),
            op_icons=(("merge", "file-pdf"), ("word_merge", "file-word"), ("powerpoint_merge", "file-powerpoint"), ("excel_merge", "file-excel")),
            op_colors=(("merge", "pdf"), ("word_merge", "word"), ("powerpoint_merge", "powerpoint"), ("excel_merge", "excel")),
        ),
        Group(
            "org_split", "Dividir", "scissors", ("split", "word_split", "powerpoint_split", "excel_split"),
            op_icons=(("split", "file-pdf"), ("word_split", "file-word"), ("powerpoint_split", "file-powerpoint"), ("excel_split", "file-excel")),
            op_colors=(("split", "pdf"), ("word_split", "word"), ("powerpoint_split", "powerpoint"), ("excel_split", "excel")),
        ),
        Group(
            "org_remove", "Remover", "trash-can", ("remove_pages", "word_remove_sections", "powerpoint_remove_slides", "excel_remove_sheets"),
            op_icons=(("remove_pages", "file-pdf"), ("word_remove_sections", "file-word"), ("powerpoint_remove_slides", "file-powerpoint"), ("excel_remove_sheets", "file-excel")),
            op_colors=(("remove_pages", "pdf"), ("word_remove_sections", "word"), ("powerpoint_remove_slides", "powerpoint"), ("excel_remove_sheets", "excel")),
        ),
        Group(
            "org_extract", "Extrair páginas / slides / abas", "arrow-up-right-from-square", ("extract_pages", "word_extract_sections", "powerpoint_extract_slides", "excel_extract_sheets"),
            op_icons=(("extract_pages", "file-pdf"), ("word_extract_sections", "file-word"), ("powerpoint_extract_slides", "file-powerpoint"), ("excel_extract_sheets", "file-excel")),
            op_colors=(("extract_pages", "pdf"), ("word_extract_sections", "word"), ("powerpoint_extract_slides", "powerpoint"), ("excel_extract_sheets", "excel")),
        ),
        Group(
            "org_reorder", "Reordenar", "sort", ("organize_pages", "word_organize_sections", "powerpoint_organize_slides"),
            op_icons=(("organize_pages", "file-pdf"), ("word_organize_sections", "file-word"), ("powerpoint_organize_slides", "file-powerpoint")),
            op_colors=(("organize_pages", "pdf"), ("word_organize_sections", "word"), ("powerpoint_organize_slides", "powerpoint")),
        ),
    )),
    Category("optimize", "Otimizar", "compress", "teal", (
        Group(
            "opt_compress", "Comprimir", "compress", ("compress", "image_compress"),
            op_icons=(("compress", "file-pdf"), ("image_compress", "file-image")),
            op_colors=(("compress", "pdf"), ("image_compress", "image")),
        ),
        Group(
            "opt_repair", "Reparar", "screwdriver-wrench", ("repair",),
            op_icons=(("repair", "file-pdf"),),
            op_colors=(("repair", "pdf"),),
        ),
        Group(
            "opt_ocr", "OCR", "magnifying-glass", ("ocr_pdf",),
            op_icons=(("ocr_pdf", "file-pdf"),),
            op_colors=(("ocr_pdf", "pdf"),),
        ),
    )),
    Category("edit", "Editar", "pen-to-square", "violet", (
        Group(
            "edit_rotate", "Girar / Espelhar", "rotate-right", ("rotate", "image_rotate"),
            op_icons=(("rotate", "file-pdf"), ("image_rotate", "file-image")),
            op_colors=(("rotate", "pdf"), ("image_rotate", "image")),
        ),
        Group(
            "edit_crop", "Recortar", "crop-simple", ("crop", "image_crop"),
            op_icons=(("crop", "file-pdf"), ("image_crop", "file-image")),
            op_colors=(("crop", "pdf"), ("image_crop", "image")),
        ),
        Group(
            "edit_resize", "Redimensionar", "magnifying-glass-plus", ("image_resize",),
            op_icons=(("image_resize", "file-image"),),
            op_colors=(("image_resize", "image"),),
        ),
        Group(
            "edit_replace", "Substituir texto", "pen-to-square", ("word_replace", "powerpoint_replace"),
            op_icons=(("word_replace", "file-word"), ("powerpoint_replace", "file-powerpoint")),
            op_colors=(("word_replace", "word"), ("powerpoint_replace", "powerpoint")),
        ),
        Group(
            "edit_mark", "Marcar / Numerar", "list-ol", (),
            groups=(
                Group(
                    "edit_page_numbers", "Numerar páginas", "list-ol", ("page_numbers", "word_page_numbers"),
                    op_icons=(("page_numbers", "file-pdf"), ("word_page_numbers", "file-word")),
                    op_colors=(("page_numbers", "pdf"), ("word_page_numbers", "word")),
                ),
                Group(
                    "edit_watermark", "Marca d'água", "droplet", ("watermark",),
                    op_icons=(("watermark", "file-pdf"),),
                    op_colors=(("watermark", "pdf"),),
                ),
            ),
        ),
        Group(
            "edit_format", "Formatar", "code",
            ("json_format", "xml_format", "html_format", "csv_format", "markdown_format", "txt_format"),
            op_icons=(
                ("json_format", "file-code"),
                ("xml_format", "file-code"),
                ("html_format", "code"),
                ("csv_format", "table"),
                ("markdown_format", "hashtag"),
                ("txt_format", "file-lines"),
            ),
            op_colors=(
                ("json_format", "data"),
                ("xml_format", "data"),
                ("html_format", "html"),
                ("csv_format", "data"),
                ("markdown_format", "text"),
                ("txt_format", "text"),
            ),
        ),
        Group(
            "edit_email", "E-mail", "envelope", ("eml_edit",),
            op_icons=(("eml_edit", "envelope"),),
            op_colors=(("eml_edit", "email"),),
        ),
    )),
    Category("security", "Segurança", "shield-halved", "gold", (
        Group(
            "sec_protect", "Proteger", "lock", ("protect",),
            op_icons=(("protect", "file-pdf"),),
            op_colors=(("protect", "pdf"),),
        ),
        Group(
            "sec_unlock", "Desbloquear", "unlock", ("unlock",),
            op_icons=(("unlock", "file-pdf"),),
            op_colors=(("unlock", "pdf"),),
        ),
        Group(
            "sec_sign", "Assinar", "signature", ("sign",),
            op_icons=(("sign", "file-pdf"),),
            op_colors=(("sign", "pdf"),),
        ),
        Group(
            "sec_redact", "Anonimizar", "eye-slash", ("redact", "word_redact", "excel_redact"),
            op_icons=(("redact", "file-pdf"), ("word_redact", "file-word"), ("excel_redact", "file-excel")),
            op_colors=(("redact", "pdf"), ("word_redact", "word"), ("excel_redact", "excel")),
        ),
        Group(
            "sec_compare", "Comparar", "code-compare", ("compare", "excel_compare"),
            op_icons=(("compare", "file-pdf"), ("excel_compare", "file-excel")),
            op_colors=(("compare", "pdf"), ("excel_compare", "excel")),
        ),
        Group(
            "sec_privacy", "Limpar dados / notas", "eraser",
            ("word_strip_metadata", "image_strip_metadata", "powerpoint_remove_notes"),
            op_icons=(
                ("word_strip_metadata", "file-word"),
                ("image_strip_metadata", "file-image"),
                ("powerpoint_remove_notes", "file-powerpoint"),
            ),
            op_colors=(
                ("word_strip_metadata", "word"),
                ("image_strip_metadata", "image"),
                ("powerpoint_remove_notes", "powerpoint"),
            ),
        ),
    )),
    Category("extract", "Extrair", "box-open", "lime", (
        Group("tables", "Tabelas", "table", ("pdf_tables", "word_tables", "powerpoint_tables", "image_tables")),
        Group("images", "Imagens", "images", ("pdf_images", "word_images", "powerpoint_images", "excel_images")),
        Group(
            "text", "Texto", "file-lines",
            ("extract_text", "word_extract_text", "powerpoint_extract_text", "image_extract_text"),
            op_icons=(
                ("extract_text", "file-pdf"),
                ("word_extract_text", "file-word"),
                ("powerpoint_extract_text", "file-powerpoint"),
                ("image_extract_text", "file-image"),
            ),
        ),
        Group(
            "references", "Referências", "book-open",
            ("pdf_references", "word_references", "text_references"),
            op_icons=(
                ("pdf_references", "file-pdf"),
                ("word_references", "file-word"),
                ("text_references", "file-lines"),
            ),
        ),
    )),
    Category("conversor", "Converter", "arrow-right-arrow-left", "fuchsia", (
        Group("conv_pdf", "PDF", "file-pdf", (
            "pdf_to_word", "pdf_to_powerpoint", "pdf_to_excel", "pdf_to_markdown", "pdf_to_html",
        ), color="pdf", groups=(
            Group("conv_pdf_images", "Imagens", "images", (
                "pdf_to_png", "pdf_to_jpg", "pdf_to_webp", "pdf_to_tiff", "pdf_to_bmp", "pdf_to_ico",
            ), color="image"),
        )),
        Group("conv_word", "Word", "file-word", (
            "word_to_pdf", "word_to_powerpoint", "word_to_markdown", "word_to_html", "word_to_txt",
        ), color="word"),
        Group("conv_powerpoint", "PowerPoint", "file-powerpoint", (
            "powerpoint_to_pdf", "powerpoint_to_word", "powerpoint_to_markdown", "powerpoint_to_html", "powerpoint_to_txt",
        ), color="powerpoint"),
        Group("conv_excel", "Excel", "file-excel", (
            "excel_to_pdf", "excel_to_csv", "excel_to_json", "excel_to_markdown", "excel_to_html", "excel_to_txt",
        ), color="excel"),
        Group("conv_images", "Imagens", "images", ("images_to_pdf",), color="image", groups=_IMAGE_SUBGROUPS),
        Group("conv_csv", "CSV", "table", (
            "csv_to_excel", "csv_to_json", "csv_to_markdown", "csv_to_html", "csv_to_txt", "csv_to_pdf",
        ), color="data"),
        Group("conv_json", "JSON", "file-code", (
            "json_to_excel", "json_to_csv", "json_to_xml", "json_to_html", "json_to_markdown", "json_to_pdf",
        ), color="data"),
        Group("conv_xml", "XML", "file-code", (
            "xml_to_json", "xml_to_csv", "xml_to_excel", "xml_to_html", "xml_to_txt", "xml_to_pdf",
        ), color="data"),
        Group("conv_txt", "TXT", "file-lines", (
            "txt_to_pdf", "txt_to_word", "txt_to_markdown", "txt_to_html",
        ), color="text"),
        Group("conv_markdown", "Markdown", "hashtag", (
            "markdown_to_pdf", "markdown_to_word", "markdown_to_powerpoint", "markdown_to_html", "markdown_to_txt",
        ), color="text"),
        Group("conv_html", "HTML", "code", (
            "html_to_pdf", "html_to_word", "html_to_powerpoint", "html_to_markdown", "html_to_txt",
        ), color="html"),
        Group("conv_eml", "E-mail (.eml)", "envelope", (
            "eml_to_html", "eml_to_pdf", "eml_to_word", "eml_to_markdown", "eml_to_txt",
        ), color="email"),
    )),
)


def form_fields(operation: Operation, paths: list[Path]) -> list[dict]:
    """Fields of the operation form, with defaults filled in from the first selected file."""
    stem = paths[0].stem if paths else ""
    return [
        {
            "key": field.key,
            "label": field.label,
            "kind": field.kind,
            "value": field.default.replace("{stem}", stem) or (field.options[0] if field.options else ""),
            "options": list(field.options),
            "help": field.help,
        }
        for field in operation.fields
    ]
