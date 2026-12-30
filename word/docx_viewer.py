"""Render Word (.docx) documents into self-contained HTML pages for the in-app viewer."""

import base64
import html as html_lib
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run

_ALIGN_CSS = {
    WD_ALIGN_PARAGRAPH.LEFT: "left",
    WD_ALIGN_PARAGRAPH.CENTER: "center",
    WD_ALIGN_PARAGRAPH.RIGHT: "right",
    WD_ALIGN_PARAGRAPH.JUSTIFY: "justify",
}

_HIGHLIGHT_CSS = {
    "YELLOW": "#fef08a",
    "GREEN": "#bbf7d0",
    "CYAN": "#a5f3fc",
    "MAGENTA": "#f5d0fe",
    "BLUE": "#bfdbfe",
    "RED": "#fecaca",
    "DARK_BLUE": "#93c5fd",
    "DARK_CYAN": "#67e8f9",
    "DARK_GREEN": "#86efac",
    "DARK_MAGENTA": "#e9d5ff",
    "DARK_RED": "#fca5a5",
    "DARK_YELLOW": "#fde047",
    "DARK_GRAY": "#d1d5db",
    "LIGHT_GRAY": "#e5e7eb",
}


_SAFE_LINK_RE = re.compile(r"^(?:https?://|mailto:)", re.I)


def _heading_tag(style_name: str) -> str | None:
    lowered = style_name.strip().casefold()
    if lowered in ("title", "título"):
        return "h1"
    if lowered in ("subtitle", "subtítulo"):
        return "h2"
    for prefix in ("heading ", "título "):
        if lowered.startswith(prefix):
            token = lowered[len(prefix) :].strip().split()[0]
            if token.isdigit():
                level = max(1, min(6, int(token)))
                return f"h{level}"
    return None


def _pt_value(length, default: float | None = None) -> float | None:
    if length is None:
        return default
    try:
        return float(length.pt)
    except AttributeError:
        return default


def _image_data_url(part, rid: str) -> str | None:
    rel = part.rels.get(rid)
    if rel is None or rel.is_external:
        return None
    target = rel.target_part
    content_type = getattr(target, "content_type", "") or "image/png"
    if not content_type.startswith("image/"):
        return None
    encoded = base64.b64encode(target.blob).decode("ascii")
    return f"data:{content_type};base64,{encoded}"


def _run_images_html(run_el, part) -> list[str]:
    out: list[str] = []
    for drawing in run_el.iter(qn("w:drawing")):
        width_px = None
        for extent in drawing.iter(qn("wp:extent")):
            cx = extent.get("cx")
            if cx and cx.isdigit():
                width_px = max(12, round(int(cx) / 9525))
                break
        for blip in drawing.iter(qn("a:blip")):
            rid = blip.get(qn("r:embed")) or blip.get(qn("r:link"))
            if not rid:
                continue
            src = _image_data_url(part, rid)
            if src:
                style = f"width:{width_px}px;max-width:100%;height:auto;" if width_px else "max-width:100%;height:auto;"
                out.append(f'<img src="{src}" alt="" style="{style}">')
    for imagedata in run_el.iter("{urn:schemas-microsoft-com:vml}imagedata"):
        rid = imagedata.get(qn("r:id"))
        if not rid:
            continue
        src = _image_data_url(part, rid)
        if src:
            out.append(f'<img src="{src}" alt="" style="max-width:100%;height:auto;">')
    return out


