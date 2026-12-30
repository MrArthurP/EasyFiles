"""Composable multi-step file pipelines built from catalog operations."""

import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable
from uuid import uuid4

import app_settings
import i18n
from catalog import CATEGORIES, OPERATIONS, form_fields
from downloads import output_directory, output_name as safe_output_name, temporary_output_dir

# Operations that offer an interactive Manual viewer and can pause/resume anywhere inside a pipeline.
INTERACTIVE_OPS: frozenset[str] = frozenset({
    "crop",
    "redact",
    "sign",
    "organize_pages",
    "remove_pages",
    "extract_pages",
    "powerpoint_organize_slides",
    "powerpoint_remove_slides",
    "powerpoint_extract_slides",
    "word_organize_sections",
    "word_remove_sections",
    "word_extract_sections",
    "excel_remove_sheets",
    "excel_extract_sheets",
    "word_redact",
    "excel_redact",
    "image_crop",
    "image_resize",
    "image_rotate",
})

PIPELINE_ICONS: tuple[str, ...] = (
    "pipe",
    "bolt",
    "rocket",
    "gears",
    "wand-magic-sparkles",
    "diagram-project",
    "cubes",
    "filter",
    "star",
    "fire",
    "gem",
    "briefcase",
    "bookmark",
    "compass",
    "paper-plane",
    "shield-halved",
    "magnet",
    "wrench",
)

TYPE_LABELS: dict[str, str] = {
    "pdf": "PDF",
    "pdf_multi": "1+ PDFs",
    "pdf_pair": "2 PDFs",
    "docx": "Word (.docx)",
    "docx_multi": "2+ Word (.docx)",
    "pptx": "PowerPoint (.pptx)",
    "pptx_multi": "2+ PowerPoint (.pptx)",
    "xlsx": "Excel (.xlsx)",
    "xlsx_multi": "2+ Excel (.xlsx)",
    "xlsx_pair": "2 Excel (.xlsx)",
    "png": "PNG",
    "jpg": "JPG",
    "webp": "WEBP",
    "tiff": "TIFF",
    "bmp": "BMP",
    "ico": "ICO",
    "image": "Imagem",
    "image_multi": "1+ Imagens",
    "txt": "TXT",
    "md": "Markdown (.md)",
    "html": "HTML",
    "eml": "E-mail (.eml)",
    "json": "JSON",
    "csv": "CSV",
    "ref_source": "TXT / MD / HTML",
    "bib": "BibTeX (.bib)",
    "ris": "RIS (.ris)",
    "xml": "XML / MODS (.xml)",
    "nbib": "NBIB (.nbib)",
    "rdf": "RDF (.rdf)",
    "enw": "EndNote (.enw)",
    "folder(pdf)": "Pasta de PDFs",
    "folder(png)": "Pasta de PNGs",
    "folder(jpg)": "Pasta de JPGs",
    "folder(webp)": "Pasta de WEBPs",
    "folder(tiff)": "Pasta de TIFFs",
    "folder(bmp)": "Pasta de BMPs",
    "folder(ico)": "Pasta de ICOs",
    "folder(csv)": "Pasta de CSVs",
    "folder(xlsx)": "Pasta de Excel",
    "folder(docx)": "Pasta de Word",
    "folder(pptx)": "Pasta de PowerPoint",
}

_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")

_EXTENSIONS_FOR_INPUT: dict[str, tuple[str, ...]] = {
    "pdf": (".pdf",),
    "pdf_multi": (".pdf",),
    "pdf_pair": (".pdf",),
    "docx": (".docx",),
    "docx_multi": (".docx",),
    "word_doc": (".docx", ".doc"),
    "pptx": (".pptx",),
    "pptx_multi": (".pptx",),
    "powerpoint_doc": (".pptx", ".ppt"),
    "xlsx": (".xlsx", ".xlsm"),
    "xlsx_multi": (".xlsx", ".xlsm"),
    "xlsx_pair": (".xlsx", ".xlsm"),
    "excel_doc": (".xlsx", ".xls"),
    "csv": (".csv", ".tsv"),
    "json": (".json",),
    "png": (".png",),
    "jpg": (".jpg", ".jpeg"),
    "webp": (".webp",),
    "tiff": (".tif", ".tiff"),
    "bmp": (".bmp",),
    "image": _IMAGE_EXTENSIONS,
    "image_multi": _IMAGE_EXTENSIONS,
    "txt": (".txt",),
    "md": (".md", ".markdown"),
    "html": (".html", ".htm"),
    "eml": (".eml",),
    "ref_source": (".txt", ".md", ".markdown", ".html", ".htm"),
}

