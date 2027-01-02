"""Conversions between file types (images, PDF, Word, PowerPoint, Excel, HTML, Markdown)."""

import base64
import codecs
import csv
import html as html_lib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, time
from pathlib import Path
from urllib.parse import quote, unquote

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_directory, output_file, output_name, temporary_output_dir, with_extension
from extraction import _encode as encode_image, extract_pdf_page_tables, save_tables
import portable_libreoffice

BULLETS = ("•", "▪", "●", "◦", "·")



_CONVERT_DIR = str(Path(__file__).resolve().parent)
if _CONVERT_DIR not in sys.path:
    sys.path.insert(0, _CONVERT_DIR)

# --- Re-exported cohesive submodules (Phase 1 refactor) ---
from image_ops import (  # noqa: E402,F401
    _IMAGE_ASPECT_RATIOS,
    _IMAGE_ASPECT_VALUES,
    _IMAGE_TARGETS,
    _IMAGE_TRANSFORM_MAP,
    _IMAGE_TRANSFORMS,
    _apply_image_geometry,
    _center_crop_box_for_ratio,
    _encode_image_quality,
    _image_output_ext,
    _parse_bool_flag,
    _parse_crop_box_spec,
    _parse_margins_pct,
    _parse_optional_dim,
    _save_image_batch,
    convert_image,
    image_compress,
    image_crop,
    image_resize,
    image_rotate,
    image_strip_metadata,
    images_to_pdf,
)
from formatters import (  # noqa: E402,F401
    _FMT_MD_FENCE_RE,
    _FMT_MD_HEADING_RE,
    _FMT_MD_TABLE_SEP_RE,
    _FMT_MD_UL_RE,
    _HTML_COMMENT_WS_RE,
    _HTML_RAW_PRESERVE_TAGS,
    _HTML_VOID_TAGS,
    _MD_TABLE_CELL_SPLIT_RE,
    _MULTI_BLANK_LINE_RE,
    _XML_ENTITY_DECL_RE,
    _detect_csv_delimiter,
    _format_html_attrs,
    _format_md_table_block,
    _read_text_file,
    _resolve_text_encoding,
    _split_md_table_row,
    _strip_xml_ws,
    format_csv,
    format_html,
    format_json,
    format_markdown,
    format_txt,
    format_xml,
)
from previews import (  # noqa: E402,F401
    _EXCEL_PREVIEW_READONLY_BYTES,
    _excel_cell_value,
    _highlight_html_line,
    _highlight_html_tag,
    _highlight_md_inline,
    _read_generic_text_file,
    _render_csv_table_html,
    _render_markdown_code_html,
    _render_numbered_text_html,
    _wrap_code_sheet_html,
    render_excel_preview,
    render_markdown_preview,
    render_text_preview,
)
from pdf_docx_polish import (  # noqa: E402,F401
    _WS_RUN_RE,
    _append_inline_blank_after_label,
    _cell_clear_top_border,
    _cell_has_visible_top_border,
    _cell_set_top_border,
    _enhance_pdf_docx,
    _extract_pdf_horizontal_lines,
    _extract_pdf_page_svg,
    _is_dashed_spec,
    _keep_word_spaces,
    _line_matches_blank_after,
    _make_compact_rule_paragraph,
    _norm_match_text,
    _rgb_to_hex,
    _set_paragraph_border,
    pdf_to_word,
)


def pdf_to_png(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "png")


def pdf_to_jpg(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "jpg")


def pdf_to_webp(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "webp")


def pdf_to_tiff(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "tiff")


def pdf_to_bmp(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "bmp")


def pdf_to_ico(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "ico")


def _pdf_to_images(source: Path, folder_name: str, extension: str) -> Path:
    import pymupdf

    fmt = extension.strip().lower().lstrip(".")
    fmt = {"jpeg": "jpg", "tif": "tiff"}.get(fmt, fmt)
    if fmt not in ("png", "jpg", "webp", "tiff", "bmp", "ico"):
        raise ValueError(f"formato de imagem inválido: {extension}")
    output_name(folder_name)
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        with pymupdf.open(source) as document:
            if not document.page_count:
                raise ValueError("o PDF não contém páginas")
            for index, page in enumerate(document, start=1):
                target = temp_dir / f"pagina_{index:03}.{fmt}"
                pixmap = page.get_pixmap(dpi=150, alpha=False)
                if fmt in ("png", "jpg"):
                    pixmap.save(str(target))
                else:
                    with Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples) as img:
                        target.write_bytes(encode_image(img, fmt))
        destination = output_directory(folder_name)
        for image in temp_dir.iterdir():
            shutil.copyfile(image, destination / image.name)
    return destination


PDF_HTML_MODES = ("Layout fiel", "Texto corrido")






_HTML_TAG_STRIP_RE = re.compile(r"<[^>]+>")


def pdf_to_html(source: Path, name: str, mode: str = "Layout fiel") -> Path:
    """Convert a PDF file into a standalone HTML5 page (fixed visual layout or reflowable text)."""
    import pymupdf

    if mode not in PDF_HTML_MODES:
        raise ValueError(f"modo inválido: {mode}")

    if mode == "Texto corrido":
        with tempfile.TemporaryDirectory(prefix="easyfiles_pdf_html_") as temp:
            temp_dir = Path(temp)
            with temporary_output_dir(temp_dir):
                md_path = pdf_to_markdown(source, f"{source.stem}.md")
            md_text = _read_text_file(md_path)
            if not md_text.strip():
                raise ValueError("o PDF não contém texto para converter em HTML")
            html_text = _markdown_to_html_string(md_text, title=source.stem)
            html_text = _inline_local_images(html_text, md_path.parent)
    else:
        sections: list[str] = []
        has_content = False
        with pymupdf.open(source) as document:
            if not document.page_count:
                raise ValueError("o PDF não contém páginas")
            for idx, page in enumerate(document, start=1):
                rect = page.rect
                page_html = page.get_text("html") or ""
                vec_svg = _extract_pdf_page_svg(page)
                if not has_content and ("<img" in page_html or vec_svg or _HTML_TAG_STRIP_RE.sub("", page_html).strip()):
                    has_content = True
                w_pt = max(1.0, float(rect.width))
                h_pt = max(1.0, float(rect.height))
                sections.append(
                    f'<section class="ef-pdf-page" data-page="{idx}" '
                    f'style="width:{w_pt:.2f}pt;min-height:{h_pt:.2f}pt;">\n{vec_svg}\n{page_html}\n</section>'
                )
        if not has_content:
            raise ValueError(
                "o PDF não contém texto ou imagens (use PDF > Otimizar > OCR PDF antes, se for digitalizado)"
            )
        safe_title = html_lib.escape(source.stem)
        body = "\n".join(sections)
        html_text = (
            "<!doctype html>\n"
            '<html lang="pt-BR">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{safe_title}</title>\n"
            "<style>\n"
            "  * { box-sizing: border-box; }\n"
            "  body { margin: 0; padding: 24px 12px; background: #1e1f24; display: flex; flex-direction: column; align-items: center; gap: 20px; }\n"
            "  .ef-pdf-page { position: relative; background: #fff; color: #111; box-shadow: 0 8px 28px rgba(0,0,0,0.38); overflow: hidden; max-width: 100%; }\n"
            "  .ef-pdf-vec { position: absolute; left: 0; top: 0; width: 100%; height: 100%; z-index: 0; pointer-events: none; }\n"
            "  .ef-pdf-page > div { position: relative !important; z-index: 1; width: 100% !important; height: 100% !important; background: transparent !important; }\n"
            "  @media print { body { padding: 0; background: #fff; gap: 0; } .ef-pdf-page { box-shadow: none; page-break-after: always; } }\n"
            "</style>\n"
            f"</head>\n<body>\n{body}\n</body>\n</html>\n"
        )

    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(html_text.encode("utf-8"))
    return output


def _pdf_document_to_pptx(document, out_name: str, empty_error: str) -> Path:
    from pptx import Presentation
    from pptx.util import Emu

    if not document.page_count:
        raise ValueError(empty_error)
    presentation = Presentation()
    with tempfile.TemporaryDirectory() as temp:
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
    with output_file(with_extension(out_name, ".pptx")) as (output, file):
        presentation.save(file)
    return output


def pdf_to_powerpoint(source: Path, name: str) -> Path:
    """One slide per page, with the page as a picture (the text is not editable)."""
    import pymupdf

    with pymupdf.open(source) as document:
        return _pdf_document_to_pptx(document, name, "o PDF não contém páginas")


def _clean_md_cell(value: object) -> str:
    text = "" if value is None else str(value)
    lines = [" ".join(part.split()) for part in text.strip().splitlines()]
    return "<br>".join(line for line in lines if line).replace("|", r"\|")


def _markdown_table(rows: list[list[object]]) -> str:
    clean_rows = [
        [_clean_md_cell(cell) for cell in row]
        for row in rows
        if any(str(cell or "").strip() for cell in row)
    ]
    if not clean_rows:
        return ""
    col_count = max(len(row) for row in clean_rows)
    normalized = [row + [""] * (col_count - len(row)) for row in clean_rows]
    header = "| " + " | ".join(normalized[0]) + " |"
    separator = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body = ["| " + " | ".join(row) + " |" for row in normalized[1:]]
    return "\n".join([header, separator, *body])


def _write_markdown_document(name: str, items: list[tuple[str, object]]) -> Path:
    name = with_extension(name, ".md")
    has_images = any(kind == "img" for kind, _ in items)
    with output_file(name) as (output, file):
        assets_dir = output_directory(f"{output.stem}_imagens") if has_images else None
        rendered: list[str] = []
        image_index = 0
        for kind, payload in items:
            if kind == "md":
                text = str(payload).strip()
                if text:
                    rendered.append(text)
            elif kind == "img" and assets_dir is not None:
                image_index += 1
                filename = f"imagem_{image_index:03d}.png"
                target = assets_dir / filename
                payload.save(str(target), format="PNG")
                payload.close()
                rel = quote(f"{assets_dir.name}/{filename}")
                rendered.append(f"![Imagem {image_index}]({rel})")
        file.write("\n\n".join(rendered).encode("utf-8"))
    return output


def _inside_any_table(bbox: tuple[float, float, float, float], table_rects: list, pymupdf) -> bool:
    rect = pymupdf.Rect(bbox)
    area = max(rect.get_area(), 1e-6)
    center = pymupdf.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
    for t_rect in table_rects:
        if t_rect.contains(center):
            return True
        inter = rect & t_rect
        if not inter.is_empty and (inter.get_area() / area) >= 0.5:
            return True
    return False


def _extract_pdf_pil_image(document, info: dict, inline_blocks: list[dict], pymupdf) -> Image.Image | None:
    xref = int(info.get("xref") or 0)
    if xref > 0:
        try:
            smask = int(info.get("smask") or 0)
            pixmap = pymupdf.Pixmap(document, xref)
            if pixmap.colorspace is not None and pixmap.colorspace.n > 3:
                pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
            if smask:
                try:
                    pixmap = pymupdf.Pixmap(pixmap, pymupdf.Pixmap(document, smask))
                except (RuntimeError, ValueError):
                    pass
            mode = {1: "L", 2: "LA", 3: "RGB", 4: "RGBA"}.get(pixmap.n)
            if mode:
                return Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)
        except (RuntimeError, ValueError, KeyError):
            pass

    target = pymupdf.Rect(info["bbox"])
    for block in inline_blocks:
        raw = block.get("image")
        if not raw:
            continue
        b_rect = pymupdf.Rect(block["bbox"])
        if not (b_rect & target).is_empty:
            with Image.open(io.BytesIO(raw)) as img:
                return img.convert("RGBA" if "A" in img.getbands() else "RGB")
    return None




def _inject_md_blanks(line: dict, blanks: list[dict]) -> str:
    text = "".join(span["text"] for span in line["spans"]).strip()
    if not text or not blanks:
        return text
    matches = [b for b in blanks if _line_matches_blank_after(line["bbox"], b)]
    if not matches:
        return text
    best = min(matches, key=lambda b: abs(b["x0"] - float(line["bbox"][2])))
    n_chars = max(6, min(48, int(round(best["width"] / 5.2))))
    return f"{text} {'_' * n_chars}"