def _run_style_css(run: Run) -> str:
    styles: list[str] = []
    if run.bold:
        styles.append("font-weight:700")
    if run.italic:
        styles.append("font-style:italic")
    decorations: list[str] = []
    if run.underline:
        decorations.append("underline")
    if run.font.strike:
        decorations.append("line-through")
    if decorations:
        styles.append(f"text-decoration:{' '.join(decorations)}")
    if run.font.name:
        safe_font = re.sub(r"[^A-Za-z0-9 ,\-]", "", run.font.name)
        if safe_font:
            styles.append(f"font-family:'{safe_font}',sans-serif")
    size_pt = _pt_value(run.font.size)
    if size_pt:
        styles.append(f"font-size:{size_pt:.1f}pt")
    if run.font.color and run.font.color.rgb:
        styles.append(f"color:#{run.font.color.rgb}")
    if run.font.highlight_color:
        bg = _HIGHLIGHT_CSS.get(run.font.highlight_color.name)
        if bg:
            styles.append(f"background:{bg}")
    return ";".join(styles)


def _format_run_html(run_el, paragraph: Paragraph, part, page_num: int, total_pages: int) -> tuple[str, bool]:
    """Return HTML for one ``w:r`` element and whether it ended with an explicit page break."""
    run = Run(run_el, paragraph)
    style = _run_style_css(run)
    has_page_break = False
    pieces: list[str] = []

    for child in run_el:
        tag = child.tag
        if tag == qn("w:t") or tag == qn("w:delText"):
            if child.text:
                escaped = html_lib.escape(child.text)
                pieces.append(f'<span style="{style}">{escaped}</span>' if style else escaped)
        elif tag == qn("w:tab"):
            pieces.append('<span style="display:inline-block;width:24px;"></span>')
        elif tag == qn("w:br"):
            if child.get(qn("w:type")) == "page":
                has_page_break = True
            else:
                pieces.append("<br>")
        elif tag in (qn("w:drawing"), qn("w:pict")):
            pieces.extend(_run_images_html(child, part))
        elif tag == qn("w:instrText"):
            instr = (child.text or "").strip().upper()
            if instr.startswith("PAGE"):
                val = str(page_num)
                pieces.append(f'<span style="{style}">{val}</span>' if style else val)
            elif instr.startswith("NUMPAGES"):
                val = str(total_pages)
                pieces.append(f'<span style="{style}">{val}</span>' if style else val)

    return "".join(pieces), has_page_break


def _list_marker(paragraph: Paragraph, counters: dict[tuple[int, int], int]) -> tuple[str, int] | None:
    ppr = paragraph._p.pPr
    if ppr is None:
        return None
    num_pr = ppr.find(qn("w:numPr"))
    if num_pr is None:
        return None
    ilvl_el = num_pr.find(qn("w:ilvl"))
    num_id_el = num_pr.find(qn("w:numId"))
    ilvl = int(ilvl_el.get(qn("w:val"), "0")) if ilvl_el is not None else 0
    num_id = int(num_id_el.get(qn("w:val"), "0")) if num_id_el is not None else 0
    if num_id == 0:
        return None

    style_name = (paragraph.style.name if paragraph.style else "").casefold()
    is_ordered = "number" in style_name or "numerad" in style_name
    if not is_ordered and not ("bullet" in style_name or "marcador" in style_name):
        try:
            numbering = paragraph.part.numbering_part.numbering_definitions._numbering
            num_el = numbering.find(f".//w:num[@w:numId='{num_id}']", numbering.nsmap)
            if num_el is not None:
                abs_ref = num_el.find(qn("w:abstractNumId"))
                if abs_ref is not None:
                    abs_id = abs_ref.get(qn("w:val"))
                    abs_el = numbering.find(f".//w:abstractNum[@w:abstractNumId='{abs_id}']", numbering.nsmap)
                    if abs_el is not None:
                        lvl_el = abs_el.find(f".//w:lvl[@w:ilvl='{ilvl}']", numbering.nsmap)
                        fmt_el = lvl_el.find(qn("w:numFmt")) if lvl_el is not None else None
                        if fmt_el is not None and fmt_el.get(qn("w:val")) in ("decimal", "lowerLetter", "upperLetter", "lowerRoman", "upperRoman"):
                            is_ordered = True
        except Exception:
            pass

    if is_ordered:
        key = (num_id, ilvl)
        counters[key] = counters.get(key, 0) + 1
        return f"{counters[key]}.", ilvl
    return "•", ilvl