# Explicit (input_type, output_mode) per operation id.
# output_mode can be a static type string, "table_fmt", or "image_fmt".
_OPERATION_SPECS: dict[str, tuple[str, str]] = {
    "merge": ("pdf_multi", "pdf"),
    "split": ("pdf", "folder(pdf)"),
    "remove_pages": ("pdf", "pdf"),
    "extract_pages": ("pdf", "pdf"),
    "organize_pages": ("pdf", "pdf"),
    "extract_text": ("pdf", "txt"),
    "compress": ("pdf", "pdf"),
    "repair": ("pdf", "pdf"),
    "ocr_pdf": ("pdf", "pdf"),
    "rotate": ("pdf", "pdf"),
    "page_numbers": ("pdf", "pdf"),
    "watermark": ("pdf", "pdf"),
    "crop": ("pdf", "pdf"),
    "protect": ("pdf", "pdf"),
    "unlock": ("pdf", "pdf"),
    "sign": ("pdf", "pdf"),
    "redact": ("pdf", "pdf"),
    "compare": ("pdf_pair", "html"),
    "pdf_tables": ("pdf", "table_fmt"),
    "pdf_images": ("pdf", "image_fmt"),
    "pdf_to_png": ("pdf", "folder(png)"),
    "pdf_to_jpg": ("pdf", "folder(jpg)"),
    "pdf_to_webp": ("pdf", "folder(webp)"),
    "pdf_to_tiff": ("pdf", "folder(tiff)"),
    "pdf_to_bmp": ("pdf", "folder(bmp)"),
    "pdf_to_ico": ("pdf", "folder(ico)"),
    "pdf_to_word": ("pdf", "docx"),
    "pdf_to_powerpoint": ("pdf", "pptx"),
    "pdf_to_excel": ("pdf", "xlsx"),
    "pdf_to_markdown": ("pdf", "md"),
    "pdf_to_html": ("pdf", "html"),
    "word_replace": ("docx", "docx"),
    "word_extract_text": ("docx", "txt"),
    "word_page_numbers": ("docx", "docx"),
    "word_to_pdf": ("word_doc", "pdf"),
    "word_to_markdown": ("docx", "md"),
    "word_to_html": ("docx", "html"),
    "word_to_txt": ("docx", "txt"),
    "word_to_powerpoint": ("docx", "pptx"),
    "word_redact": ("docx", "docx"),
    "word_strip_metadata": ("docx", "docx"),
    "word_merge": ("docx_multi", "docx"),
    "word_split": ("docx", "folder(docx)"),
    "word_remove_sections": ("docx", "docx"),
    "word_extract_sections": ("docx", "docx"),
    "word_organize_sections": ("docx", "docx"),
    "word_tables": ("docx", "table_fmt"),
    "word_images": ("docx", "image_fmt"),
    "powerpoint_replace": ("pptx", "pptx"),
    "powerpoint_extract_text": ("pptx", "txt"),
    "powerpoint_remove_notes": ("pptx", "pptx"),
    "powerpoint_merge": ("pptx_multi", "pptx"),
    "powerpoint_split": ("pptx", "folder(pptx)"),
    "powerpoint_remove_slides": ("pptx", "pptx"),
    "powerpoint_extract_slides": ("pptx", "pptx"),
    "powerpoint_organize_slides": ("pptx", "pptx"),
    "powerpoint_to_pdf": ("powerpoint_doc", "pdf"),
    "powerpoint_to_word": ("pptx", "docx"),
    "powerpoint_to_markdown": ("pptx", "md"),
    "powerpoint_to_html": ("pptx", "html"),
    "powerpoint_to_txt": ("pptx", "txt"),
    "powerpoint_tables": ("pptx", "table_fmt"),
    "powerpoint_images": ("pptx", "image_fmt"),
    "excel_merge": ("xlsx_multi", "xlsx"),
    "excel_split": ("xlsx", "folder(xlsx)"),
    "excel_remove_sheets": ("xlsx", "xlsx"),
    "excel_extract_sheets": ("xlsx", "xlsx"),
    "excel_compare": ("xlsx_pair", "html"),
    "excel_redact": ("xlsx", "xlsx"),
    "excel_images": ("xlsx", "image_fmt"),
    "excel_to_pdf": ("excel_doc", "pdf"),
    "excel_to_csv": ("xlsx", "csv"),
    "excel_to_json": ("xlsx", "json"),
    "excel_to_markdown": ("xlsx", "md"),
    "excel_to_html": ("xlsx", "html"),
    "excel_to_txt": ("xlsx", "txt"),
    "csv_to_excel": ("csv", "xlsx"),
    "csv_to_json": ("csv", "json"),
    "csv_to_markdown": ("csv", "md"),
    "csv_to_html": ("csv", "html"),
    "csv_to_txt": ("csv", "txt"),
    "csv_to_pdf": ("csv", "pdf"),
    "json_to_excel": ("json", "xlsx"),
    "json_to_csv": ("json", "csv"),
    "json_to_xml": ("json", "xml"),
    "json_to_html": ("json", "html"),
    "json_to_markdown": ("json", "md"),
    "json_to_pdf": ("json", "pdf"),
    "xml_to_json": ("xml", "json"),
    "xml_to_csv": ("xml", "csv"),
    "xml_to_excel": ("xml", "xlsx"),
    "xml_to_html": ("xml", "html"),
    "xml_to_txt": ("xml", "txt"),
    "xml_to_pdf": ("xml", "pdf"),
    "json_format": ("json", "json"),
    "xml_format": ("xml", "xml"),
    "html_format": ("html", "html"),
    "csv_format": ("csv", "csv"),
    "markdown_format": ("md", "md"),
    "txt_format": ("txt", "txt"),
    "image_compress": ("image_multi", "image"),
    "image_crop": ("image_multi", "image"),
    "image_resize": ("image_multi", "image"),
    "image_rotate": ("image_multi", "image"),
    "image_strip_metadata": ("image_multi", "image"),
    "image_tables": ("image", "table_fmt"),
    "image_extract_text": ("image", "txt"),
    "pdf_references": ("pdf", "ref_fmt"),
    "word_references": ("docx", "ref_fmt"),
    "text_references": ("ref_source", "ref_fmt"),
    "images_to_pdf": ("image_multi", "pdf"),
    "txt_to_pdf": ("txt", "pdf"),
    "txt_to_word": ("txt", "docx"),
    "txt_to_markdown": ("txt", "md"),
    "txt_to_html": ("txt", "html"),
    "markdown_to_pdf": ("md", "pdf"),
    "markdown_to_word": ("md", "docx"),
    "markdown_to_powerpoint": ("md", "pptx"),
    "markdown_to_html": ("md", "html"),
    "markdown_to_txt": ("md", "txt"),
    "html_to_pdf": ("html", "pdf"),
    "html_to_word": ("html", "docx"),
    "html_to_powerpoint": ("html", "pptx"),
    "html_to_markdown": ("html", "md"),
    "html_to_txt": ("html", "txt"),
    "eml_edit": ("eml", "eml"),
    "eml_to_html": ("eml", "html"),
    "eml_to_pdf": ("eml", "pdf"),
    "eml_to_txt": ("eml", "txt"),
    "eml_to_markdown": ("eml", "md"),
    "eml_to_word": ("eml", "docx"),
}