def pdf_to_markdown(source: Path, name: str) -> Path:
    """Convert PDF text (headings, bold, bullets), divider lines, blanks, tables and images into Markdown."""
    import pymupdf

    sizes: Counter = Counter()
    pages_entries: list[list[tuple[float, float, str, object]]] = []
    with pymupdf.open(source) as document:
        for page in document:
            page_w = float(page.rect.width)
            entries: list[tuple[float, float, str, object]] = []
            table_rects = []
            for bbox, rows in extract_pdf_page_tables(page, pymupdf):
                table_md = _markdown_table(rows)
                if table_md:
                    table_rects.append(pymupdf.Rect(bbox))
                    entries.append((float(bbox[1]), float(bbox[0]), "md", table_md))

            raw_blocks = page.get_text("dict")["blocks"]
            inline_image_blocks = [block for block in raw_blocks if block["type"] == 1]

            text_lines_bboxes: list[tuple[float, float, float, float]] = []
            for block in raw_blocks:
                if block["type"] != 0 or _inside_any_table(block["bbox"], table_rects, pymupdf):
                    continue
                for line in block["lines"]:
                    if "".join(s["text"] for s in line["spans"]).strip():
                        text_lines_bboxes.append(tuple(float(v) for v in line["bbox"]))

            h_lines = _extract_pdf_horizontal_lines(page)
            blank_lines: list[dict] = []
            for seg in h_lines:
                mid_rect = (seg["x0"], seg["y"] - 1.0, seg["x1"], seg["y"] + 1.0)
                if _inside_any_table(mid_rect, table_rects, pymupdf):
                    continue
                if any(_line_matches_blank_after(lb, seg) for lb in text_lines_bboxes):
                    blank_lines.append(seg)
                elif seg["width"] >= 0.52 * page_w:
                    entries.append((seg["y"], seg["x0"], "md", "---"))

            for block in raw_blocks:
                if block["type"] != 0:
                    continue
                if _inside_any_table(block["bbox"], table_rects, pymupdf):
                    continue
                lines = [line for line in block["lines"] if "".join(s["text"] for s in line["spans"]).strip()]
                if not lines:
                    continue
                for line in lines:
                    for span in line["spans"]:
                        text = span["text"].strip()
                        if text:
                            sizes[round(span["size"])] += len(text)
                entries.append((float(block["bbox"][1]), float(block["bbox"][0]), "text", (lines, blank_lines)))

            for info in page.get_image_info(xrefs=True):
                if info.get("width", 0) < 8 or info.get("height", 0) < 8:
                    continue
                pil_img = _extract_pdf_pil_image(document, info, inline_image_blocks, pymupdf)
                if pil_img is not None:
                    bbox = info["bbox"]
                    entries.append((float(bbox[1]), float(bbox[0]), "img", pil_img))

            entries.sort(key=lambda item: (round(item[0], 1), round(item[1], 1)))
            pages_entries.append(entries)

    flat_entries = [entry for page_list in pages_entries for entry in page_list]
    if not flat_entries:
        raise ValueError(
            "o PDF não contém texto, tabelas ou imagens (use PDF > Otimizar > OCR PDF antes, se for digitalizado)"
        )

    body_size = max(1, sizes.most_common(1)[0][0]) if sizes else 12
    items: list[tuple[str, object]] = []
    # Merge same-row inline fill-in-the-blank fragments (e.g. "CPF: ____" + "Data nasc.: ____")
    merged_entries: list[tuple[float, float, str, object]] = []
    for entry in flat_entries:
        y, _x, kind, payload = entry
        if (
            kind == "text"
            and merged_entries
            and merged_entries[-1][2] == "text"
            and abs(y - merged_entries[-1][0]) <= 3.0
        ):
            prev_y, prev_x, _pk, (prev_lines, prev_blanks) = merged_entries[-1]
            cur_lines, _cur_blanks = payload
            merged_entries[-1] = (prev_y, prev_x, "text", (prev_lines + cur_lines, prev_blanks))
        else:
            merged_entries.append(entry)

    for _y, _x, kind, payload in merged_entries:
        if kind == "text":
            lines, blanks = payload
            md_piece = _markdown_block(lines, body_size, blanks=blanks)
            # Group consecutive bullet blocks into a single Markdown list
            if md_piece.startswith("- ") and items and items[-1][0] == "md" and str(items[-1][1]).startswith("- "):
                items[-1] = ("md", f"{items[-1][1]}\n{md_piece}")
            else:
                items.append(("md", md_piece))
        else:
            items.append((kind, payload))
    return _write_markdown_document(name, items)


def _docx_paragraph_images(container_p, document_part) -> list[Image.Image]:
    from docx.oxml.ns import qn

    images: list[Image.Image] = []
    rids: list[str] = []
    for blip in container_p.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed")) or blip.get(qn("r:link"))
        if rid:
            rids.append(rid)
    for imagedata in container_p.iter("{urn:schemas-microsoft-com:vml}imagedata"):
        rid = imagedata.get(qn("r:id"))
        if rid:
            rids.append(rid)
    for rid in rids:
        part = document_part.related_parts.get(rid)
        if part is None:
            continue
        try:
            with Image.open(io.BytesIO(part.blob)) as img:
                images.append(img.convert("RGBA" if "A" in img.getbands() else "RGB"))
        except OSError:
            continue
    return images


def _format_docx_run(text: str, bold: bool, italic: bool) -> str:
    if not text or not text.strip():
        return text
    lead_len = len(text) - len(text.lstrip())
    trail_len = len(text) - len(text.rstrip())
    core = text[lead_len : len(text) - trail_len if trail_len else None]
    marker = "***" if bold and italic else ("**" if bold else ("*" if italic else ""))
    return f"{text[:lead_len]}{marker}{core}{marker}{text[len(text) - trail_len:] if trail_len else ''}"


def _docx_paragraph_inline_md(paragraph) -> str:
    from docx.oxml.ns import qn
    from docx.text.run import Run

    parts: list[str] = []
    for child in paragraph._p:
        tag = child.tag
        if tag == qn("w:r"):
            run = Run(child, paragraph)
            parts.append(_format_docx_run(run.text, bool(run.bold), bool(run.italic)))
        elif tag == qn("w:hyperlink"):
            link_text = "".join(Run(r_el, paragraph).text for r_el in child.findall(qn("w:r")))
            rid = child.get(qn("r:id"))
            rel = paragraph.part.rels.get(rid) if rid else None
            url = getattr(rel, "target_ref", "") if rel else ""
            if link_text.strip() and url:
                parts.append(f"[{link_text.strip()}]({url})")
            elif link_text:
                parts.append(link_text)
    return "".join(parts).strip()


def _docx_heading_level(style_name: str) -> int:
    lowered = style_name.strip().casefold()
    if lowered == "title" or lowered == "título":
        return 1
    if lowered == "subtitle" or lowered == "subtítulo":
        return 2
    for prefix in ("heading ", "título "):
        if lowered.startswith(prefix):
            suffix = lowered[len(prefix):].strip().split()[0]
            if suffix.isdigit():
                return max(1, min(6, int(suffix)))
    return 0