def _paragraph_html(
    paragraph: Paragraph,
    *,
    page_num: int = 1,
    total_pages: int = 1,
    list_counters: dict[tuple[int, int], int] | None = None,
) -> tuple[str, bool]:
    if list_counters is None:
        list_counters = {}
    part = paragraph.part
    has_page_break = False
    inline_parts: list[str] = []

    for child in paragraph._p:
        tag = child.tag
        if tag == qn("w:r"):
            html_piece, brk = _format_run_html(child, paragraph, part, page_num, total_pages)
            inline_parts.append(html_piece)
            if brk:
                has_page_break = True
        elif tag == qn("w:hyperlink"):
            rid = child.get(qn("r:id"))
            rel = part.rels.get(rid) if rid else None
            href = rel.target_ref if (rel is not None and rel.is_external) else ""
            inner: list[str] = []
            for sub in child:
                if sub.tag == qn("w:r"):
                    piece, brk = _format_run_html(sub, paragraph, part, page_num, total_pages)
                    inner.append(piece)
                    if brk:
                        has_page_break = True
            inner_html = "".join(inner)
            if _SAFE_LINK_RE.match(href):
                inline_parts.append(
                    f'<a href="{html_lib.escape(href, quote=True)}" target="_blank" rel="noopener">{inner_html}</a>'
                )
            else:
                inline_parts.append(f'<span class="doc-link">{inner_html}</span>')
        elif tag == qn("w:fldSimple"):
            instr = (child.get(qn("w:instr")) or "").strip().upper()
            if instr.startswith("PAGE"):
                inline_parts.append(str(page_num))
            elif instr.startswith("NUMPAGES"):
                inline_parts.append(str(total_pages))
            else:
                for sub in child:
                    if sub.tag == qn("w:r"):
                        piece, _brk = _format_run_html(sub, paragraph, part, page_num, total_pages)
                        inline_parts.append(piece)

    content = "".join(inline_parts)
    if not content and not has_page_break:
        content = "&nbsp;"

    styles: list[str] = []
    align = _ALIGN_CSS.get(paragraph.alignment)
    if align:
        styles.append(f"text-align:{align}")
    fmt = paragraph.paragraph_format
    left_pt = _pt_value(fmt.left_indent)
    if left_pt and left_pt > 0:
        styles.append(f"margin-left:{left_pt:.1f}pt")
    before_pt = _pt_value(fmt.space_before)
    if before_pt is not None and before_pt > 0:
        styles.append(f"margin-top:{before_pt:.1f}pt")
    after_pt = _pt_value(fmt.space_after)
    if after_pt is not None and after_pt >= 0:
        styles.append(f"margin-bottom:{after_pt:.1f}pt")

    style_name = paragraph.style.name if paragraph.style else ""
    heading = _heading_tag(style_name)
    marker = None if heading else _list_marker(paragraph, list_counters)
    if marker is not None:
        symbol, ilvl = marker
        indent_pt = max(14.0, (ilvl + 1) * 16.0)
        if not left_pt:
            styles.append(f"margin-left:{indent_pt:.1f}pt")
        styles.append("display:flex;gap:6pt;align-items:baseline")
        content = f'<span class="list-marker">{html_lib.escape(symbol)}</span><span>{content}</span>'
        tag_name = "p"
    else:
        tag_name = heading or "p"

    style_attr = f' style="{";".join(styles)}"' if styles else ""
    return f"<{tag_name}{style_attr}>{content}</{tag_name}>", has_page_break


def _cell_fill_css(cell) -> str:
    tcpr = cell._tc.tcPr
    if tcpr is None:
        return ""
    shd = tcpr.find(qn("w:shd"))
    if shd is None:
        return ""
    fill = (shd.get(qn("w:fill")) or "").strip()
    if re.fullmatch(r"[0-9A-Fa-f]{6}", fill) and fill.lower() != "auto":
        return f"background:#{fill};"
    return ""