for _src_img in ("png", "jpg", "webp", "tiff", "bmp"):
    for _tgt_img in ("pdf", "png", "jpg", "webp", "tiff", "bmp", "ico"):
        if _src_img != _tgt_img:
            _OPERATION_SPECS[f"{_src_img}_to_{_tgt_img}"] = (_src_img, _tgt_img)


def type_label(io_type: str) -> str:
    """Return a concise Portuguese label for a pipeline input/output type."""
    normalized = {
        "word_doc": "Word (.docx/.doc)",
        "powerpoint_doc": "PowerPoint (.pptx/.ppt)",
        "excel_doc": "Excel (.xlsx/.xls)",
    }.get(io_type)
    if normalized:
        return normalized
    return TYPE_LABELS.get(io_type, io_type.upper())


def step_input_type(op_id: str) -> str:
    return _OPERATION_SPECS[op_id][0]


def step_output_type(op_id: str, values: dict[str, str] | None = None) -> str:
    mode = _OPERATION_SPECS[op_id][1]
    vals = values or {}
    if mode == "table_fmt":
        fmt = (vals.get("format") or "xlsx").strip().lower()
        return "folder(csv)" if fmt == "csv" else fmt
    if mode == "image_fmt":
        fmt = (vals.get("format") or "png").strip().lower()
        return f"folder({fmt})"
    if mode == "ref_fmt":
        return (vals.get("format") or "bib").strip().lower()
    return mode