def word_to_markdown(source: Path, name: str) -> Path:
    """Convert a Word (.docx) document (headings, lists, formatting, tables and images) to Markdown."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.table import Table

    if source.suffix.lower() != ".docx":
        raise ValueError("somente arquivos .docx são suportados (salve o .doc como .docx)")

    document = Document(source)
    items: list[tuple[str, object]] = []

    for element in document.iter_inner_content():
        if isinstance(element, Table):
            rows: list[list[str]] = []
            table_images: list[Image.Image] = []
            for row in element.rows:
                seen_cells: set = set()
                cells: list[str] = []
                for cell in row.cells:
                    if cell._tc in seen_cells:
                        cells.append("")
                    else:
                        seen_cells.add(cell._tc)
                        cells.append(cell.text)
                        table_images.extend(_docx_paragraph_images(cell._tc, document.part))
                rows.append(cells)
            table_md = _markdown_table(rows)
            if table_md:
                items.append(("md", table_md))
            for img in table_images:
                items.append(("img", img))
        else:
            style_name = element.style.name if element.style else ""
            text_md = _docx_paragraph_inline_md(element)
            if text_md:
                level = _docx_heading_level(style_name)
                is_list = (
                    "list" in style_name.casefold()
                    or "lista" in style_name.casefold()
                    or (element._p.pPr is not None and element._p.pPr.find(qn("w:numPr")) is not None)
                )
                if level:
                    plain = " ".join(element.text.split())
                    items.append(("md", f"{'#' * level} {plain}"))
                elif is_list:
                    prefix = "1. " if "number" in style_name.casefold() or "numer" in style_name.casefold() else "- "
                    items.append(("md", f"{prefix}{text_md}"))
                else:
                    items.append(("md", text_md))
            for img in _docx_paragraph_images(element._p, document.part):
                items.append(("img", img))

    if not items:
        raise ValueError("o documento Word não contém texto, tabelas ou imagens")
    return _write_markdown_document(name, items)


def _markdown_block(lines: list[dict], body_size: int, blanks: list[dict] | None = None) -> str:
    if blanks:
        text = " ".join(_inject_md_blanks(line, blanks) for line in lines)
    else:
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






_HTML_BASE_STYLE = "<style>body{font-family:sans-serif;font-size:10.5pt;line-height:1.45;color:#111;}</style>"
_HTML_SAFE_USER_CSS = (
    "img, svg { max-width: 100%; height: auto; }\n"
    "table { max-width: 100%; border-collapse: collapse; }\n"
    "th, td { word-wrap: break-word; vertical-align: top; }\n"
    "pre, code { white-space: pre-wrap; word-wrap: break-word; }\n"
)
_DIFF_PRINT_USER_CSS = (
    "body { font-family: sans-serif; font-size: 9pt; color: #111; }\n"
    "table.diff { width: 100%; border-collapse: collapse; font-family: monospace; font-size: 7.4pt; border: 1px solid #bbb; }\n"
    "table.diff th, table.diff td { padding: 2pt 4pt; border: 1px solid #e2e2e2; vertical-align: top; white-space: pre-wrap; word-wrap: break-word; }\n"
    ".diff_header { background-color: #e5e7eb; font-weight: bold; text-align: center; }\n"
    "td.diff_header { text-align: right; color: #555; font-weight: normal; }\n"
    ".diff_add { background-color: #bbf7d0; }\n"
    ".diff_chg { background-color: #fef08a; }\n"
    ".diff_sub { background-color: #fecaca; }\n"
)
_DIFF_LEGEND_HTML = (
    '<table class="diff" style="width:100%;margin-top:10pt;border-collapse:collapse;">'
    '<tr><td style="padding:4pt 6pt;">'
    '<b>Legenda:</b> <span class="diff_add"> Adicionado </span> '
    '<span class="diff_chg"> Alterado </span> '
    '<span class="diff_sub"> Removido </span>'
    "</td></tr></table></body>"
)


_HTML_ROW_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", flags=re.I | re.S)
_HTML_CELL_RE = re.compile(r"<t[dh]\b", flags=re.I)
_SCRIPT_TAG_RE = re.compile(r"<(script|noscript)\b[^>]*>.*?</\1>", flags=re.I | re.S)
_NOWRAP_ATTR_RE = re.compile(r"\snowrap(?:\s*=\s*(['\"]).*?\1|\s*=\s*\S+)?", flags=re.I)
_COLGROUP_TAG_RE = re.compile(r"<colgroup>.*?</colgroup>", flags=re.I | re.S)


def _has_wide_table(html_text: str) -> bool:
    for row in _HTML_ROW_RE.findall(html_text):
        if len(_HTML_CELL_RE.findall(row)) >= 7:
            return True
    return False


_DIFF_NEXT_RE = re.compile(r'<t[hd]\b[^>]*class="diff_next"[^>]*>.*?</t[hd]>', flags=re.I | re.S)
_TBODY_RE = re.compile(r"<tbody>.*?</tbody>", flags=re.S)
_DIFF_HEADER_TH_RE = re.compile(r'<th\b[^>]*colspan="2"[^>]*class="diff_header"', flags=re.I)
_DIFF_HEADER_TD_RE = re.compile(r'<td\b[^>]*class="diff_header"', flags=re.I)
_PLAIN_TD_RE = re.compile(r"<td(?=\s*>)", flags=re.I)
_DIFF_LEGEND_RE = re.compile(r'<table\b[^>]*summary="Legends"[^>]*>.*?</table>\s*</body>', flags=re.I | re.S)
_HEAD_OPEN_RE = re.compile(r"(<head\b[^>]*>)", flags=re.I)
_PAGE_LANDSCAPE_RE = re.compile(r"@page\b[^}]*\blandscape\b", flags=re.I)
_MULTI_BLANK_LINE_RE = re.compile(r"\n{3,}")


_IMG_SRC_ATTR_RE = re.compile(r'src="([^"]+)"')


def _prepare_html_for_pdf(html_text: str) -> tuple[str, str, bool]:
    cleaned = _SCRIPT_TAG_RE.sub("", html_text)
    cleaned = _NOWRAP_ATTR_RE.sub("", cleaned)

    is_diff = ('class="diff"' in cleaned or "table.diff" in cleaned) and "diff_header" in cleaned
    if is_diff:
        cleaned = _COLGROUP_TAG_RE.sub("", cleaned)
        cleaned = _DIFF_NEXT_RE.sub("", cleaned)
        cleaned = _TBODY_RE.sub(lambda m: m.group(0).replace("&nbsp;", " "), cleaned)
        cleaned = _DIFF_HEADER_TH_RE.sub('<th colspan="2" class="diff_header" width="50%"', cleaned)
        cleaned = _DIFF_HEADER_TD_RE.sub(lambda m: f'{m.group(0)} width="28"', cleaned)
        cleaned = _PLAIN_TD_RE.sub('<td width="46%"', cleaned)
        cleaned = _DIFF_LEGEND_RE.sub(_DIFF_LEGEND_HTML, cleaned)
        return cleaned, _DIFF_PRINT_USER_CSS, True

    if _HEAD_OPEN_RE.search(cleaned):
        cleaned = _HEAD_OPEN_RE.sub(rf"\1{_HTML_BASE_STYLE}", cleaned, count=1)
    else:
        cleaned = _HTML_BASE_STYLE + cleaned

    landscape = bool(_PAGE_LANDSCAPE_RE.search(cleaned)) or _has_wide_table(cleaned)
    return cleaned, _HTML_SAFE_USER_CSS, landscape


_CHROMIUM_OFFLINE_CSP = (
    "<meta http-equiv=\"Content-Security-Policy\" "
    "content=\"default-src 'none'; img-src data: file:; style-src 'unsafe-inline' data: file:; font-src data: file:;\">"
)


def _find_chromium_executable() -> Path | None:
    """Locate a locally installed Chromium-based browser (Edge or Chrome) for offline print-to-PDF."""
    for name in ("msedge", "chrome", "chromium", "brave"):
        found = shutil.which(name)
        if found:
            return Path(found)

    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pfx86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        Path(pfx86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pfx86) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pf) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _inject_offline_csp(html_text: str) -> str:
    cleaned = _SCRIPT_TAG_RE.sub("", html_text)
    if re.search(r"http-equiv\s*=\s*['\"]Content-Security-Policy['\"]", cleaned, re.IGNORECASE):
        return cleaned
    if _HEAD_OPEN_RE.search(cleaned):
        return _HEAD_OPEN_RE.sub(rf"\1{_CHROMIUM_OFFLINE_CSP}", cleaned, count=1)
    return f"<!doctype html><html><head><meta charset=\"utf-8\">{_CHROMIUM_OFFLINE_CSP}</head><body>{cleaned}</body></html>"


def _html_to_pdf_via_chromium(html_text: str, *, timeout: int = 30) -> bytes | None:
    """Render HTML to PDF bytes using local headless Edge/Chrome strictly offline.

    Returns ``None`` if no Chromium browser is available or if rendering fails/times out,
    so callers can fall back cleanly to ``_html_string_to_pdf_bytes``.
    """
    exe = _find_chromium_executable()
    if exe is None:
        return None

    safe_html = _inject_offline_csp(html_text)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    with tempfile.TemporaryDirectory(prefix="easyfiles_chromium_pdf_") as temp:
        td = Path(temp)
        html_path = td / "document.html"
        pdf_path = td / "output.pdf"
        profile_dir = td / "profile"
        html_path.write_text(safe_html, encoding="utf-8")

        cmd = [
            str(exe),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-sync",
            "--disable-extensions",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile_dir}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=creationflags,
            )
            if res.returncode == 0 and pdf_path.is_file() and pdf_path.stat().st_size > 0:
                return pdf_path.read_bytes()
        except (OSError, subprocess.SubprocessError):
            return None
    return None


def _html_string_to_pdf_bytes(html_text: str, archive_dir: Path | None = None) -> bytes:
    import pymupdf

    cleaned_html, user_css, landscape = _prepare_html_for_pdf(html_text)
    archive = pymupdf.Archive(str(archive_dir)) if archive_dir is not None else None
    story = pymupdf.Story(html=cleaned_html, archive=archive, user_css=user_css)
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    page = pymupdf.paper_rect("a4-l" if landscape else "a4")
    margin = 28 if landscape else 36
    content = page + (margin, margin, -margin, -margin)
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()


def html_to_pdf(source: Path, name: str) -> Path:
    """Render a local HTML file (simple HTML and CSS; pictures and styles next to it are used)."""
    name = with_extension(name, ".pdf")
    pdf_bytes = _html_string_to_pdf_bytes(_read_text_file(source), archive_dir=source.parent)
    with output_file(name) as (output, file):
        file.write(pdf_bytes)
    return output




_HTTP_SCHEME_RE = re.compile(r"^https?://", re.IGNORECASE)
_CSS_TEXT_ALIGN_RE = re.compile(r"text-align\s*:\s*(left|center|right|justify)", re.IGNORECASE)






def _apply_docx_table_borders(
    table,
    border_color: str = "CBD5E1",
    header_fill: str | None = "EEF2F6",
) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl_pr = table._tbl.tblPr
    existing = tbl_pr.find(qn("w:tblBorders"))
    if existing is not None:
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), border_color)
        borders.append(el)
    tbl_pr.append(borders)
    if header_fill and table.rows:
        for cell in table.rows[0].cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            old_shd = tc_pr.find(qn("w:shd"))
            if old_shd is not None:
                tc_pr.remove(old_shd)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), header_fill)
            tc_pr.append(shd)


def _html_align_attr(attrs: dict[str, str | None]):
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    raw = ""
    style = attrs.get("style") or ""
    m = _CSS_TEXT_ALIGN_RE.search(style)
    if m:
        raw = m.group(1).lower()
    elif attrs.get("align"):
        raw = str(attrs["align"]).strip().lower()
    return {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
    }.get(raw)


class _HtmlToWordParser:
    """Lightweight HTML -> python-docx converter using the stdlib HTMLParser."""

    _SKIP_TAGS = frozenset({"script", "style", "head", "meta", "title", "noscript", "svg", "link"})
    _BLOCK_TAGS = frozenset({"p", "div", "section", "article", "header", "footer", "main", "blockquote", "pre"})
    _HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})

    def __init__(self, document, base_dir: Path) -> None:
        from html.parser import HTMLParser

        self.document = document
        self.base_dir = base_dir
        self._skip_depth = 0
        self._paragraph = None
        self._pending_align = None
        self._list_stack: list[str] = []
        self._in_pre = False
        self._in_blockquote = False
        self._bold = 0
        self._italic = 0
        self._underline = 0
        self._code = 0
        self._in_table = 0
        self._table_rows: list[list[tuple[bool, list[tuple[str, int, int, int, int]]]]] = []
        self._current_row: list[tuple[bool, list[tuple[str, int, int, int, int]]]] | None = None
        self._cell_is_header = False
        self._cell_runs: list[tuple[str, int, int, int, int]] | None = None

        outer = self

        class _Impl(HTMLParser):
            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                outer._on_start(tag.lower(), dict(attrs))

            def handle_endtag(self, tag: str) -> None:
                outer._on_end(tag.lower())

            def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                t = tag.lower()
                outer._on_start(t, dict(attrs))
                if t not in ("br", "hr", "img"):
                    outer._on_end(t)

            def handle_data(self, data: str) -> None:
                outer._on_data(data)

        self._parser = _Impl(convert_charrefs=True)

    def feed(self, raw_html: str) -> None:
        self._parser.feed(raw_html)
        self._parser.close()
        self._flush_table()

    def _finish_paragraph(self) -> None:
        self._paragraph = None
        self._pending_align = None

    def _ensure_paragraph(self, style: str | None = None):
        if self._paragraph is None:
            self._paragraph = self.document.add_paragraph(style=style) if style else self.document.add_paragraph()
            if self._pending_align is not None:
                self._paragraph.alignment = self._pending_align
            if self._in_blockquote:
                from docx.shared import Inches

                self._paragraph.paragraph_format.left_indent = Inches(0.35)
                _set_paragraph_border(self._paragraph, side="left", color_hex="94A3B8", sz=12, space=6)
        return self._paragraph

    def _flush_table(self) -> None:
        if not self._table_rows:
            return
        rows = self._table_rows
        self._table_rows = []
        cols = max((len(r) for r in rows), default=0)
        if not cols:
            return
        table = self.document.add_table(rows=len(rows), cols=cols)
        for r_idx, row in enumerate(rows):
            for c_idx in range(cols):
                cell = table.cell(r_idx, c_idx)
                is_header, runs = row[c_idx] if c_idx < len(row) else (False, [])
                cell.text = ""
                p = cell.paragraphs[0]
                for seg_idx, (txt, b, it, u, cd) in enumerate(runs):
                    if seg_idx == 0:
                        txt = txt.lstrip()
                    if seg_idx == len(runs) - 1:
                        txt = txt.rstrip()
                    if not txt:
                        continue
                    run = p.add_run(txt)
                    if is_header or b:
                        run.bold = True
                    if it:
                        run.italic = True
                    if u:
                        run.underline = True
                    if cd:
                        run.font.name = "Consolas"
        _apply_docx_table_borders(table)

    def _add_image(self, src: str | None, alt: str | None) -> None:
        from docx.shared import Inches

        self._finish_paragraph()
        src_str = (src or "").strip()
        if src_str.startswith("data:image/"):
            try:
                _meta, b64 = src_str.split(",", 1)
                raw = base64.b64decode(b64)
                with Image.open(io.BytesIO(raw)) as img:
                    buf = io.BytesIO()
                    img.convert("RGBA" if "A" in img.mode else "RGB").save(buf, format="PNG")
                    buf.seek(0)
                    self.document.add_picture(buf, width=Inches(5.5))
                return
            except Exception:
                pass
        elif src_str and not _HTTP_SCHEME_RE.match(src_str):
            rel = unquote(src_str.split("?", 1)[0].split("#", 1)[0])
            img_path = (self.base_dir / rel).resolve()
            if img_path.is_file():
                try:
                    self.document.add_picture(str(img_path), width=Inches(5.5))
                    return
                except Exception:
                    pass
        if alt:
            self.document.add_paragraph(alt.strip())

    def _on_start(self, tag: str, attrs: dict[str, str | None]) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if tag == "table":
            if self._in_table == 0:
                self._finish_paragraph()
                self._table_rows = []
            self._in_table += 1
            return
        if self._in_table > 0:
            if tag == "tr":
                self._current_row = []
            elif tag in ("th", "td"):
                self._cell_is_header = tag == "th"
                self._cell_runs = []
            elif tag == "br" and self._cell_runs is not None:
                self._cell_runs.append(("\n", 0, 0, 0, 0))
            elif tag in ("strong", "b"):
                self._bold += 1
            elif tag in ("em", "i"):
                self._italic += 1
            elif tag == "u":
                self._underline += 1
            elif tag == "code":
                self._code += 1
            return
        if tag in self._HEADING_TAGS:
            self._finish_paragraph()
            level = int(tag[1])
            self._paragraph = self.document.add_heading("", level=max(1, min(6, level)))
            align = _html_align_attr(attrs)
            if align is not None:
                self._paragraph.alignment = align
        elif tag in ("ul", "ol"):
            self._finish_paragraph()
            self._list_stack.append("List Number" if tag == "ol" else "List Bullet")
        elif tag == "li":
            self._finish_paragraph()
            style = self._list_stack[-1] if self._list_stack else "List Bullet"
            self._paragraph = self.document.add_paragraph(style=style)
        elif tag == "pre":
            self._finish_paragraph()
            self._in_pre = True
            self._code += 1
            self._paragraph = self.document.add_paragraph()
        elif tag == "blockquote":
            self._finish_paragraph()
            self._in_blockquote = True
            self._pending_align = _html_align_attr(attrs)
        elif tag in self._BLOCK_TAGS:
            self._finish_paragraph()
            self._pending_align = _html_align_attr(attrs)
        elif tag == "br":
            self._ensure_paragraph().add_run().add_break()
        elif tag == "hr":
            self._finish_paragraph()
            hr_p = self.document.add_paragraph()
            _set_paragraph_border(hr_p, side="bottom", color_hex="9CA3AF", sz=6, space=2)
        elif tag == "img":
            self._add_image(attrs.get("src"), attrs.get("alt"))
        elif tag in ("strong", "b"):
            self._bold += 1
        elif tag in ("em", "i"):
            self._italic += 1
        elif tag == "u":
            self._underline += 1
        elif tag == "code":
            self._code += 1

    def _on_end(self, tag: str) -> None:
        if tag in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if tag == "table" and self._in_table > 0:
            self._in_table -= 1
            if self._in_table == 0:
                self._flush_table()
            return
        if self._in_table > 0:
            if tag in ("th", "td") and self._current_row is not None and self._cell_runs is not None:
                self._current_row.append((self._cell_is_header, self._cell_runs))
                self._cell_runs = None
            elif tag == "tr" and self._current_row is not None:
                if any("".join(t for t, *_ in runs).strip() for _hdr, runs in self._current_row):
                    self._table_rows.append(self._current_row)
                self._current_row = None
            elif tag in ("strong", "b"):
                self._bold = max(0, self._bold - 1)
            elif tag in ("em", "i"):
                self._italic = max(0, self._italic - 1)
            elif tag == "u":
                self._underline = max(0, self._underline - 1)
            elif tag == "code":
                self._code = max(0, self._code - 1)
            return
        if tag in self._HEADING_TAGS or tag == "li":
            self._finish_paragraph()
        elif tag in ("ul", "ol") and self._list_stack:
            self._list_stack.pop()
            self._finish_paragraph()
        elif tag == "pre":
            self._in_pre = False
            self._code = max(0, self._code - 1)
            self._finish_paragraph()
        elif tag == "blockquote":
            self._in_blockquote = False
            self._finish_paragraph()
        elif tag in self._BLOCK_TAGS:
            self._finish_paragraph()
        elif tag in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
        elif tag in ("em", "i"):
            self._italic = max(0, self._italic - 1)
        elif tag == "u":
            self._underline = max(0, self._underline - 1)
        elif tag == "code":
            self._code = max(0, self._code - 1)

    def _on_data(self, data: str) -> None:
        if self._skip_depth > 0 or not data:
            return
        if self._in_table > 0:
            if self._cell_runs is not None:
                collapsed = _WS_RUN_RE.sub(" ", data)
                if collapsed:
                    self._cell_runs.append((collapsed, self._bold, self._italic, self._underline, self._code))
            return
        if self._in_pre:
            text = data
        else:
            text = _WS_RUN_RE.sub(" ", data)
            if not text.strip() and self._paragraph is None:
                return
        p = self._ensure_paragraph()
        if not self._in_pre and not p.text and text.startswith(" "):
            text = text.lstrip(" ")
        if not text:
            return
        run = p.add_run(text)
        if self._bold:
            run.bold = True
        if self._italic:
            run.italic = True
        if self._underline:
            run.underline = True
        if self._code:
            run.font.name = "Consolas"


def html_to_word(source: Path, name: str) -> Path:
    """Convert a local HTML file (headings, formatting, lists, tables, images) to .docx."""
    from docx import Document

    raw_html = _read_text_file(source)
    if not raw_html.strip():
        raise ValueError("o arquivo HTML está vazio")
    document = Document()
    _HtmlToWordParser(document, source.parent).feed(raw_html)
    if not document.paragraphs and not document.tables:
        document.add_paragraph("")
    out_name = with_extension(name, ".docx")
    with output_file(out_name) as (output, file):
        document.save(file)
    return output


def html_to_powerpoint(source: Path, name: str) -> Path:
    """Render a local HTML file into a PowerPoint (.pptx), one slide per rendered page."""
    import pymupdf

    raw_html = _read_text_file(source)
    if not raw_html.strip():
        raise ValueError("o arquivo HTML está vazio")
    pdf_bytes = _html_string_to_pdf_bytes(raw_html, archive_dir=source.parent)
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        return _pdf_document_to_pptx(document, name, "não foi possível renderizar o arquivo HTML")


def txt_to_pdf(source: Path, name: str) -> Path:
    """Render a plain-text (.txt) file as a clean paginated A4 PDF."""
    text = _read_text_file(source)
    if not text.strip():
        raise ValueError("o arquivo de texto está vazio")
    paragraphs = [
        "<p>" + html_lib.escape(block).replace("\n", "<br>") + "</p>"
        for block in re.split(r"\r?\n\s*\r?\n", text.strip())
    ]
    doc_html = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "body{font-family:sans-serif;font-size:11pt;line-height:1.5;color:#111;}"
        "p{margin:0 0 8pt 0;white-space:pre-wrap;}"
        "</style></head><body>" + "".join(paragraphs) + "</body></html>"
    )
    name = with_extension(name, ".pdf")
    pdf_bytes = _html_string_to_pdf_bytes(doc_html)
    with output_file(name) as (output, file):
        file.write(pdf_bytes)
    return output


_TXT_PARAGRAPH_SPLIT_RE = re.compile(r"\r?\n\s*\r?\n")


def txt_to_word(source: Path, name: str) -> Path:
    """Convert a plain-text (.txt) file into a Word (.docx) document."""
    from docx import Document

    text = _read_text_file(source)
    if not text.strip():
        raise ValueError("o arquivo de texto está vazio")
    document = Document()
    for block in _TXT_PARAGRAPH_SPLIT_RE.split(text.strip()):
        document.add_paragraph(block.strip())
    name = with_extension(name, ".docx")
    with output_file(name) as (output, file):
        document.save(file)
    return output


_TXT_BULLET_LINE_RE = re.compile(r"^[•▪●◦·]\s+(.*)$")
_TXT_UNDERLINE_H1_RE = re.compile(r"^={3,}\s*$")
_TXT_UNDERLINE_H2_RE = re.compile(r"^-{3,}\s*$")


def txt_to_markdown(source: Path, name: str) -> Path:
    """Convert a plain-text (.txt) file into Markdown (.md), preserving paragraphs and lists."""
    text = _read_text_file(source)
    if not text.strip():
        raise ValueError("o arquivo de texto está vazio")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out_lines: list[str] = []
    i = 0
    while i < len(lines):
        cur = lines[i]
        stripped = cur.strip()
        if i + 1 < len(lines) and stripped:
            nxt = lines[i + 1].strip()
            if _TXT_UNDERLINE_H1_RE.match(nxt):
                out_lines.append(f"# {stripped}")
                i += 2
                continue
            if _TXT_UNDERLINE_H2_RE.match(nxt):
                out_lines.append(f"## {stripped}")
                i += 2
                continue
        bullet_m = _TXT_BULLET_LINE_RE.match(stripped)
        if bullet_m:
            out_lines.append(f"- {bullet_m.group(1)}")
        else:
            out_lines.append(cur.rstrip())
        i += 1
    md_text = _MULTI_BLANK_LINE_RE.sub("\n\n", "\n".join(out_lines)).strip() + "\n"
    out_name = with_extension(name, ".md")
    with output_file(out_name) as (output, file):
        file.write(md_text.encode("utf-8"))
    return output


_MD_INLINE_TOKEN_RE = re.compile(
    r"(\*\*\*[^*]+?\*\*\*|\*\*[^*]+?\*\*|\*[^*]+?\*|`[^`]+?`|\[[^\]]+?\]\([^)]+?\))"
)
_MD_IMAGE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_MD_BULLET_RE = re.compile(r"^[-*+]\s+(.+)$")
_MD_NUMBER_RE = re.compile(r"^\d+[.)]\s+(.+)$")
_MD_HR_RE = re.compile(r"^(?:-\s*){3,}$|^(?:\*\s*){3,}$|^(?:_\s*){3,}$")
_MD_QUOTE_RE = re.compile(r"^>\s?(.*)$")
_MD_TABLE_SEP_RE = re.compile(r"^\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?$|^\|(?:\s*:?-{3,}:?\s*\|)+$")






def _parse_markdown_blocks(md_text: str) -> list[tuple]:
    lines = md_text.splitlines()
    blocks: list[tuple] = []
    idx = 0
    total = len(lines)

    while idx < total:
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            idx += 1
            continue

        if stripped.startswith("```"):
            code_lines: list[str] = []
            idx += 1
            while idx < total and not lines[idx].strip().startswith("```"):
                code_lines.append(lines[idx])
                idx += 1
            if idx < total:
                idx += 1
            blocks.append(("code", "\n".join(code_lines)))
            continue

        heading_match = _MD_HEADING_RE.match(stripped)
        if heading_match:
            blocks.append(("heading", len(heading_match.group(1)), heading_match.group(2)))
            idx += 1
            continue

        img_match = _MD_IMAGE_RE.match(stripped)
        if img_match:
            blocks.append(("image", img_match.group(1), img_match.group(2).strip("<>")))
            idx += 1
            continue

        if "|" in stripped and idx + 1 < total and _MD_TABLE_SEP_RE.match(lines[idx + 1].strip()):
            rows = [_split_md_table_row(stripped)]
            idx += 2
            while idx < total and "|" in lines[idx] and lines[idx].strip():
                rows.append(_split_md_table_row(lines[idx]))
                idx += 1
            blocks.append(("table", rows))
            continue

        if _MD_BULLET_RE.match(stripped):
            items: list[str] = []
            while idx < total and (bullet_m := _MD_BULLET_RE.match(lines[idx].strip())):
                items.append(bullet_m.group(1))
                idx += 1
            blocks.append(("list", False, items))
            continue

        if _MD_HR_RE.match(stripped):
            blocks.append(("hr",))
            idx += 1
            continue

        if _MD_QUOTE_RE.match(stripped):
            quote_lines: list[str] = []
            while idx < total and (q_m := _MD_QUOTE_RE.match(lines[idx].strip())):
                quote_lines.append(q_m.group(1))
                idx += 1
            blocks.append(("blockquote", " ".join(part for part in quote_lines if part).strip()))
            continue

        if _MD_NUMBER_RE.match(stripped):
            items = []
            while idx < total and (num_m := _MD_NUMBER_RE.match(lines[idx].strip())):
                items.append(num_m.group(1))
                idx += 1
            blocks.append(("list", True, items))
            continue

        para_lines: list[str] = []
        while idx < total:
            cur = lines[idx].strip()
            if (
                not cur
                or cur.startswith("```")
                or _MD_HEADING_RE.match(cur)
                or _MD_IMAGE_RE.match(cur)
                or _MD_HR_RE.match(cur)
                or _MD_QUOTE_RE.match(cur)
                or _MD_BULLET_RE.match(cur)
                or _MD_NUMBER_RE.match(cur)
                or ("|" in cur and idx + 1 < total and _MD_TABLE_SEP_RE.match(lines[idx + 1].strip()))
            ):
                break
            para_lines.append(cur)
            idx += 1
        blocks.append(("paragraph", " ".join(para_lines)))

    return blocks


def _md_inline_to_html(text: str) -> str:
    out: list[str] = []
    pos = 0
    for match in _MD_INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            out.append(html_lib.escape(text[pos:match.start()]))
        tok = match.group(0)
        if tok.startswith("***") and tok.endswith("***"):
            out.append(f"<strong><em>{html_lib.escape(tok[3:-3])}</em></strong>")
        elif tok.startswith("**") and tok.endswith("**"):
            out.append(f"<strong>{html_lib.escape(tok[2:-2])}</strong>")
        elif tok.startswith("*") and tok.endswith("*"):
            out.append(f"<em>{html_lib.escape(tok[1:-1])}</em>")
        elif tok.startswith("`") and tok.endswith("`"):
            out.append(f"<code>{html_lib.escape(tok[1:-1])}</code>")
        else:
            label, url = tok[1:-1].split("](", 1)
            out.append(f'<a href="{html_lib.escape(url)}">{html_lib.escape(label)}</a>')
        pos = match.end()
    if pos < len(text):
        out.append(html_lib.escape(text[pos:]))
    return "".join(out)


def _markdown_to_html_string(md_text: str, title: str = "Documento") -> str:
    parts: list[str] = []
    for block in _parse_markdown_blocks(md_text):
        kind = block[0]
        if kind == "heading":
            _k, level, text = block
            parts.append(f"<h{level}>{_md_inline_to_html(text)}</h{level}>")
        elif kind == "paragraph":
            parts.append(f"<p>{_md_inline_to_html(block[1])}</p>")
        elif kind == "hr":
            parts.append("<hr>")
        elif kind == "blockquote":
            parts.append(f"<blockquote>{_md_inline_to_html(block[1])}</blockquote>")
        elif kind == "code":
            parts.append(f"<pre><code>{html_lib.escape(block[1])}</code></pre>")
        elif kind == "image":
            _k, alt, src = block
            parts.append(f'<p><img src="{html_lib.escape(unquote(src))}" alt="{html_lib.escape(alt)}" style="max-width:100%;"></p>')
        elif kind == "list":
            _k, ordered, items = block
            tag = "ol" if ordered else "ul"
            lis = "".join(f"<li>{_md_inline_to_html(item)}</li>" for item in items)
            parts.append(f"<{tag}>{lis}</{tag}>")
        elif kind == "table":
            rows = block[1]
            if rows:
                ths = "".join(f"<th>{_md_inline_to_html(c)}</th>" for c in rows[0])
                trs = "".join(
                    "<tr>" + "".join(f"<td>{_md_inline_to_html(c)}</td>" for c in row) + "</tr>"
                    for row in rows[1:]
                )
                parts.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")

    return (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>{html_lib.escape(title)}</title><style>"
        "body{font-family:sans-serif;font-size:11pt;line-height:1.5;color:#111;max-width:860px;margin:24px auto;padding:0 16px;}"
        "h1,h2,h3,h4{margin:12pt 0 6pt 0;}"
        "p{margin:0 0 8pt 0;}"
        "hr{border:none;border-top:1px solid #cbd5e1;margin:12pt 0;}"
        "blockquote{margin:8pt 0;padding:4pt 10pt;border-left:3px solid #94a3b8;color:#475569;}"
        "table{border-collapse:collapse;width:100%;margin:10pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f3f5;}"
        "pre{background:#f4f4f6;padding:8px 10px;border-radius:4px;white-space:pre-wrap;font-size:9.5pt;}"
        "code{font-family:monospace;}"
        "</style></head><body>" + "\n".join(parts) + "</body></html>"
    )


def markdown_to_html(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file into a standalone styled HTML page."""
    md_text = _read_text_file(source)
    if not md_text.strip():
        raise ValueError("o arquivo Markdown está vazio")
    html_text = _markdown_to_html_string(md_text, title=source.stem)
    name = with_extension(name, ".html")
    with output_file(name) as (output, file):
        file.write(html_text.encode("utf-8"))
    return output