def _table_html(table: Table, page_num: int, total_pages: int) -> str:
    rows = table.rows
    if not rows:
        return ""
    n_rows = len(rows)
    seen_tcs: set = set()
    rows_html: list[str] = []

    for r_idx, row in enumerate(rows):
        cells = row.cells
        n_cols = len(cells)
        tds: list[str] = []
        for c_idx, cell in enumerate(cells):
            tc = cell._tc
            if tc in seen_tcs:
                continue
            seen_tcs.add(tc)

            colspan = 1
            while c_idx + colspan < n_cols and cells[c_idx + colspan]._tc is tc:
                colspan += 1
            rowspan = 1
            while r_idx + rowspan < n_rows and c_idx < len(rows[r_idx + rowspan].cells) and rows[r_idx + rowspan].cells[c_idx]._tc is tc:
                rowspan += 1

            inner_parts: list[str] = []
            list_counters: dict[tuple[int, int], int] = {}
            for item in cell.iter_inner_content():
                if isinstance(item, Table):
                    inner_parts.append(_table_html(item, page_num, total_pages))
                else:
                    p_html, _brk = _paragraph_html(
                        item, page_num=page_num, total_pages=total_pages, list_counters=list_counters,
                    )
                    inner_parts.append(p_html)
            inner_html = "".join(inner_parts) or "<p>&nbsp;</p>"
            attrs: list[str] = []
            if colspan > 1:
                attrs.append(f'colspan="{colspan}"')
            if rowspan > 1:
                attrs.append(f'rowspan="{rowspan}"')
            fill = _cell_fill_css(cell)
            if fill:
                attrs.append(f'style="{fill}"')
            attr_str = (" " + " ".join(attrs)) if attrs else ""
            tds.append(f"<td{attr_str}>{inner_html}</td>")
        rows_html.append(f"<tr>{''.join(tds)}</tr>")

    return f'<table class="doc-table"><tbody>{"".join(rows_html)}</tbody></table>'


def _container_html(container, page_num: int, total_pages: int) -> str:
    if container is None:
        return ""
    parts: list[str] = []
    list_counters: dict[tuple[int, int], int] = {}
    for item in container.iter_inner_content():
        if isinstance(item, Table):
            parts.append(_table_html(item, page_num, total_pages))
        else:
            p_html, _brk = _paragraph_html(
                item, page_num=page_num, total_pages=total_pages, list_counters=list_counters,
            )
            parts.append(p_html)
    joined = "".join(parts).strip()
    return "" if joined in ("<p>&nbsp;</p>", "") else joined