def is_io_compatible(output_type: str, next_input_type: str) -> bool:
    """Return True when ``output_type`` can feed ``next_input_type``."""
    if output_type == next_input_type:
        return True
    if output_type == "docx" and next_input_type in ("word_doc", "docx_multi"):
        return True
    if output_type == "folder(docx)" and next_input_type in ("docx_multi", "docx"):
        return True
    if output_type == "pptx" and next_input_type in ("powerpoint_doc", "pptx_multi"):
        return True
    if output_type == "folder(pptx)" and next_input_type in ("pptx_multi", "pptx"):
        return True
    if output_type == "xlsx" and next_input_type in ("excel_doc", "xlsx_multi"):
        return True
    if output_type == "folder(xlsx)" and next_input_type in ("xlsx_multi", "xlsx"):
        return True
    if output_type == "folder(csv)" and next_input_type == "csv":
        return True
    if output_type in ("txt", "md", "html") and next_input_type == "ref_source":
        return True
    if output_type == "pdf" and next_input_type == "pdf_multi":
        return True
    if output_type == "folder(pdf)" and next_input_type in ("pdf_multi", "pdf"):
        return True
    if output_type == "image" and next_input_type == "image_multi":
        return True
    if output_type in ("png", "jpg", "webp", "tiff", "bmp", "ico") and next_input_type in ("image", "image_multi"):
        return True
    if output_type.startswith("folder(") and output_type[7:-1] in ("png", "jpg", "webp", "tiff", "bmp", "ico"):
        return next_input_type == "image_multi"
    return False


def _category_map() -> dict[str, tuple[str, str]]:
    """Map operation id -> (category_id, category_label) in catalog order."""
    mapping: dict[str, tuple[str, str]] = {}

    def walk(group, cat_id: str, cat_label: str) -> None:
        for op_id in group.operations:
            mapping.setdefault(op_id, (cat_id, cat_label))
        for child in group.groups:
            walk(child, cat_id, cat_label)

    for cat in CATEGORIES:
        for grp in cat.groups:
            walk(grp, cat.id, cat.label)
    return mapping


def get_pipeline_catalog() -> dict:
    """Serialize all operations and category filters for the interactive Pipeline UI."""
    lang = str(app_settings.load().get("language") or "pt-BR")
    cat_of = _category_map()
    categories = [
        {"id": cat.id, "label": i18n.tr_category_or_group(cat.label, lang), "color": cat.color}
        for cat in CATEGORIES
    ]
    items: list[dict] = []
    seen: set[str] = set()

    def add_op(op_id: str) -> None:
        if op_id in seen or op_id not in OPERATIONS:
            return
        seen.add(op_id)
        op = OPERATIONS[op_id]
        in_type, out_mode = _OPERATION_SPECS[op_id]
        cat_id, cat_label = cat_of.get(op_id, ("multi", "Geral"))
        fields = form_fields(op, [])
        if lang != "pt-BR":
            for fld in fields:
                fld["label"] = i18n.tr_field(fld["label"], lang)
                if fld.get("help"):
                    fld["help"] = i18n.tr_help(fld["help"], lang)
        items.append({
            "id": op.id,
            "label": i18n.tr_operation(op.label, lang),
            "icon": op.icon,
            "color": op.color,
            "badge": op.badge,
            "category_id": cat_id,
            "category_label": i18n.tr_category_or_group(cat_label, lang),
            "input_type": in_type,
            "input_label": i18n.tr_pipeline_type(type_label(in_type), lang),
            "output_mode": out_mode,
            "output_type": step_output_type(op_id),
            "output_label": i18n.tr_pipeline_type(type_label(step_output_type(op_id)), lang),
            "multiple": op.pick.multiple,
            "interactive": op_id in INTERACTIVE_OPS,
            "file_types": list(op.pick.file_types),
            "fields": fields,
        })

    def walk_group(group) -> None:
        for op_id in group.operations:
            add_op(op_id)
        for child in group.groups:
            walk_group(child)

    for cat in CATEGORIES:
        for grp in cat.groups:
            walk_group(grp)
    for op_id in OPERATIONS:
        add_op(op_id)

    return {"categories": categories, "operations": items}