def _inline_local_images(html_text: str, base_dir: Path) -> str:
    root = base_dir.resolve()
    mimes = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".svg": "image/svg+xml",
    }

    def replace_src(match: re.Match[str]) -> str:
        raw_src = html_lib.unescape(match.group(1))
        if raw_src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        candidate = (root / unquote(raw_src)).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return match.group(0)
        if not candidate.is_file():
            return match.group(0)
        mime = mimes.get(candidate.suffix.lower())
        if not mime:
            return match.group(0)
        encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
        return f'src="data:{mime};base64,{encoded}"'

    return _IMG_SRC_ATTR_RE.sub(replace_src, html_text)






def markdown_to_pdf(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file (including tables and local images) to PDF."""
    md_text = _read_text_file(source)
    if not md_text.strip():
        raise ValueError("o arquivo Markdown está vazio")
    html_text = _markdown_to_html_string(md_text, title=source.stem)
    name = with_extension(name, ".pdf")
    pdf_bytes = _html_string_to_pdf_bytes(html_text, archive_dir=source.parent)
    with output_file(name) as (output, file):
        file.write(pdf_bytes)
    return output


def _append_md_inline_runs(paragraph, text: str) -> None:
    pos = 0
    for match in _MD_INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos:match.start()])
        tok = match.group(0)
        if tok.startswith("***") and tok.endswith("***"):
            run = paragraph.add_run(tok[3:-3])
            run.bold = True
            run.italic = True
        elif tok.startswith("**") and tok.endswith("**"):
            run = paragraph.add_run(tok[2:-2])
            run.bold = True
        elif tok.startswith("*") and tok.endswith("*"):
            run = paragraph.add_run(tok[1:-1])
            run.italic = True
        elif tok.startswith("`") and tok.endswith("`"):
            run = paragraph.add_run(tok[1:-1])
            run.font.name = "Consolas"
        else:
            label, _url = tok[1:-1].split("](", 1)
            paragraph.add_run(label)
        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def markdown_to_word(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file (headings, formatting, rules, quotes, lists, tables, images) to .docx."""
    from docx import Document
    from docx.shared import Inches

    md_text = _read_text_file(source)
    if not md_text.strip():
        raise ValueError("o arquivo Markdown está vazio")

    document = Document()
    for block in _parse_markdown_blocks(md_text):
        kind = block[0]
        if kind == "heading":
            _k, level, text = block
            document.add_heading(text, level=max(1, min(6, level)))
        elif kind == "paragraph":
            p = document.add_paragraph()
            _append_md_inline_runs(p, block[1])
        elif kind == "hr":
            hr_p = document.add_paragraph()
            _set_paragraph_border(hr_p, side="bottom", color_hex="9CA3AF", sz=6, space=2)
        elif kind == "blockquote":
            qp = document.add_paragraph()
            qp.paragraph_format.left_indent = Inches(0.35)
            _set_paragraph_border(qp, side="left", color_hex="94A3B8", sz=12, space=6)
            _append_md_inline_runs(qp, block[1])
        elif kind == "code":
            p = document.add_paragraph()
            run = p.add_run(block[1])
            run.font.name = "Consolas"
        elif kind == "list":
            _k, ordered, items = block
            style = "List Number" if ordered else "List Bullet"
            for item in items:
                p = document.add_paragraph(style=style)
                _append_md_inline_runs(p, item)
        elif kind == "table":
            rows = block[1]
            if rows:
                cols = max(len(row) for row in rows)
                table = document.add_table(rows=len(rows), cols=cols)
                for r_idx, row in enumerate(rows):
                    for c_idx in range(cols):
                        val = row[c_idx].replace("<br>", "\n") if c_idx < len(row) else ""
                        cell = table.cell(r_idx, c_idx)
                        cell.text = ""
                        cp = cell.paragraphs[0]
                        _append_md_inline_runs(cp, val)
                        if r_idx == 0:
                            for r in cp.runs:
                                r.bold = True
                _apply_docx_table_borders(table)
        elif kind == "image":
            _k, alt, src = block
            img_path = (source.parent / unquote(src)).resolve()
            if img_path.is_file():
                document.add_picture(str(img_path), width=Inches(5.5))
            elif alt:
                document.add_paragraph(alt)

    name = with_extension(name, ".docx")
    with output_file(name) as (output, file):
        document.save(file)
    return output






def _read_excel_sheets(source: Path) -> list[tuple[str, list[list[object]]]]:
    from openpyxl import load_workbook

    if source.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("somente arquivos .xlsx são suportados (salve o .xls como .xlsx)")

    workbook = load_workbook(source, data_only=True, read_only=True)
    sheets: list[tuple[str, list[list[object]]]] = []
    try:
        for sheet in workbook.worksheets:
            raw_rows: list[list[object]] = []
            for row in sheet.iter_rows(values_only=True):
                converted = [_excel_cell_value(cell) for cell in row]
                while converted and converted[-1] == "":
                    converted.pop()
                if converted:
                    raw_rows.append(converted)
            if not raw_rows:
                continue
            width = max(len(r) for r in raw_rows)
            normalized = [r + [""] * (width - len(r)) for r in raw_rows]
            sheets.append((sheet.title, normalized))
    finally:
        workbook.close()

    if not sheets:
        raise ValueError("a planilha Excel está vazia")
    return sheets


_CSV_EXT_RE = re.compile(r"\.csv$", flags=re.IGNORECASE)
_SHEET_FILENAME_RE = re.compile(r'[\\/:*?"<>|]+')


def excel_to_csv(source: Path, name: str) -> Path:
    """Convert .xlsx to a .csv file (1 sheet) or a folder of UTF-8 BOM CSV files (multiple sheets)."""
    sheets = _read_excel_sheets(source)
    if len(sheets) == 1:
        _title, rows = sheets[0]
        with output_file(with_extension(name, ".csv")) as (output, file):
            buf = io.StringIO()
            csv.writer(buf).writerows(rows)
            file.write(buf.getvalue().encode("utf-8-sig"))
        return output

    folder_name = _CSV_EXT_RE.sub("", output_name(name)) or output_name(name)
    folder = output_directory(folder_name)
    for index, (title, rows) in enumerate(sheets, start=1):
        safe_title = _SHEET_FILENAME_RE.sub("_", title).strip() or f"planilha_{index}"
        with (folder / f"{index:02}_{safe_title}.csv").open("w", encoding="utf-8-sig", newline="") as file:
            csv.writer(file).writerows(rows)
    return folder


def excel_to_json(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into structured JSON."""
    sheets = _read_excel_sheets(source)
    tables = [(title, rows) for title, rows in sheets]
    return save_tables(tables, output_name(name), "json")


def excel_to_markdown(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into Markdown tables."""
    sheets = _read_excel_sheets(source)
    items: list[tuple[str, object]] = []
    for title, rows in sheets:
        if len(sheets) > 1:
            items.append(("md", f"## {title}"))
        table_md = _markdown_table(rows)
        if table_md:
            items.append(("md", table_md))
    return _write_markdown_document(name, items)


def excel_to_html(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into a styled standalone HTML page."""
    sheets = _read_excel_sheets(source)
    sections: list[str] = []
    for title, rows in sheets:
        heading = f"<h2>{html_lib.escape(title)}</h2>" if len(sheets) > 1 else ""
        ths = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in rows[0])
        trs = "".join(
            "<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in row) + "</tr>"
            for row in rows[1:]
        )
        sections.append(f"{heading}<table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")

    doc_html = (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(source.stem)}</title><style>"
        "body{font-family:sans-serif;font-size:11pt;color:#111;max-width:960px;margin:24px auto;padding:0 16px;}"
        "h2{margin:16pt 0 8pt 0;}"
        "table{border-collapse:collapse;width:100%;margin:8pt 0 16pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f3f5;}"
        "</style></head><body>" + "\n".join(sections) + "</body></html>"
    )
    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(doc_html.encode("utf-8"))
    return output


def excel_to_txt(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into tab-separated plain text."""
    sheets = _read_excel_sheets(source)
    blocks: list[str] = []
    for title, rows in sheets:
        lines = [f"--- {title} ---"] if len(sheets) > 1 else []
        lines.extend("\t".join(str(cell) for cell in row) for row in rows)
        blocks.append("\n".join(lines))
    out_name = with_extension(name, ".txt")
    with output_file(out_name) as (output, file):
        file.write("\n\n".join(blocks).encode("utf-8"))
    return output


def _read_csv_rows(source: Path) -> list[list[str]]:
    text = _read_text_file(source)
    delimiter = _detect_csv_delimiter(text, source.suffix.lower())
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows:
        raise ValueError("o arquivo CSV está vazio")
    return rows


def _table_rows_to_html(title: str, rows: list[list[object]]) -> str:
    ths = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in rows[0])
    trs = "".join(
        "<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in row) + "</tr>"
        for row in rows[1:]
    )
    return (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title><style>"
        "body{font-family:sans-serif;font-size:10pt;color:#111;max-width:960px;margin:24px auto;padding:0 16px;}"
        "table{border-collapse:collapse;width:100%;margin:8pt 0 16pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f3f5;}"
        f"</style></head><body><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table></body></html>"
    )


def csv_to_excel(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into an .xlsx workbook."""
    rows = _read_csv_rows(source)
    return save_tables([(source.stem or "Planilha", rows)], output_name(name), "xlsx")


def csv_to_json(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into structured JSON."""
    rows = _read_csv_rows(source)
    return save_tables([(source.stem or "Dados", rows)], output_name(name), "json")


def csv_to_markdown(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into a Markdown table."""
    rows = _read_csv_rows(source)
    table_md = _markdown_table(rows)
    return _write_markdown_document(name, [("md", table_md)] if table_md else [])


def csv_to_html(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into a styled standalone HTML table."""
    rows = _read_csv_rows(source)
    doc_html = _table_rows_to_html(source.stem or "Tabela", rows)
    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(doc_html.encode("utf-8"))
    return output


def csv_to_txt(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into tab-separated plain text."""
    rows = _read_csv_rows(source)
    content = "\n".join("\t".join(str(cell) for cell in row) for row in rows)
    out_name = with_extension(name, ".txt")
    with output_file(out_name) as (output, file):
        file.write(content.encode("utf-8"))
    return output


def csv_to_pdf(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into a paginated PDF table."""
    rows = _read_csv_rows(source)
    doc_html = _table_rows_to_html(source.stem or "Tabela", rows)
    pdf_bytes = _html_string_to_pdf_bytes(doc_html)
    out_name = with_extension(name, ".pdf")
    with output_file(out_name) as (output, file):
        file.write(pdf_bytes)
    return output


def _json_rows_to_table(title: str, items: list) -> tuple[str, list[list[str]]]:
    if not items:
        return title, [["Valor"]]
    if all(isinstance(x, dict) for x in items):
        headers: list[str] = []
        seen: set[str] = set()
        for row_dict in items:
            for key in row_dict:
                k_str = str(key)
                if k_str not in seen:
                    seen.add(k_str)
                    headers.append(k_str)
        rows = [headers]
        for row_dict in items:
            rows.append([
                json.dumps(row_dict.get(h), ensure_ascii=False)
                if isinstance(row_dict.get(h), (dict, list))
                else ("" if row_dict.get(h) is None else str(row_dict.get(h)))
                for h in headers
            ])
        return title, rows
    if all(isinstance(x, (list, tuple)) for x in items):
        width = max((len(r) for r in items), default=1)
        return title, [
            ["" if i >= len(r) or r[i] is None else str(r[i]) for i in range(width)]
            for r in items
        ]
    return title, [["Valor"], *([[str(x)] for x in items])]


def json_to_excel(source: Path, name: str) -> Path:
    """Convert a .json file (list of objects/rows or dict of lists) into an .xlsx workbook."""
    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc

    tables: list[tuple[str, list[list[str]]]] = []
    if isinstance(data, list):
        tables.append(_json_rows_to_table(source.stem or "Dados", data))
    elif isinstance(data, dict):
        if "tabela" in data and "linhas" in data and isinstance(data["linhas"], list):
            tables.append((str(data["tabela"] or "Dados"), data["linhas"]))
        elif any(isinstance(v, list) for v in data.values()):
            for key, val in data.items():
                if isinstance(val, list):
                    tables.append(_json_rows_to_table(str(key), val))
                else:
                    tables.append((str(key), [["Chave", "Valor"], [str(key), json.dumps(val, ensure_ascii=False) if isinstance(val, dict) else str(val)]]))
        else:
            tables.append(("Dados", [["Chave", "Valor"], *([[str(k), json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else ("" if v is None else str(v))] for k, v in data.items()])]))
    else:
        tables.append(("Dados", [["Valor"], [str(data)]]))

    return save_tables(tables, output_name(name), "xlsx")






def _portable_libreoffice_candidates() -> list[Path]:
    """Return local/portable locations where a non-installed LibreOffice soffice.exe can live."""
    candidates: list[Path] = []
    override = os.environ.get("EASYFILES_LIBREOFFICE", "").strip()
    if override:
        custom = Path(override)
        candidates.extend((custom, custom / "program" / "soffice.exe"))

    roots: list[Path] = [Path(__file__).resolve().parent.parent]
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass))
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        roots.append(Path(local_app_data) / "EasyFiles")

    relative_paths = (
        Path("tools") / "libreoffice" / "program" / "soffice.exe",
        Path("tools") / "LibreOfficePortable" / "App" / "libreoffice" / "program" / "soffice.exe",
        Path("libreoffice") / "program" / "soffice.exe",
        Path("LibreOfficePortable") / "App" / "libreoffice" / "program" / "soffice.exe",
    )
    for root in roots:
        for rel in relative_paths:
            candidates.append(root / rel)
    return candidates


def _libreoffice() -> str:
    for candidate in _portable_libreoffice_candidates():
        if candidate.is_file():
            return str(candidate)
    executable = shutil.which("soffice")
    if executable:
        return executable
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        directory = os.environ.get(variable)
        if directory:
            candidate = Path(directory) / "LibreOffice" / "program" / "soffice.exe"
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError(
        "Instale o LibreOffice (ou extraia uma versão portátil em %LOCALAPPDATA%\\EasyFiles\\libreoffice) "
        "para converter documentos do Word, PowerPoint ou Excel em PDF."
    )


def _ms_office_progid(suffix: str) -> str | None:
    ext = suffix.lower()
    if ext in (".doc", ".docx", ".odt", ".rtf"):
        return "Word.Application"
    if ext in (".ppt", ".pptx", ".odp"):
        return "PowerPoint.Application"
    if ext in (".xls", ".xlsx", ".ods"):
        return "Excel.Application"
    return None


_EXTERNAL_WORD_PROGIDS = (
    "Word.Application",
    "KWPS.Application",
    "Wps.Application",
    "ONLYOFFICE.Document",
)
_EXTERNAL_WORD_BINS = (
    "winword",
    "soffice",
    "swriter",
    "DesktopEditors",
    "wps",
    "ksolaunch",
    "TextMaker",
    "abiword",
)
_EXTERNAL_WORD_APP_PATHS = (
    "WINWORD.EXE",
    "soffice.exe",
    "swriter.exe",
    "DesktopEditors.exe",
    "wps.exe",
    "ksolaunch.exe",
    "TextMaker.exe",
    "abiword.exe",
)
_EXTERNAL_WORD_REL_PATHS = (
    "LibreOffice/program/soffice.exe",
    "OpenOffice 4/program/soffice.exe",
    "ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Programs/ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Kingsoft/WPS Office/ksolaunch.exe",
    "SoftMaker FreeOffice 2024/TextMaker.exe",
    "SoftMaker FreeOffice 2021/TextMaker.exe",
    "SoftMaker FreeOffice 2018/TextMaker.exe",
    "SoftMaker Office/TextMaker.exe",
)
_EXTERNAL_PPT_PROGIDS = (
    "PowerPoint.Application",
    "KWPS.Application",
    "Wps.Application",
    "ONLYOFFICE.Document",
)
_EXTERNAL_PPT_BINS = (
    "powerpnt",
    "soffice",
    "simpress",
    "DesktopEditors",
    "wpp",
    "ksolaunch",
    "Presentations",
)
_EXTERNAL_PPT_APP_PATHS = (
    "POWERPNT.EXE",
    "soffice.exe",
    "simpress.exe",
    "DesktopEditors.exe",
    "wpp.exe",
    "ksolaunch.exe",
    "Presentations.exe",
)
_EXTERNAL_PPT_REL_PATHS = (
    "LibreOffice/program/soffice.exe",
    "OpenOffice 4/program/soffice.exe",
    "ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Programs/ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Kingsoft/WPS Office/ksolaunch.exe",
    "SoftMaker FreeOffice 2024/Presentations.exe",
    "SoftMaker FreeOffice 2021/Presentations.exe",
    "SoftMaker FreeOffice 2018/Presentations.exe",
    "SoftMaker Office/Presentations.exe",
)


def _has_app_path(exe_name: str) -> bool:
    if os.name != "nt":
        return False
    import winreg

    subkey = f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\{exe_name}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, subkey):
                return True
        except OSError:
            continue
    return False


_EXTERNAL_MD_BINS = (
    "typora",
    "obsidian",
    "marktext",
    "ghostwriter",
    "zettlr",
    "logseq",
)
_EXTERNAL_MD_APP_PATHS = (
    "Typora.exe",
    "Obsidian.exe",
    "MarkText.exe",
    "ghostwriter.exe",
    "Zettlr.exe",
    "Logseq.exe",
)
_EXTERNAL_MD_REL_PATHS = (
    "Typora/Typora.exe",
    "Obsidian/Obsidian.exe",
    "Programs/Obsidian/Obsidian.exe",
    "MarkText/MarkText.exe",
    "Programs/MarkText/MarkText.exe",
    "Zettlr/Zettlr.exe",
    "Programs/Zettlr/Zettlr.exe",
    "Logseq/Logseq.exe",
    "Programs/Logseq/Logseq.exe",
)
_BROWSER_PROGIDS = ("MSEdgeHTM", "MSEdgePDF", "ChromeHTML", "FirefoxURL", "OperaStable", "BraveHTML", "IE.HTTP")


def _has_desktop_app(
    *,
    progids: tuple[str, ...] = (),
    bins: tuple[str, ...] = (),
    app_paths: tuple[str, ...] = (),
    rel_paths: tuple[str, ...] = (),
) -> bool:
    if any(_has_com_progid(progid) for progid in progids):
        return True
    if any(shutil.which(binary) for binary in bins):
        return True
    if any(_has_app_path(exe) for exe in app_paths):
        return True
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(variable, "").strip()
        if not base:
            continue
        root = Path(base)
        if any((root / rel).is_file() for rel in rel_paths):
            return True
    return False


def _windows_extension_progid(ext: str) -> str:
    if os.name != "nt":
        return ""
    import winreg

    try:
        subkey = rf"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\{ext}\UserChoice"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            value, _ = winreg.QueryValueEx(key, "ProgId")
            if isinstance(value, str) and value.strip():
                return value.strip()
    except OSError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ext) as key:
            value, _ = winreg.QueryValueEx(key, "")
            if isinstance(value, str) and value.strip():
                return value.strip()
    except OSError:
        pass
    return ""


_EXTERNAL_EXCEL_PROGIDS = (
    "Excel.Application",
    "KET.Application",
    "Et.Application",
    "ONLYOFFICE.Document",
)
_EXTERNAL_EXCEL_BINS = (
    "excel",
    "soffice",
    "scalc",
    "DesktopEditors",
    "et",
    "ksolaunch",
    "PlanMaker",
)
_EXTERNAL_EXCEL_APP_PATHS = (
    "EXCEL.EXE",
    "soffice.exe",
    "scalc.exe",
    "DesktopEditors.exe",
    "et.exe",
    "ksolaunch.exe",
    "PlanMaker.exe",
)
_EXTERNAL_EXCEL_REL_PATHS = (
    "LibreOffice/program/soffice.exe",
    "OpenOffice 4/program/soffice.exe",
    "ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Programs/ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Kingsoft/WPS Office/ksolaunch.exe",
    "SoftMaker FreeOffice 2024/PlanMaker.exe",
    "SoftMaker FreeOffice 2021/PlanMaker.exe",
    "SoftMaker FreeOffice 2018/PlanMaker.exe",
    "SoftMaker Office/PlanMaker.exe",
)
_EXTERNAL_TEXT_BINS = ("notepad", "notepad++", "code", "sublime_text")
_EXTERNAL_TEXT_APP_PATHS = ("notepad.exe", "notepad++.exe", "Code.exe", "sublime_text.exe")
_EXTERNAL_TEXT_REL_PATHS = (
    "Notepad++/notepad++.exe",
    "Microsoft VS Code/Code.exe",
    "Programs/Microsoft VS Code/Code.exe",
)


def has_external_word_app() -> bool:
    """Return True when Word, LibreOffice, OnlyOffice, WPS Office, OpenOffice, FreeOffice or AbiWord is installed."""
    return _has_desktop_app(
        progids=_EXTERNAL_WORD_PROGIDS,
        bins=_EXTERNAL_WORD_BINS,
        app_paths=_EXTERNAL_WORD_APP_PATHS,
        rel_paths=_EXTERNAL_WORD_REL_PATHS,
    )


def has_external_powerpoint_app() -> bool:
    """Return True when PowerPoint, LibreOffice Impress, OnlyOffice, WPS Presentation or FreeOffice is installed."""
    return _has_desktop_app(
        progids=_EXTERNAL_PPT_PROGIDS,
        bins=_EXTERNAL_PPT_BINS,
        app_paths=_EXTERNAL_PPT_APP_PATHS,
        rel_paths=_EXTERNAL_PPT_REL_PATHS,
    )


def has_external_markdown_app() -> bool:
    """Return True when a local Markdown app or explicit .md Windows association is present."""
    if _has_desktop_app(
        bins=_EXTERNAL_MD_BINS,
        app_paths=_EXTERNAL_MD_APP_PATHS,
        rel_paths=_EXTERNAL_MD_REL_PATHS,
    ):
        return True
    for ext in (".md", ".markdown"):
        progid = _windows_extension_progid(ext)
        if progid and not progid.startswith(_BROWSER_PROGIDS) and progid.lower() not in ("txtfile", "unknown"):
            return True
    return False


def has_external_pdf_app() -> bool:
    """Return True when the system has a handler registered or installed for PDF files."""
    if _windows_extension_progid(".pdf"):
        return True
    return _has_desktop_app(
        bins=("AcroRd32", "Acrobat", "SumatraPDF", "FoxitPDFReader", "msedge", "chrome"),
        app_paths=("AcroRd32.exe", "Acrobat.exe", "SumatraPDF.exe", "FoxitPDFReader.exe", "msedge.exe", "chrome.exe"),
        rel_paths=(
            "Microsoft/Edge/Application/msedge.exe",
            "Google/Chrome/Application/chrome.exe",
            "SumatraPDF/SumatraPDF.exe",
        ),
    )


def has_external_excel_app() -> bool:
    """Return True when Excel, LibreOffice Calc, OnlyOffice, WPS Spreadsheets, OpenOffice or FreeOffice is installed."""
    return _has_desktop_app(
        progids=_EXTERNAL_EXCEL_PROGIDS,
        bins=_EXTERNAL_EXCEL_BINS,
        app_paths=_EXTERNAL_EXCEL_APP_PATHS,
        rel_paths=_EXTERNAL_EXCEL_REL_PATHS,
    )


def has_external_text_app() -> bool:
    """Return True when a local plain-text editor or .txt Windows association is present."""
    progid = _windows_extension_progid(".txt")
    if progid and not progid.startswith(_BROWSER_PROGIDS) and progid.lower() != "unknown":
        return True
    return _has_desktop_app(
        bins=_EXTERNAL_TEXT_BINS,
        app_paths=_EXTERNAL_TEXT_APP_PATHS,
        rel_paths=_EXTERNAL_TEXT_REL_PATHS,
    )


def _has_com_progid(progid: str) -> bool:
    if os.name != "nt":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid):
            return True
    except OSError:
        return False