def render_docx_preview(source: Path) -> dict:
    """Convert a ``.docx`` file into paginated self-contained HTML for the in-app viewer."""
    if source.suffix.lower() != ".docx":
        raise ValueError("somente arquivos .docx são suportados no visualizador interno")

    document = Document(source)
    section = document.sections[0] if document.sections else None
    page_w_pt = _pt_value(getattr(section, "page_width", None), 595.0) or 595.0
    page_h_pt = _pt_value(getattr(section, "page_height", None), 842.0) or 842.0
    margin_top = _pt_value(getattr(section, "top_margin", None), 54.0) or 54.0
    margin_bottom = _pt_value(getattr(section, "bottom_margin", None), 54.0) or 54.0
    margin_left = _pt_value(getattr(section, "left_margin", None), 60.0) or 60.0
    margin_right = _pt_value(getattr(section, "right_margin", None), 60.0) or 60.0

    pages_blocks: list[list[tuple[str, object]]] = [[]]
    for item in document.iter_inner_content():
        if isinstance(item, Paragraph):
            if item.paragraph_format.page_break_before and pages_blocks[-1]:
                pages_blocks.append([])
            pages_blocks[-1].append(("p", item))
            has_explicit_break = any(
                br.get(qn("w:type")) == "page" for br in item._p.iter(qn("w:br"))
            )
            if has_explicit_break:
                pages_blocks.append([])
        else:
            pages_blocks[-1].append(("t", item))

    if len(pages_blocks) > 1 and not pages_blocks[-1]:
        pages_blocks.pop()

    total_pages = max(1, len(pages_blocks))
    px_scale = 1.15
    w_px = round(page_w_pt * px_scale)
    h_px = round(page_h_pt * px_scale)
    pt_px = round(margin_top * px_scale)
    pb_px = round(margin_bottom * px_scale)
    pl_px = round(margin_left * px_scale)
    pr_px = round(margin_right * px_scale)

    page_articles: list[str] = []
    list_counters: dict[tuple[int, int], int] = {}
    for page_num, blocks in enumerate(pages_blocks, start=1):
        body_parts: list[str] = []
        for kind, obj in blocks:
            if kind == "p":
                p_html, _brk = _paragraph_html(
                    obj, page_num=page_num, total_pages=total_pages, list_counters=list_counters,
                )
                body_parts.append(p_html)
            else:
                body_parts.append(_table_html(obj, page_num, total_pages))

        header_html = ""
        footer_html = ""
        if section is not None:
            hdr_part = section.first_page_header if (page_num == 1 and section.different_first_page_header_footer) else section.header
            ftr_part = section.first_page_footer if (page_num == 1 and section.different_first_page_header_footer) else section.footer
            header_html = _container_html(hdr_part, page_num, total_pages)
            footer_html = _container_html(ftr_part, page_num, total_pages)

        body_html = "".join(body_parts) or "<p>&nbsp;</p>"
        header_block = f'<header class="word-header">{header_html}</header>' if header_html else ""
        footer_block = f'<footer class="word-footer">{footer_html}</footer>' if footer_html else ""
        page_articles.append(
            f'<article class="word-page" style="width:{w_px}px;min-height:{h_px}px;'
            f'padding:{pt_px}px {pr_px}px {pb_px}px {pl_px}px;">'
            f'{header_block}<div class="word-body">{body_html}</div>{footer_block}</article>'
        )

    doc_html = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:12px;background:#16171C;color:#1A1C23;"
        "font:10.5pt/1.45 'Segoe UI',Calibri,Arial,sans-serif;}"
        ".word-canvas{display:flex;flex-direction:column;align-items:center;gap:14px;}"
        ".word-page{box-sizing:border-box;display:flex;flex-direction:column;background:#FFFFFF;"
        "color:#1A1C23;box-shadow:0 6px 24px rgba(0,0,0,.45);border-radius:3px;}"
        ".word-body{flex:1;}"
        ".word-header,.word-footer{color:#525866;font-size:9pt;}"
        ".word-header{padding-bottom:8px;margin-bottom:8px;border-bottom:1px solid #ECEEF2;}"
        ".word-footer{padding-top:8px;margin-top:12px;border-top:1px solid #ECEEF2;}"
        "p{margin:0 0 6pt 0;word-wrap:break-word;overflow-wrap:anywhere;}"
        "h1,h2,h3,h4,h5,h6{margin:10pt 0 5pt 0;color:#111827;line-height:1.25;}"
        "h1{font-size:18pt;}h2{font-size:14pt;}h3{font-size:12pt;}"
        ".list-marker{flex:none;color:#374151;font-weight:600;}"
        ".doc-table{width:100%;border-collapse:collapse;margin:8pt 0;table-layout:auto;}"
        ".doc-table td{border:1px solid #CBD5E1;padding:5px 7px;vertical-align:top;word-wrap:break-word;}"
        ".doc-table td p:last-child{margin-bottom:0;}"
        ".doc-link,a{color:#2563EB;text-decoration:underline;}"
        "img{max-width:100%;height:auto;display:inline-block;}"
        "</style></head><body><div class='word-canvas'>"
        + "".join(page_articles)
        + "</div></body></html>"
    )
    return {
        "html": doc_html,
        "page_count": total_pages,
        "name": source.name,
        "viewer_width": w_px + 64,
    }