def validate_pipeline(steps: list[dict], input_paths: list[str] | None = None) -> dict:
    """Validate step sequence, type transitions, and input compatibility."""
    if not steps:
        return {
            "valid": False,
            "issues": [{"step_index": 0, "message": "Adicione ao menos uma etapa ao pipeline."}],
            "transitions": [],
            "final_output_type": "",
        }

    issues: list[dict] = []
    transitions: list[dict] = []

    first_id = steps[0].get("op_id", "")
    if first_id not in OPERATIONS:
        issues.append({"step_index": 0, "message": f"Operação desconhecida: {first_id}"})
    else:
        first_in = step_input_type(first_id)
        if input_paths is not None:
            if not input_paths:
                issues.append({"step_index": 0, "message": "Selecione o(s) arquivo(s) de entrada."})
            else:
                if first_in in ("pdf_pair", "xlsx_pair") and len(input_paths) != 2:
                    label = "Comparar PDFs" if first_in == "pdf_pair" else "Comparar planilhas"
                    expected = "2 arquivos PDF" if first_in == "pdf_pair" else "2 planilhas Excel"
                    issues.append({"step_index": 0, "message": f"{label} requer exatamente {expected}."})
                allowed_exts = _EXTENSIONS_FOR_INPUT.get(first_in, ())
                if allowed_exts:
                    for raw_path in input_paths:
                        ext = Path(raw_path).suffix.lower()
                        if ext not in allowed_exts:
                            issues.append({
                                "step_index": 0,
                                "message": f"Arquivo incompatível ({Path(raw_path).name}): esperado {type_label(first_in)}.",
                            })
                            break

    prev_out: str | None = None
    for idx, step in enumerate(steps):
        op_id = step.get("op_id", "")
        if op_id not in OPERATIONS:
            issues.append({"step_index": idx, "message": f"Operação desconhecida na etapa {idx + 1}: {op_id}"})
            prev_out = None
            continue
        in_type = step_input_type(op_id)
        out_type = step_output_type(op_id, step.get("values"))
        if idx > 0 and prev_out is not None:
            compatible = is_io_compatible(prev_out, in_type)
            msg = "" if compatible else f"Saída ({type_label(prev_out)}) incompatível com '{OPERATIONS[op_id].label}' (requer {type_label(in_type)})."
            transitions.append({
                "from_index": idx - 1,
                "to_index": idx,
                "from_type": prev_out,
                "from_label": type_label(prev_out),
                "to_type": in_type,
                "to_label": type_label(in_type),
                "compatible": compatible,
                "message": msg,
            })
            if not compatible:
                issues.append({"step_index": idx, "message": msg})
        prev_out = out_type

    return {
        "valid": not issues,
        "issues": issues,
        "transitions": transitions,
        "final_output_type": prev_out or "",
    }


def _preflight_step_values(steps: list[dict]) -> None:
    """Validate obvious per-step parameters before executing the pipeline."""
    for idx, step in enumerate(steps, start=1):
        op_id = step["op_id"]
        values = step.get("values") or {}
        if op_id == "protect":
            if not values.get("password"):
                raise ValueError(f"Etapa {idx} (Proteger com senha): informe a senha.")
            if values.get("password") != values.get("confirm"):
                raise ValueError(f"Etapa {idx} (Proteger com senha): as senhas não coincidem.")
        elif op_id == "unlock" and not values.get("password"):
            raise ValueError(f"Etapa {idx} (Desbloquear PDF): informe a senha do PDF.")
        elif op_id == "watermark":
            img_raw = (values.get("image_path") or "").strip()
            if not img_raw and not (values.get("text") or "").strip():
                raise ValueError(f"Etapa {idx} (Marca d'água): informe o texto ou escolha uma imagem PNG.")
        elif op_id in ("word_replace", "powerpoint_replace") and not (values.get("find") or ""):
            raise ValueError(f"Etapa {idx} (Substituir texto): informe o texto a procurar.")


def _resolved_step_values(
    op,
    raw_values: dict,
    stem: str,
    *,
    is_final: bool,
    step_num: int,
    final_output_name: str,
) -> dict:
    defaults = {field["key"]: field["value"].replace("{stem}", stem) for field in form_fields(op, [Path(f"{stem}.pdf")])}
    merged = {**defaults, **{k: v for k, v in raw_values.items() if v is not None}}
    for field in op.fields:
        if field.kind in ("name", "folder"):
            if not is_final:
                default_val = field.default.replace("{stem}", f"etapa_{step_num}")
                suffix = Path(default_val).suffix
                merged[field.key] = f"etapa_{step_num}{suffix}"
            else:
                custom = final_output_name.strip()
                if custom:
                    merged[field.key] = custom
                elif not str(merged.get(field.key, "")).strip():
                    merged[field.key] = defaults.get(field.key, stem)
    return merged


def _unpack_output_paths(result_path: Path, step_num: int, label: str) -> list[Path]:
    if result_path.is_dir():
        items = sorted(p for p in result_path.iterdir() if p.is_file())
        if not items:
            raise ValueError(f"Etapa {step_num} ({label}) não gerou arquivos para a próxima etapa.")
        return items
    return [result_path]