def _try_ms_office_to_pdf(source: Path, dest_pdf: Path) -> bool:
    """Convert via Microsoft Office COM invisibly in the background when LibreOffice is absent."""
    progid = _ms_office_progid(source.suffix)
    if not progid or not _has_com_progid(progid):
        return False

    scripts = {
        "Word.Application": (
            "$app = $null; $doc = $null; "
            "try { "
            "$app = New-Object -ComObject Word.Application; "
            "$app.Visible = $false; $app.DisplayAlerts = 0; "
            "$doc = $app.Documents.Open($env:EASYFILES_SRC, $false, $true); "
            "$doc.ExportAsFixedFormat($env:EASYFILES_DST, 17) "
            "} finally { "
            "if ($doc) { $doc.Close($false) | Out-Null }; "
            "if ($app) { $app.Quit() | Out-Null } "
            "}"
        ),
        "PowerPoint.Application": (
            "$app = $null; $pres = $null; "
            "try { "
            "$app = New-Object -ComObject PowerPoint.Application; "
            "$pres = $app.Presentations.Open($env:EASYFILES_SRC, $true, $false, $false); "
            "$pres.SaveAs($env:EASYFILES_DST, 32) "
            "} finally { "
            "if ($pres) { $pres.Close() | Out-Null }; "
            "if ($app) { $app.Quit() | Out-Null } "
            "}"
        ),
        "Excel.Application": (
            "$app = $null; $wb = $null; "
            "try { "
            "$app = New-Object -ComObject Excel.Application; "
            "$app.Visible = $false; $app.DisplayAlerts = $false; "
            "$wb = $app.Workbooks.Open($env:EASYFILES_SRC, 0, $true); "
            "$wb.ExportAsFixedFormat(0, $env:EASYFILES_DST) "
            "} finally { "
            "if ($wb) { $wb.Close($false) | Out-Null }; "
            "if ($app) { $app.Quit() | Out-Null } "
            "}"
        ),
    }
    env = {**os.environ, "EASYFILES_SRC": str(source.resolve()), "EASYFILES_DST": str(dest_pdf.resolve())}
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", scripts[progid]],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    return result.returncode == 0 and dest_pdf.is_file()