def render_docx_sections(source: Path, split_mode: str = "Automático") -> dict:
    """Render each logical section of a ``.docx`` as standalone HTML for the interactive organizer."""
    import docx_operations

    if source.suffix.lower() != ".docx":
        raise ValueError("O organizador visual suporta apenas documentos .docx.")

    document = Document(source)
    raw_sections = docx_operations._docx_sections(document, split_mode)
    total_sections = max(1, len(raw_sections))
    w_px = 684

    sections_out: list[dict] = []
    for idx, elements in enumerate(raw_sections, start=1):
        list_counters: dict[tuple[str, int], int] = {}
        body_parts: list[str] = []
        title_text = ""
        snippet_text = ""
        for elem in elements:
            if elem.tag == qn("w:p"):
                p = Paragraph(elem, document)
                raw_t = (p.text or "").strip()
                if raw_t:
                    if not title_text:
                        title_text = raw_t[:54]
                    elif not snippet_text:
                        snippet_text = raw_t[:90]
                p_html, _brk = _paragraph_html(
                    p, page_num=idx, total_pages=total_sections, list_counters=list_counters,
                )
                body_parts.append(p_html)
            elif elem.tag == qn("w:tbl"):
                t = Table(elem, document)
                body_parts.append(_table_html(t, idx, total_sections))
                if not snippet_text:
                    snippet_text = "(Tabela)"

        body_html = "".join(body_parts) or "<p>&nbsp;</p>"
        doc_html = (
            "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
            "html,body{margin:0;padding:12px;background:#16171C;color:#1A1C23;"
            "font:10.5pt/1.45 'Segoe UI',Calibri,Arial,sans-serif;"
            "scrollbar-width:thin;scrollbar-color:#3F4452 transparent;}"
            "::-webkit-scrollbar{width:7px;height:7px;}"
            "::-webkit-scrollbar-track{background:transparent;}"
            "::-webkit-scrollbar-thumb{background:#3F4452;border-radius:999px;}"
            "::-webkit-scrollbar-thumb:hover{background:#52586A;}"
            ".word-canvas{display:flex;justify-content:center;}"
            f".word-page{{box-sizing:border-box;width:{w_px}px;max-width:100%;min-height:420px;"
            "padding:28px 34px;background:#FFFFFF;color:#1A1C23;box-shadow:0 6px 24px rgba(0,0,0,.45);border-radius:4px;}"
            "p{margin:0 0 6pt 0;word-wrap:break-word;overflow-wrap:anywhere;}"
            "h1,h2,h3,h4,h5,h6{margin:10pt 0 5pt 0;color:#111827;line-height:1.25;}"
            "h1{font-size:17pt;}h2{font-size:13.5pt;}h3{font-size:11.5pt;}"
            ".list-marker{flex:none;color:#374151;font-weight:600;}"
            ".doc-table{width:100%;border-collapse:collapse;margin:8pt 0;}"
            ".doc-table td{border:1px solid #CBD5E1;padding:5px 7px;vertical-align:top;word-wrap:break-word;}"
            ".doc-link,a{color:#2563EB;text-decoration:underline;}"
            "img{max-width:100%;height:auto;display:inline-block;}"
            f"</style></head><body><div class='word-canvas'><article class='word-page'>{body_html}</article></div></body></html>"
        )
        sections_out.append({
            "index": idx,
            "title": title_text or f"Seção {idx}",
            "summary": snippet_text,
            "html": doc_html,
        })

    return {
        "name": source.name,
        "section_count": len(sections_out),
        "split_mode": split_mode,
        "sections": sections_out,
    }