class PipelineStepError(RuntimeError):
    """Structured error raised when a pipeline step fails on a specific file."""

    def __init__(
        self,
        message: str,
        *,
        step_index: int = 0,
        op_id: str = "",
        op_label: str = "",
        failed_file: str = "",
        remaining_files: int = 0,
        original_error: Exception | None = None,
    ) -> None:
        super().__init__(message)
        self.step_index = step_index
        self.op_id = op_id
        self.op_label = op_label
        self.failed_file = failed_file
        self.remaining_files = remaining_files
        self.original_error = original_error


def execute_pipeline(
    input_paths: list[str],
    steps: list[dict],
    output_name: str = "",
    progress_callback: Callable[[str, int | None], None] | None = None,
    *,
    final_output: bool = True,
    temp_dir: Path | None = None,
    file_progress_callback: Callable[[int, int, str], None] | None = None,
    out_paths: list[Path] | None = None,
) -> Path:
    """Execute each pipeline step sequentially, adapting to 1→1, 1→N, N→1 and N→N flows.

    - Multi-input operations (``op.pick.multiple``) receive all current files together
      (e.g. ``merge`` turns N PDFs into 1 PDF; ``image_compress`` compresses N images).
    - Single-input operations running over multiple files process each file in batch,
      reporting per-file progress; intermediate files stay in ``temp_dir`` and final batch
      results are grouped into a single subfolder in Downloads.
    """
    check = validate_pipeline(steps, input_paths)
    if not check["valid"]:
        raise ValueError(check["issues"][0]["message"])

    current_paths = [Path(p) for p in input_paths]
    for path in current_paths:
        if not path.exists():
            raise FileNotFoundError(f"Arquivo de entrada não encontrado: {path}")

    _preflight_step_values(steps)

    total_steps = len(steps)

    def _emit_files(done: int, total: int, label: str) -> None:
        if file_progress_callback is not None:
            file_progress_callback(done, total, label)

    def _run_in_dir(work_dir: Path) -> Path:
        nonlocal current_paths
        result_path = current_paths[0]
        for idx, step in enumerate(steps):
            op = OPERATIONS[step["op_id"]]
            is_last_in_run = idx == total_steps - 1
            save_to_downloads = final_output and is_last_in_run
            raw_values = dict(step.get("values") or {})
            count = len(current_paths)
            step_base_pct = (idx / total_steps) * 100
            step_span_pct = 100 / total_steps

            if op.pick.multiple or count == 1:
                # Fan-in (N -> 1), multi-image (N -> N), or single file (1 -> 1 / 1 -> N)
                files_label = (
                    f"Etapa {idx + 1}/{total_steps}: {count} {'arquivo' if count == 1 else 'arquivos'} em lote"
                )
                _emit_files(0, count, files_label)
                if progress_callback is not None:
                    progress_callback(
                        f"Etapa {idx + 1}/{total_steps}: {op.label} ({count} {'arq.' if count == 1 else 'arqs.'})…",
                        round(step_base_pct),
                    )
                step_values = _resolved_step_values(
                    op,
                    raw_values,
                    current_paths[0].stem,
                    is_final=save_to_downloads,
                    step_num=idx + 1,
                    final_output_name=output_name if save_to_downloads else "",
                )
                if save_to_downloads:
                    try:
                        if op.id in ("excel_merge", "word_merge", "powerpoint_merge") and len(current_paths) == 1:
                            target_name = Path(step_values["name"]).name if str(step_values.get("name") or "").strip() else current_paths[0].name
                            expected_exts = {
                                "excel_merge": (".xlsx", ".xlsm"),
                                "word_merge": (".docx",),
                                "powerpoint_merge": (".pptx",),
                            }[op.id]
                            if not target_name.lower().endswith(expected_exts):
                                target_name += current_paths[0].suffix or expected_exts[0]
                            from downloads import output_file as _dl_output_file
                            with _dl_output_file(target_name) as (out_dest, handle):
                                handle.write(current_paths[0].read_bytes())
                            result_path = out_dest
                        else:
                            result_path = op.run(current_paths, step_values)
                    except Exception as exc:
                        raise PipelineStepError(
                            str(exc) or type(exc).__name__,
                            step_index=idx,
                            op_id=op.id,
                            op_label=op.label,
                            failed_file=str(current_paths[0]) if len(current_paths) == 1 else "",
                            remaining_files=0,
                            original_error=exc,
                        ) from exc
                    out_desc = "1 arquivo gerado" if not result_path.is_dir() else f"{len(list(result_path.iterdir()))} arquivos gerados"
                    _emit_files(count, count, f"{count}/{count} processados • {out_desc}")
                else:
                    step_dir = work_dir / f"seg_{uuid4().hex[:6]}_step_{idx + 1}"
                    step_dir.mkdir(parents=True, exist_ok=True)
                    try:
                        if op.id in ("excel_merge", "word_merge", "powerpoint_merge") and len(current_paths) == 1:
                            copied = step_dir / current_paths[0].name
                            shutil.copy2(current_paths[0], copied)
                            result_path = copied
                        else:
                            with temporary_output_dir(step_dir):
                                result_path = op.run(current_paths, step_values)
                    except Exception as exc:
                        raise PipelineStepError(
                            str(exc) or type(exc).__name__,
                            step_index=idx,
                            op_id=op.id,
                            op_label=op.label,
                            failed_file=str(current_paths[0]) if len(current_paths) == 1 else "",
                            remaining_files=0,
                            original_error=exc,
                        ) from exc
                    next_paths = _unpack_output_paths(result_path, idx + 1, op.label)
                    out_n = len(next_paths)
                    _emit_files(
                        count,
                        count,
                        f"{count} {'arquivo' if count == 1 else 'arquivos'} → {out_n} {'arquivo' if out_n == 1 else 'arquivos'}",
                    )
                    current_paths = next_paths
            else:
                # Single-input operation over multiple files (N -> N or N -> M batch)
                per_file = step.get("per_file_values")
                if save_to_downloads:
                    folder_base = Path(output_name.strip()).stem if output_name.strip() else f"{op.id}_lote"
                    batch_dir = output_directory(safe_output_name(folder_base or f"{op.id}_lote"))
                    succeeded = 0
                    with temporary_output_dir(batch_dir):
                        for f_idx, src in enumerate(current_paths, start=1):
                            pct = round(step_base_pct + ((f_idx - 1) / count) * step_span_pct)
                            _emit_files(f_idx - 1, count, f"Arquivo {f_idx} de {count}")
                            if progress_callback is not None:
                                progress_callback(
                                    f"Etapa {idx + 1}/{total_steps} ({f_idx}/{count}): {src.name}…",
                                    pct,
                                )
                            file_raw = (
                                dict(per_file[f_idx - 1])
                                if isinstance(per_file, list)
                                and (f_idx - 1) < len(per_file)
                                and isinstance(per_file[f_idx - 1], dict)
                                else raw_values
                            )
                            item_values = _resolved_step_values(
                                op,
                                file_raw,
                                src.stem,
                                is_final=True,
                                step_num=idx + 1,
                                final_output_name="",
                            )
                            try:
                                op.run([src], item_values)
                            except Exception as exc:
                                raise PipelineStepError(
                                    str(exc) or type(exc).__name__,
                                    step_index=idx,
                                    op_id=op.id,
                                    op_label=op.label,
                                    failed_file=str(src),
                                    remaining_files=max(0, count - 1),
                                    original_error=exc,
                                ) from exc
                            succeeded += 1
                    result_path = batch_dir
                    _emit_files(succeeded, count, f"{succeeded} de {count} arquivos processados")
                else:
                    step_dir = work_dir / f"seg_{uuid4().hex[:6]}_step_{idx + 1}"
                    step_dir.mkdir(parents=True, exist_ok=True)
                    next_paths: list[Path] = []
                    with temporary_output_dir(step_dir):
                        for f_idx, src in enumerate(current_paths, start=1):
                            pct = round(step_base_pct + ((f_idx - 1) / count) * step_span_pct)
                            _emit_files(f_idx - 1, count, f"Arquivo {f_idx} de {count}")
                            if progress_callback is not None:
                                progress_callback(
                                    f"Etapa {idx + 1}/{total_steps} ({f_idx}/{count}): {src.name}…",
                                    pct,
                                )
                            item_dir = step_dir / f"item_{f_idx}"
                            item_dir.mkdir(parents=True, exist_ok=True)
                            file_raw = (
                                dict(per_file[f_idx - 1])
                                if isinstance(per_file, list)
                                and (f_idx - 1) < len(per_file)
                                and isinstance(per_file[f_idx - 1], dict)
                                else raw_values
                            )
                            item_values = _resolved_step_values(
                                op,
                                file_raw,
                                src.stem,
                                is_final=False,
                                step_num=idx + 1,
                                final_output_name="",
                            )
                            try:
                                with temporary_output_dir(item_dir):
                                    out_item = op.run([src], item_values)
                            except Exception as exc:
                                raise PipelineStepError(
                                    str(exc) or type(exc).__name__,
                                    step_index=idx,
                                    op_id=op.id,
                                    op_label=op.label,
                                    failed_file=str(src),
                                    remaining_files=max(0, count - 1),
                                    original_error=exc,
                                ) from exc
                            next_paths.extend(_unpack_output_paths(out_item, idx + 1, op.label))
                    _emit_files(
                        count,
                        count,
                        f"{count} {'arquivo' if count == 1 else 'arquivos'} → {len(next_paths)} {'arquivo' if len(next_paths) == 1 else 'arquivos'}",
                    )
                    result_path = next_paths[0] if len(next_paths) == 1 else step_dir
                    current_paths = next_paths

        if out_paths is not None:
            out_paths.clear()
            out_paths.extend(current_paths)
        if progress_callback is not None:
            progress_callback("Etapa concluída — aguardando interação…" if not final_output else "Pipeline concluído!", 100)
        return result_path

    if temp_dir is not None:
        temp_dir.mkdir(parents=True, exist_ok=True)
        return _run_in_dir(temp_dir)
    with tempfile.TemporaryDirectory(prefix="easyfiles_pipe_") as temp_root:
        return _run_in_dir(Path(temp_root))