_PROGRESS_LOCAL = threading.local()


@contextmanager
def office_progress_hook(callback):
    """Attach a per-thread ``callback(message, percent)`` while converting Office documents."""
    previous = getattr(_PROGRESS_LOCAL, "callback", None)
    _PROGRESS_LOCAL.callback = callback
    try:
        yield
    finally:
        _PROGRESS_LOCAL.callback = previous


def _report_progress(message: str, percent: int | None = None) -> None:
    callback = getattr(_PROGRESS_LOCAL, "callback", None)
    if callback is not None:
        callback(message, percent)


def office_to_pdf(source: Path, name: str) -> Path:
    name = with_extension(name, ".pdf")
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        converted = temp_dir / f"{source.stem}.pdf"
        try:
            executable = _libreoffice()
        except RuntimeError:
            if not source.is_file():
                raise
            if _try_ms_office_to_pdf(source, converted):
                with converted.open("rb") as source_file, output_file(name) as (output, target):
                    shutil.copyfileobj(source_file, target)
                return output
            try:
                executable = portable_libreoffice.ensure_libreoffice_portable(progress=_report_progress)
            except Exception as exc:
                raise RuntimeError(
                    f"Não foi possível preparar o LibreOffice portátil automaticamente ({exc}). "
                    "Verifique sua conexão com a internet ou instale o LibreOffice manualmente."
                ) from exc

        _report_progress("Convertendo documento para PDF…", None)
        staged_source = temp_dir / source.name
        shutil.copyfile(source, staged_source)
        isolated_home = temp_dir / "home"
        isolated_roaming = isolated_home / "AppData" / "Roaming"
        isolated_local = isolated_home / "AppData" / "Local"
        isolated_roaming.mkdir(parents=True, exist_ok=True)
        isolated_local.mkdir(parents=True, exist_ok=True)
        isolated_env = {
            **os.environ,
            "HOME": str(isolated_home),
            "USERPROFILE": str(isolated_home),
            "APPDATA": str(isolated_roaming),
            "LOCALAPPDATA": str(isolated_local),
            "TMP": str(temp_dir),
            "TEMP": str(temp_dir),
        }
        result = subprocess.run(
            [
                executable,
                f"-env:UserInstallation={(temp_dir / 'profile').as_uri()}",
                "--headless",
                "--norestore",
                "--nolockcheck",
                "--nodefault",
                "--convert-to",
                "pdf",
                "--outdir",
                str(temp_dir),
                str(staged_source),
            ],
            cwd=str(temp_dir),
            env=isolated_env,
            capture_output=True, text=True, timeout=180, check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode != 0 or not converted.is_file():
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Falha ao converter o documento com o LibreOffice. {detail}")
        with converted.open("rb") as source_file, output_file(name) as (output, target):
            shutil.copyfileobj(source_file, target)
    return output


# ----- expanded local conversions (Word, PowerPoint, JSON, XML, TXT, Markdown, HTML) -----

_CONV_XML_TAG_BAD_RE = re.compile(r"[^A-Za-z0-9_.-]+")
_CONV_MD_STRIP_IMG_RE = re.compile(r"!\[([^\]]*)\]\([^)]+\)")
_CONV_MD_STRIP_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_CONV_MD_STRIP_HEAD_RE = re.compile(r"^#{1,6}\s+", re.M)
_CONV_MD_STRIP_QUOTE_RE = re.compile(r"^>\s?", re.M)
_CONV_MD_STRIP_EMPH_RE = re.compile(r"(\*\*\*|\*\*|\*|___|__|_|~~|`)(.+?)\1")
_CONV_MD_STRIP_HR_RE = re.compile(r"^\s*(?:[-*_]\s*){3,}$", re.M)
_CONV_HTML_WS_RE = re.compile(r"[ \t\r\n]+")
_CONV_MULTI_NL_RE = re.compile(r"\n{3,}")


def _write_utf8(name: str, ext: str, content: str) -> Path:
    with output_file(with_extension(name, ext)) as (output, file):
        file.write(content.encode("utf-8"))
    return output


def _rows_to_html_table_doc(title: str, rows: list[list[str]]) -> str:
    if not rows:
        body = "<p><em>(Sem dados)</em></p>"
    else:
        col_count = max(len(r) for r in rows)
        hdr = rows[0] + [""] * (col_count - len(rows[0]))
        ths = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in hdr)
        trs = []
        for r in rows[1:]:
            padded = r + [""] * (col_count - len(r))
            trs.append("<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in padded) + "</tr>")
        body = f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>"
    return (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title><style>"
        "body{margin:24px;font:13px/1.5 'Segoe UI',Arial,sans-serif;color:#111827;background:#FFFFFF;}"
        "h1{margin:0 0 14px;font-size:18px;}"
        "table{border-collapse:collapse;width:100%;font-size:12px;}"
        "th,td{border:1px solid #CBD5E1;padding:6px 9px;text-align:left;vertical-align:top;word-wrap:break-word;}"
        "thead th{background:#F1F5F9;font-weight:700;}"
        "tbody tr:nth-child(even) td{background:#F8FAFC;}"
        f"</style></head><body><h1>{html_lib.escape(title)}</h1>{body}</body></html>\n"
    )


def _rows_to_markdown_table(title: str, rows: list[list[str]]) -> str:
    if not rows:
        return f"# {title}\n"
    col_count = max(len(r) for r in rows)

    def _esc(val: object) -> str:
        return str(val).replace("\r", " ").replace("\n", " ").replace("|", "\\|")

    hdr = [_esc(c) for c in (rows[0] + [""] * (col_count - len(rows[0])))]
    lines = [
        f"# {title}",
        "",
        "| " + " | ".join(hdr) + " |",
        "| " + " | ".join("---" for _ in range(col_count)) + " |",
    ]
    for r in rows[1:]:
        padded = [_esc(c) for c in (r + [""] * (col_count - len(r)))]
        lines.append("| " + " | ".join(padded) + " |")
    return "\n".join(lines) + "\n"


def _rows_to_csv_text(rows: list[list[str]], delimiter: str = ";") -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, lineterminator="\r\n")
    writer.writerows(rows)
    return buf.getvalue()


def _parse_json_tables(source: Path) -> tuple[object, list[tuple[str, list[list[str]]]]]:
    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    tables: list[tuple[str, list[list[str]]]] = []
    if isinstance(data, list):
        tables.append(_json_rows_to_table(source.stem or "Dados", data))
    elif isinstance(data, dict):
        if "tabela" in data and "linhas" in data and isinstance(data["linhas"], list):
            tables.append((str(data["tabela"] or "Dados"), data["linhas"]))
        elif any(isinstance(v, list) for v in data.values()):
            for key, val in data.items():
                if isinstance(val, list):
                    tables.append(_json_rows_to_table(str(key), val))
                else:
                    tables.append((str(key), [["Chave", "Valor"], [str(key), json.dumps(val, ensure_ascii=False) if isinstance(val, dict) else ("" if val is None else str(val))]]))
        else:
            tables.append((
                source.stem or "Dados",
                [["Chave", "Valor"], *([[str(k), json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else ("" if v is None else str(v))] for k, v in data.items()])],
            ))
    else:
        tables.append((source.stem or "Dados", [["Valor"], [str(data)]]))
    return data, tables


