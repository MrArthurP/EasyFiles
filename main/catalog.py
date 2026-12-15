"""Operations offered by the app: what each one asks the user and which function runs it.

The HTML interface reads this catalog; it has no tkinter or pywebview dependency.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import conversions
import docx_operations
import operations
import pptx_operations
from downloads import output_name

# Pages syntax shown by the "?" button next to the pages field.
PAGES_HELP = "Ex.: 1, 2-3, 6\nvírgula separa; hífen indica intervalo\nvazio = todas as páginas"

PDF_TYPES = ("Arquivos PDF (*.pdf)", "Todos os arquivos (*.*)")
IMAGE_TYPES = ("Imagens (*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.tif;*.tiff;*.webp)", "Todos os arquivos (*.*)")
WORD_TYPES = ("Documentos Word (*.docx;*.doc)", "Todos os arquivos (*.*)")
POWERPOINT_TYPES = ("Apresentações PowerPoint (*.pptx;*.ppt)", "Todos os arquivos (*.*)")
DOCX_TYPES = ("Documentos Word (*.docx)", "Todos os arquivos (*.*)")
PPTX_TYPES = ("Apresentações PowerPoint (*.pptx)", "Todos os arquivos (*.*)")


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
    color: str  # "pdf", "word", "powerpoint" or "multi" (neutral, for several input files)
    pick: Pick
    fields: tuple[Field, ...]
    run: Callable[[list[Path], dict[str, str]], Path]


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    icon: str
    color: str
    operations: tuple[str, ...]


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
    if not values["text"].strip():
        raise ValueError("informe o texto da marca d'água")
    return operations.add_watermark(paths[0], _name(values["name"]), values["text"], values["pages"])


def _page_numbers(paths: list[Path], values: dict[str, str]) -> Path:
    return operations.add_page_numbers(paths[0], _name(values["name"]), values["pages"])


def _pdf_to_png(paths: list[Path], values: dict[str, str]) -> Path:
    return conversions.pdf_to_png(paths[0], _name(values["folder"]))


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


def _word_page_numbers(paths: list[Path], values: dict[str, str]) -> Path:
    return docx_operations.add_page_numbers(paths[0], _name(values["name"]))


def _powerpoint_replace(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.replace_text(paths[0], _name(values["name"]), values["find"], values["replace"])


def _powerpoint_extract_text(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.extract_text(paths[0], _name(values["name"]))


def _powerpoint_remove_notes(paths: list[Path], values: dict[str, str]) -> Path:
    return pptx_operations.remove_notes(paths[0], _name(values["name"]))


PAGES = Field("pages", "Páginas", "pages", help=PAGES_HELP)

_OPERATION_LIST = (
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
        "extract_text", "Extrair texto", "file-lines", "pdf", Pick(False, PDF_TYPES),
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
            PAGES,
            Field("name", "Nome do arquivo em Downloads", "name", "{stem}_marca.pdf"),
        ),
        _watermark,
    ),
    Operation(
        "page_numbers", "Numerar páginas", "list-ol", "pdf", Pick(False, PDF_TYPES),
        (PAGES, Field("name", "Nome do arquivo em Downloads", "name", "{stem}_numerado.pdf")), _page_numbers,
    ),
    Operation(
        "pdf_to_png", "PDF para PNG", "file-image", "pdf", Pick(False, PDF_TYPES),
        (Field("folder", "Nome da pasta em Downloads", "folder", "{stem}_imagens"),), _pdf_to_png,
    ),
    Operation(
        "images_to_pdf", "Imagens para PDF", "images", "multi", Pick(True, IMAGE_TYPES),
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
        "word_extract_text", "Extrair texto", "file-lines", "word", Pick(False, DOCX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_texto.txt"),), _word_extract_text,
    ),
    Operation(
        "word_page_numbers", "Numerar páginas", "list-ol", "word", Pick(False, DOCX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_numerado.docx"),), _word_page_numbers,
    ),
    Operation(
        "word_to_pdf", "Word para PDF", "file-word", "word", Pick(False, WORD_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pdf"),), _office_to_pdf,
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
        "powerpoint_extract_text", "Extrair texto", "file-lines", "powerpoint", Pick(False, PPTX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_texto.txt"),), _powerpoint_extract_text,
    ),
    Operation(
        "powerpoint_remove_notes", "Remover notas", "eraser", "powerpoint", Pick(False, PPTX_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}_sem_notas.pptx"),), _powerpoint_remove_notes,
    ),
    Operation(
        "powerpoint_to_pdf", "PowerPoint para PDF", "file-powerpoint", "powerpoint", Pick(False, POWERPOINT_TYPES),
        (Field("name", "Nome do arquivo em Downloads", "name", "{stem}.pdf"),), _office_to_pdf,
    ),
)

OPERATIONS: dict[str, Operation] = {operation.id: operation for operation in _OPERATION_LIST}

# Main screen order: one tile per category; a category screen lists its operations.
CATEGORIES: tuple[Category, ...] = (
    Category("pdf", "PDF", "file-pdf", "pdf", (
        "merge", "split", "rotate", "extract_text", "protect", "watermark", "page_numbers",
    )),
    Category("word", "Word", "file-word", "word", (
        "word_replace", "word_extract_text", "word_page_numbers", "word_to_pdf",
    )),
    Category("powerpoint", "PowerPoint", "file-powerpoint", "powerpoint", (
        "powerpoint_replace", "powerpoint_extract_text", "powerpoint_remove_notes", "powerpoint_to_pdf",
    )),
    Category("conversor", "Conversor", "arrow-right-arrow-left", "multi", (
        "pdf_to_png", "images_to_pdf", "pdf_to_word", "word_to_pdf", "powerpoint_to_pdf",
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