def pipelines_path() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home())
    return base / "EasyFiles" / "pipelines.json"


def _normalize_saved_pipeline(raw: dict) -> dict | None:
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or "").strip()
    steps = raw.get("steps")
    if not name or not isinstance(steps, list) or not steps:
        return None
    clean_steps = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        op_id = str(step.get("op_id") or "")
        if op_id not in OPERATIONS:
            return None
        vals = step.get("values")
        clean_steps.append({
            "op_id": op_id,
            "values": dict(vals) if isinstance(vals, dict) else {},
        })
    if not clean_steps:
        return None
    icon = str(raw.get("icon") or "pipe")
    if icon not in PIPELINE_ICONS:
        icon = "pipe"
    final_op = OPERATIONS[clean_steps[-1]["op_id"]]
    color = str(raw.get("color") or final_op.color or "multi")
    return {
        "id": str(raw.get("id") or uuid4().hex[:12]),
        "name": name,
        "icon": icon,
        "color": color,
        "steps": clean_steps,
        "output_name": str(raw.get("output_name") or ""),
        "updated_at": str(raw.get("updated_at") or ""),
    }


def _write_saved_pipelines(items: list[dict]) -> None:
    path = pipelines_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def list_saved_pipelines() -> list[dict]:
    """Load saved user pipelines from %APPDATA%\\EasyFiles\\pipelines.json."""
    try:
        raw = json.loads(pipelines_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict] = []
    for entry in raw:
        normalized = _normalize_saved_pipeline(entry)
        if normalized is not None:
            items.append(normalized)
    return items