def _safe_xml_tag(raw: str) -> str:
    tag = _CONV_XML_TAG_BAD_RE.sub("_", str(raw or "item")).strip("._-") or "item"
    if tag[0].isdigit():
        tag = f"n_{tag}"
    return tag


def _build_xml_node(ET, parent, key: str, value: object) -> None:
    if isinstance(value, list):
        for item in value:
            _build_xml_node(ET, parent, key, item)
    elif isinstance(value, dict):
        elem = ET.SubElement(parent, _safe_xml_tag(key))
        for k, v in value.items():
            _build_xml_node(ET, elem, str(k), v)
    else:
        elem = ET.SubElement(parent, _safe_xml_tag(key))
        elem.text = "" if value is None else (json.dumps(value) if isinstance(value, bool) else str(value))


def _parse_xml_root(source: Path):
    import xml.etree.ElementTree as ET

    text = _read_text_file(source)
    if _XML_ENTITY_DECL_RE.search(text):
        raise ValueError("XML não suportado: declarações <!ENTITY> não são permitidas por segurança")
    try:
        return ET, ET.fromstring(text), text
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc


def _xml_elem_to_obj(elem) -> object:
    children = list(elem)
    attrs = {f"@{k}": v for k, v in elem.attrib.items()}
    text = (elem.text or "").strip()
    if not children and not attrs:
        return text
    obj: dict[str, object] = dict(attrs)
    if text:
        obj["#text"] = text
    for child in children:
        tag = child.tag.split("}", 1)[-1] if "}" in child.tag else child.tag
        val = _xml_elem_to_obj(child)
        if tag in obj:
            if not isinstance(obj[tag], list):
                obj[tag] = [obj[tag]]
            obj[tag].append(val)
        else:
            obj[tag] = val
    return obj


def _xml_root_to_rows(root) -> list[list[str]]:
    def _strip_ns(tag: str) -> str:
        return tag.split("}", 1)[-1] if "}" in tag else tag

    def _flatten(elem, prefix: str = "") -> dict[str, str]:
        out: dict[str, str] = {}
        for k, v in elem.attrib.items():
            out[f"{prefix}@{k}"] = str(v)
        children = list(elem)
        if not children:
            val = (elem.text or "").strip()
            if prefix:
                out[prefix] = val
            elif val:
                out[_strip_ns(elem.tag)] = val
        else:
            for ch in children:
                name = _strip_ns(ch.tag)
                sub_key = f"{prefix}.{name}" if prefix else name
                sub = _flatten(ch, sub_key)
                for sk, sv in sub.items():
                    if sk in out and out[sk] and sv:
                        out[sk] = f"{out[sk]}; {sv}"
                    else:
                        out[sk] = sv
        return out

    children = list(root)
    if not children:
        flat = _flatten(root)
        return [["Campo", "Valor"], *([[k, v] for k, v in flat.items()] or [[_strip_ns(root.tag), ""]])]

    records = [_flatten(ch) for ch in children]
    headers: list[str] = []
    seen: set[str] = set()
    for rec in records:
        for k in rec:
            if k not in seen:
                seen.add(k)
                headers.append(k)
    if not headers:
        return [[_strip_ns(ch.tag)] for ch in children]
    return [headers, *([[rec.get(h, "") for h in headers] for rec in records])]


# --- Word (.docx) ---

def word_to_html(source: Path, name: str) -> Path:
    """Convert a .docx document into a standalone HTML5 file."""
    word_dir = str(Path(__file__).resolve().parent.parent / "word")
    if word_dir not in sys.path:
        sys.path.insert(0, word_dir)
    import docx_viewer

    if source.suffix.lower() != ".docx":
        raise ValueError("selecione um arquivo .docx")
    preview = docx_viewer.render_docx_preview(source)
    return _write_utf8(name, ".html", preview["html"])


def word_to_txt(source: Path, name: str) -> Path:
    """Convert a .docx document into a UTF-8 plain-text file."""
    from docx import Document

    if source.suffix.lower() != ".docx":
        raise ValueError("selecione um arquivo .docx")
    doc = Document(str(source))
    parts: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            line = "\t".join(cell.text.replace("\n", " ").strip() for cell in row.cells)
            if line.strip():
                parts.append(line)
    return _write_utf8(name, ".txt", "\n\n".join(parts) + ("\n" if parts else ""))


def word_to_powerpoint(source: Path, name: str) -> Path:
    """Convert a .docx document into a .pptx presentation (headings start new slides, keeping tables & images)."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.table import Table
    from pptx import Presentation
    from pptx.util import Inches, Pt

    if source.suffix.lower() != ".docx":
        raise ValueError("selecione um arquivo .docx")
    doc = Document(str(source))
    slides_data: list[dict] = []
    cur_slide: dict = {"title": source.stem, "bullets": [], "tables": [], "images": []}

    def _push_slide() -> None:
        if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["images"] or slides_data or cur_slide["title"] != source.stem:
            slides_data.append(cur_slide.copy())

    for element in doc.iter_inner_content():
        if isinstance(element, Table):
            tbl = [[cell.text.replace("\n", " ").strip() for cell in row.cells] for row in element.rows]
            if tbl and any(any(c for c in r) for r in tbl):
                cur_slide["tables"].append(tbl)
            continue
        text = element.text.strip()
        style_name = (element.style.name or "").lower() if element.style else ""
        if text and (style_name.startswith("heading") or style_name == "title" or style_name.startswith("título")):
            if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["images"] or slides_data or cur_slide["title"] != source.stem:
                _push_slide()
                cur_slide = {"title": text, "bullets": [], "tables": [], "images": []}
            else:
                cur_slide["title"] = text
        elif text:
            cur_slide["bullets"].append(text)
        # Preserve embedded images in paragraphs
        for blip in element._p.iter(qn("a:blip")):
            rid = blip.get(qn("r:embed")) or blip.get(qn("r:link"))
            part = doc.part.related_parts.get(rid) if rid else None
            if part is not None:
                cur_slide["images"].append(part.blob)

    if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["images"] or not slides_data:
        slides_data.append(cur_slide)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    for sdata in slides_data:
        slide = prs.slides.add_slide(blank)
        tbox = slide.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11.7), Inches(0.95))
        tp = tbox.text_frame.paragraphs[0]
        tp.text = sdata["title"]
        tp.font.size = Pt(28)
        tp.font.bold = True
        y_cursor = 1.65
        bullets = sdata["bullets"]
        if bullets:
            b_height = 2.6 if (sdata["tables"] or sdata["images"]) else 5.0
            bbox = slide.shapes.add_textbox(Inches(0.8), Inches(y_cursor), Inches(11.7), Inches(b_height))
            tf = bbox.text_frame
            tf.word_wrap = True
            for idx, line in enumerate(bullets[:18]):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.text = f"• {line}" if len(bullets) > 1 else line
                p.font.size = Pt(16)
                p.space_after = Pt(6)
            y_cursor += min(b_height, 0.42 * min(len(bullets), 18) + 0.35)
        for tbl in sdata["tables"][:1]:
            cols = max(len(r) for r in tbl)
            rows_n = min(len(tbl), 10)
            shape_h = min(3.4, max(1.0, 0.42 * rows_n))
            tshape = slide.shapes.add_table(rows_n, cols, Inches(0.8), Inches(min(y_cursor, 4.1)), Inches(11.7), Inches(shape_h))
            for ri in range(rows_n):
                for ci in range(cols):
                    cell = tshape.table.cell(ri, ci)
                    cell.text = tbl[ri][ci] if ci < len(tbl[ri]) else ""
                    for cp in cell.text_frame.paragraphs:
                        for cr in cp.runs:
                            cr.font.size = Pt(12)
                            if ri == 0:
                                cr.font.bold = True
            y_cursor += shape_h + 0.25
        for img_bytes in sdata["images"][:1]:
            try:
                slide.shapes.add_picture(io.BytesIO(img_bytes), Inches(0.8), Inches(min(y_cursor, 4.0)), height=Inches(2.8))
            except Exception:
                pass

    with output_file(with_extension(name, ".pptx")) as (output, file):
        prs.save(file)
    return output


# --- PowerPoint (.pptx) ---

def _extract_pptx_slides(source: Path) -> list[dict]:
    from pptx import Presentation

    if source.suffix.lower() != ".pptx":
        raise ValueError("selecione um arquivo .pptx")
    prs = Presentation(str(source))
    slides_out: list[dict] = []
    for idx, slide in enumerate(prs.slides, start=1):
        texts: list[str] = []
        tables: list[list[list[str]]] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for p in shape.text_frame.paragraphs:
                    line = p.text.strip()
                    if line:
                        texts.append(line)
            if shape.has_table:
                tbl = [[cell.text.replace("\n", " ").strip() for cell in row.cells] for row in shape.table.rows]
                if tbl:
                    tables.append(tbl)
        notes = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        slides_out.append({"index": idx, "texts": texts, "tables": tables, "notes": notes})
    return slides_out


def powerpoint_to_html(source: Path, name: str) -> Path:
    """Convert a .pptx presentation into a faithful standalone HTML5 slide deck."""
    ppt_dir = str(Path(__file__).resolve().parent.parent / "powerpoint")
    if ppt_dir not in sys.path:
        sys.path.insert(0, ppt_dir)
    import pptx_viewer

    if source.suffix.lower() != ".pptx":
        raise ValueError("selecione um arquivo .pptx")
    preview = pptx_viewer.render_pptx_preview(source)
    return _write_utf8(name, ".html", preview["html"])


def powerpoint_to_markdown(source: Path, name: str) -> Path:
    """Convert a .pptx presentation into structured Markdown (one heading per slide)."""
    slides = _extract_pptx_slides(source)
    blocks: list[str] = [f"# {source.stem}", ""]
    for s in slides:
        title = s["texts"][0] if s["texts"] else f"Slide {s['index']}"
        body = s["texts"][1:] if len(s["texts"]) > 1 else []
        blocks.append(f"## Slide {s['index']}: {title}")
        blocks.append("")
        for line in body:
            blocks.append(f"- {line}")
        if body:
            blocks.append("")
        for tbl in s["tables"]:
            col_n = max(len(r) for r in tbl)
            hdr = tbl[0] + [""] * (col_n - len(tbl[0]))
            blocks.append("| " + " | ".join(hdr) + " |")
            blocks.append("| " + " | ".join("---" for _ in range(col_n)) + " |")
            for r in tbl[1:]:
                blocks.append("| " + " | ".join(r + [""] * (col_n - len(r))) + " |")
            blocks.append("")
        if s["notes"]:
            blocks.append(f"> **Notas:** {s['notes']}")
            blocks.append("")
    return _write_utf8(name, ".md", "\n".join(blocks).strip() + "\n")


def powerpoint_to_txt(source: Path, name: str) -> Path:
    """Convert a .pptx presentation into readable UTF-8 plain text."""
    slides = _extract_pptx_slides(source)
    blocks: list[str] = []
    for s in slides:
        lines = [f"=== Slide {s['index']} ==="]
        lines.extend(s["texts"])
        for tbl in s["tables"]:
            for r in tbl:
                lines.append("\t".join(r))
        if s["notes"]:
            lines.append(f"[Notas] {s['notes']}")
        blocks.append("\n".join(lines))
    return _write_utf8(name, ".txt", "\n\n".join(blocks) + ("\n" if blocks else ""))


def powerpoint_to_word(source: Path, name: str) -> Path:
    """Convert a .pptx presentation into a .docx document (one section per slide)."""
    from docx import Document

    slides = _extract_pptx_slides(source)
    doc = Document()
    for s in slides:
        title = s["texts"][0] if s["texts"] else f"Slide {s['index']}"
        doc.add_heading(f"Slide {s['index']}: {title}", level=1)
        for line in s["texts"][1:]:
            doc.add_paragraph(line)
        for tbl in s["tables"]:
            col_n = max(len(r) for r in tbl)
            t = doc.add_table(rows=len(tbl), cols=col_n)
            for ri, row in enumerate(tbl):
                for ci in range(col_n):
                    cell = t.cell(ri, ci)
                    cell.text = row[ci] if ci < len(row) else ""
                    if ri == 0 and cell.paragraphs and cell.paragraphs[0].runs:
                        cell.paragraphs[0].runs[0].bold = True
            _apply_docx_table_borders(t)
        if s["notes"]:
            p = doc.add_paragraph()
            run = p.add_run(f"Notas: {s['notes']}")
            run.italic = True
    with output_file(with_extension(name, ".docx")) as (output, file):
        doc.save(file)
    return output


# --- JSON (.json) ---

def json_to_csv(source: Path, name: str) -> Path:
    """Convert a .json file into a UTF-8 CSV file."""
    _data, tables = _parse_json_tables(source)
    _title, rows = tables[0]
    return _write_utf8(name, ".csv", _rows_to_csv_text(rows, delimiter=";"))


def json_to_xml(source: Path, name: str) -> Path:
    """Convert a .json file into well-formed, indented UTF-8 XML."""
    import xml.etree.ElementTree as ET

    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    root = ET.Element(_safe_xml_tag(source.stem or "dados"))
    if isinstance(data, dict):
        for k, v in data.items():
            _build_xml_node(ET, root, str(k), v)
    elif isinstance(data, list):
        _build_xml_node(ET, root, "item", data)
    else:
        root.text = "" if data is None else str(data)
    ET.indent(root, space="  ", level=0)
    rendered = ET.tostring(root, encoding="unicode", xml_declaration=True)
    return _write_utf8(name, ".xml", rendered + "\n")


def json_to_html(source: Path, name: str) -> Path:
    """Convert a .json file into a styled HTML table document."""
    _data, tables = _parse_json_tables(source)
    title, rows = tables[0]
    return _write_utf8(name, ".html", _rows_to_html_table_doc(title, rows))


def json_to_markdown(source: Path, name: str) -> Path:
    """Convert a .json file into a Markdown table document."""
    _data, tables = _parse_json_tables(source)
    title, rows = tables[0]
    return _write_utf8(name, ".md", _rows_to_markdown_table(title, rows))


def json_to_pdf(source: Path, name: str) -> Path:
    """Convert a .json file into a clean A4 PDF report."""
    _data, tables = _parse_json_tables(source)
    title, rows = tables[0]
    html_doc = _rows_to_html_table_doc(title, rows)
    pdf_bytes = _html_string_to_pdf_bytes(html_doc)
    with output_file(with_extension(name, ".pdf")) as (output, file):
        file.write(pdf_bytes)
    return output


# --- XML (.xml) ---

def xml_to_json(source: Path, name: str) -> Path:
    """Convert an .xml file into structured UTF-8 JSON (preserving attributes and repeated tags)."""
    _ET, root, _raw = _parse_xml_root(source)
    tag = root.tag.split("}", 1)[-1] if "}" in root.tag else root.tag
    payload = {tag: _xml_elem_to_obj(root)}
    return _write_utf8(name, ".json", json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def xml_to_csv(source: Path, name: str) -> Path:
    """Convert an .xml file into a flattened UTF-8 CSV table."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    return _write_utf8(name, ".csv", _rows_to_csv_text(rows, delimiter=";"))