def save_pipeline_record(payload: dict) -> dict:
    """Create or update a saved pipeline in %APPDATA%\\EasyFiles\\pipelines.json."""
    if not isinstance(payload, dict):
        raise ValueError("Dados inválidos para salvar pipeline.")
    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("Informe um nome para o pipeline.")
    steps = payload.get("steps") or []
    check = validate_pipeline(steps)
    if not check["valid"]:
        raise ValueError(check["issues"][0]["message"])

    record_id = str(payload.get("id") or "").strip() or uuid4().hex[:12]
    icon = str(payload.get("icon") or "pipe")
    if icon not in PIPELINE_ICONS:
        icon = "pipe"
    clean_steps = [
        {"op_id": s["op_id"], "values": dict(s.get("values") or {})}
        for s in steps
    ]
    final_op = OPERATIONS[clean_steps[-1]["op_id"]]
    record = {
        "id": record_id,
        "name": name,
        "icon": icon,
        "color": str(payload.get("color") or final_op.color or "multi"),
        "steps": clean_steps,
        "output_name": str(payload.get("output_name") or "").strip(),
        "updated_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }

    items = list_saved_pipelines()
    for entry in items:
        if entry["id"] != record_id and entry["name"].strip() == name and entry["icon"] == icon:
            raise ValueError(
                f'Já existe um pipeline com o nome "{name}" e esse mesmo ícone. '
                "Altere o nome ou escolha outro ícone."
            )
    updated = [entry for entry in items if entry["id"] != record_id]
    updated.insert(0, record)
    _write_saved_pipelines(updated)
    return record


def delete_pipeline_record(pipeline_id: str) -> list[dict]:
    """Remove a saved pipeline by ID and return the remaining pipelines."""
    target = str(pipeline_id or "").strip()
    items = [entry for entry in list_saved_pipelines() if entry["id"] != target]
    _write_saved_pipelines(items)
    return items