def xml_to_excel(source: Path, name: str) -> Path:
    """Convert an .xml file into an .xlsx workbook."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    return save_tables([(source.stem or "Dados", rows)], output_name(name), "xlsx")


def xml_to_html(source: Path, name: str) -> Path:
    """Convert an .xml file into a styled HTML table document."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    return _write_utf8(name, ".html", _rows_to_html_table_doc(source.stem or "XML", rows))


def xml_to_txt(source: Path, name: str) -> Path:
    """Convert an .xml file into readable indented plain text."""
    ET, root, _raw = _parse_xml_root(source)
    _strip_xml_ws(root)
    ET.indent(root, space="  ", level=0)
    rendered = ET.tostring(root, encoding="unicode", xml_declaration=True)
    return _write_utf8(name, ".txt", rendered + "\n")


def xml_to_pdf(source: Path, name: str) -> Path:
    """Convert an .xml file into a clean A4 PDF report."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    html_doc = _rows_to_html_table_doc(source.stem or "XML", rows)
    pdf_bytes = _html_string_to_pdf_bytes(html_doc)
    with output_file(with_extension(name, ".pdf")) as (output, file):
        file.write(pdf_bytes)
    return output


# --- TXT (.txt) ---

def txt_to_html(source: Path, name: str) -> Path:
    """Convert a .txt file into a clean standalone HTML5 document."""
    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    inner = "\n".join(
        "<p>" + html_lib.escape(p).replace("\n", "<br>\n") + "</p>"
        for p in paragraphs
    ) or "<p></p>"
    html_doc = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(source.stem)}</title><style>"
        "body{max-width:780px;margin:32px auto;padding:0 20px;font:14px/1.65 'Segoe UI',Arial,sans-serif;color:#111827;background:#FFFFFF;}"
        "p{margin:0 0 12px;word-wrap:break-word;}"
        f"</style></head><body>{inner}</body></html>\n"
    )
    return _write_utf8(name, ".html", html_doc)


# --- Markdown (.md) ---

def markdown_to_txt(source: Path, name: str) -> Path:
    """Strip Markdown syntax cleanly and save as UTF-8 plain text."""
    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    out_lines: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if _FMT_MD_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            out_lines.append(line)
            continue
        cleaned = _CONV_MD_STRIP_IMG_RE.sub(r"\1", line)
        cleaned = _CONV_MD_STRIP_LINK_RE.sub(r"\1", cleaned)
        cleaned = _CONV_MD_STRIP_HEAD_RE.sub("", cleaned)
        cleaned = _CONV_MD_STRIP_QUOTE_RE.sub("", cleaned)
        cleaned = _CONV_MD_STRIP_EMPH_RE.sub(r"\2", cleaned)
        out_lines.append(cleaned)
    rendered = _CONV_MD_STRIP_HR_RE.sub("", "\n".join(out_lines))
    rendered = _CONV_MULTI_NL_RE.sub("\n\n", rendered).strip() + "\n"
    return _write_utf8(name, ".txt", rendered)


def markdown_to_powerpoint(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file into a .pptx deck (each #/## heading starts a slide, keeping tables)."""
    from pptx import Presentation
    from pptx.util import Inches, Pt

    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    slides_data: list[dict] = []
    cur_slide: dict = {"title": source.stem, "bullets": [], "tables": [], "quotes": [], "code": []}

    def _strip_inline(s: str) -> str:
        s = _CONV_MD_STRIP_LINK_RE.sub(r"\1", s)
        s = _CONV_MD_STRIP_EMPH_RE.sub(r"\2", s)
        return s.strip()

    for block in _parse_markdown_blocks(text):
        kind = block[0]
        if kind == "heading" and block[1] <= 2:
            if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["quotes"] or cur_slide["code"] or slides_data or cur_slide["title"] != source.stem:
                slides_data.append(cur_slide)
                cur_slide = {"title": _strip_inline(block[2]), "bullets": [], "tables": [], "quotes": [], "code": []}
            else:
                cur_slide["title"] = _strip_inline(block[2])
        elif kind == "heading":
            cur_slide["bullets"].append(_strip_inline(block[2]))
        elif kind == "hr":
            continue
        elif kind == "paragraph":
            cur_slide["bullets"].append(_strip_inline(block[1]))
        elif kind == "blockquote":
            if block[1].strip():
                cur_slide["quotes"].append(_strip_inline(block[1]))
        elif kind == "list":
            for item in block[2]:
                cur_slide["bullets"].append(_strip_inline(item))
        elif kind == "table" and block[1]:
            cur_slide["tables"].append([[_strip_inline(c) for c in r] for r in block[1]])
        elif kind == "code" and block[1].strip():
            cur_slide["code"].append(block[1])
    if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["quotes"] or cur_slide["code"] or not slides_data:
        slides_data.append(cur_slide)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    for sdata in slides_data:
        slide = prs.slides.add_slide(blank)
        tbox = slide.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11.7), Inches(0.95))
        tp = tbox.text_frame.paragraphs[0]
        tp.text = sdata["title"]
        tp.font.size = Pt(28)
        tp.font.bold = True
        y_cursor = 1.65
        bullets = sdata["bullets"]
        if bullets:
            b_h = 2.4 if (sdata["tables"] or sdata["code"]) else 4.2
            bbox = slide.shapes.add_textbox(Inches(0.8), Inches(y_cursor), Inches(11.7), Inches(b_h))
            tf = bbox.text_frame
            tf.word_wrap = True
            for idx, item in enumerate(bullets[:18]):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.text = f"• {item}" if len(bullets) > 1 else item
                p.font.size = Pt(16)
                p.space_after = Pt(6)
            y_cursor += min(b_h, 0.40 * min(len(bullets), 18) + 0.3)
        for q_text in sdata["quotes"][:2]:
            qb = slide.shapes.add_textbox(Inches(1.1), Inches(min(y_cursor, 5.6)), Inches(11.0), Inches(0.75))
            qp = qb.text_frame.paragraphs[0]
            qb.text_frame.word_wrap = True
            qp.text = f'“{q_text}”'
            qp.font.italic = True
            qp.font.size = Pt(15)
            y_cursor += 0.65
        for tbl in sdata["tables"][:1]:
            cols = max(len(r) for r in tbl)
            rows_n = min(len(tbl), 10)
            shape_h = min(2.8, max(0.9, 0.40 * rows_n))
            tshape = slide.shapes.add_table(rows_n, cols, Inches(0.8), Inches(min(y_cursor, 4.3)), Inches(11.7), Inches(shape_h))
            for ri in range(rows_n):
                for ci in range(cols):
                    cell = tshape.table.cell(ri, ci)
                    cell.text = tbl[ri][ci] if ci < len(tbl[ri]) else ""
                    for cp in cell.text_frame.paragraphs:
                        for cr in cp.runs:
                            cr.font.size = Pt(12)
                            if ri == 0:
                                cr.font.bold = True
            y_cursor += shape_h + 0.2
        for code_blk in sdata["code"][:1]:
            cb = slide.shapes.add_textbox(Inches(0.8), Inches(min(y_cursor, 5.5)), Inches(11.7), Inches(1.4))
            cb.text_frame.word_wrap = True
            cp = cb.text_frame.paragraphs[0]
            cp.text = code_blk
            cp.font.name = "Consolas"
            cp.font.size = Pt(12)

    with output_file(with_extension(name, ".pptx")) as (output, file):
        prs.save(file)
    return output


# --- HTML (.html / .htm) ---

def html_to_markdown(source: Path, name: str) -> Path:
    """Convert an HTML document into clean Markdown using the stdlib HTMLParser."""
    from html.parser import HTMLParser

    raw = _read_text_file(source)
    parts: list[str] = []
    skip_tags = {"script", "style", "head", "noscript", "svg"}
    state: dict = {
        "skip": 0,
        "href": None,
        "in_pre": False,
        "in_table": False,
        "rows": [],
        "row": None,
        "cell": None,
    }

    class _MdParser(HTMLParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            t = tag.lower()
            ad = dict(attrs)
            if t in skip_tags:
                state["skip"] += 1
                return
            if state["skip"]:
                return
            if t == "table":
                state["in_table"] = True
                state["rows"] = []
                return
            if state["in_table"]:
                if t == "tr":
                    state["row"] = []
                elif t in ("td", "th"):
                    state["cell"] = []
                elif t == "br" and state["cell"] is not None:
                    state["cell"].append(" ")
                elif t in ("strong", "b") and state["cell"] is not None:
                    state["cell"].append("**")
                elif t in ("em", "i") and state["cell"] is not None:
                    state["cell"].append("*")
                return
            if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
                parts.append(f"\n\n{'#' * int(t[1])} ")
            elif t in ("p", "div", "section", "article"):
                parts.append("\n\n")
            elif t == "br":
                parts.append("\n")
            elif t == "hr":
                parts.append("\n\n---\n\n")
            elif t in ("ul", "ol"):
                parts.append("\n\n")
            elif t == "li":
                parts.append("\n- ")
            elif t == "blockquote":
                parts.append("\n\n> ")
            elif t == "pre":
                state["in_pre"] = True
                parts.append("\n\n```\n")
            elif t == "code" and not state["in_pre"]:
                parts.append("`")
            elif t in ("strong", "b"):
                parts.append("**")
            elif t in ("em", "i"):
                parts.append("*")
            elif t == "a":
                state["href"] = ad.get("href")
                parts.append("[")
            elif t == "img":
                alt = ad.get("alt") or ""
                src = ad.get("src") or ""
                if src:
                    parts.append(f"![{alt}]({src})")

        def handle_endtag(self, tag: str) -> None:
            t = tag.lower()
            if t in skip_tags and state["skip"] > 0:
                state["skip"] -= 1
                return
            if state["skip"]:
                return
            if t == "table" and state["in_table"]:
                table_md = _markdown_table(state["rows"])
                if table_md:
                    parts.append(f"\n\n{table_md}\n\n")
                state["in_table"] = False
                state["rows"] = []
                state["row"] = None
                state["cell"] = None
                return
            if state["in_table"]:
                if t in ("strong", "b") and state["cell"] is not None:
                    state["cell"].append("**")
                elif t in ("em", "i") and state["cell"] is not None:
                    state["cell"].append("*")
                elif t in ("td", "th") and state["row"] is not None and state["cell"] is not None:
                    state["row"].append("".join(state["cell"]).strip())
                    state["cell"] = None
                elif t == "tr" and state["row"] is not None:
                    if any(c.strip() for c in state["row"]):
                        state["rows"].append(state["row"])
                    state["row"] = None
                return
            if t in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "ul", "ol", "blockquote"):
                parts.append("\n\n")
            elif t == "pre":
                state["in_pre"] = False
                parts.append("\n```\n\n")
            elif t == "code" and not state["in_pre"]:
                parts.append("`")
            elif t in ("strong", "b"):
                parts.append("**")
            elif t in ("em", "i"):
                parts.append("*")
            elif t == "a":
                href = state["href"] or ""
                state["href"] = None
                parts.append(f"]({href})" if href else "]")

        def handle_data(self, data: str) -> None:
            if state["skip"]:
                return
            if state["in_table"]:
                if state["cell"] is not None:
                    text = _CONV_HTML_WS_RE.sub(" ", data)
                    if text:
                        state["cell"].append(text)
                return
            if state["in_pre"]:
                parts.append(data)
            else:
                text = _CONV_HTML_WS_RE.sub(" ", data)
                if not text:
                    return
                if not text.strip():
                    if parts and not parts[-1].endswith(("\n", " ")):
                        parts.append(" ")
                    return
                if parts and parts[-1].endswith(("\n", " ")):
                    text = text.lstrip(" ")
                parts.append(text)

    parser = _MdParser(convert_charrefs=True)
    parser.feed(raw)
    parser.close()
    rendered = _CONV_MULTI_NL_RE.sub("\n\n", "".join(parts)).strip() + "\n"
    return _write_utf8(name, ".md", rendered)


def html_to_txt(source: Path, name: str) -> Path:
    """Convert an HTML document into clean UTF-8 plain text."""
    from html.parser import HTMLParser

    raw = _read_text_file(source)
    parts: list[str] = []
    skip_tags = {"script", "style", "head", "noscript", "svg"}
    block_tags = {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "br", "hr"}
    skip_depth = 0

    class _TxtParser(HTMLParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            nonlocal skip_depth
            t = tag.lower()
            if t in skip_tags:
                skip_depth += 1
            elif not skip_depth and t in block_tags:
                parts.append("\n")

        def handle_endtag(self, tag: str) -> None:
            nonlocal skip_depth
            t = tag.lower()
            if t in skip_tags and skip_depth > 0:
                skip_depth -= 1
            elif not skip_depth and t in block_tags:
                parts.append("\n")

        def handle_data(self, data: str) -> None:
            if not skip_depth:
                text = _CONV_HTML_WS_RE.sub(" ", data).strip()
                if text:
                    parts.append(text + " ")

    parser = _TxtParser(convert_charrefs=True)
    parser.feed(raw)
    parser.close()
    lines = [ln.strip() for ln in "".join(parts).splitlines()]
    rendered = _CONV_MULTI_NL_RE.sub("\n\n", "\n".join(lines)).strip() + "\n"
    return _write_utf8(name, ".txt", rendered)
