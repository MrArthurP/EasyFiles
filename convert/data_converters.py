"""JSON, XML, TXT, Markdown, and HTML cross-format converters."""

import csv
import html as html_lib
import io
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _d in (_ROOT / "main", _ROOT / "convert"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from downloads import output_file, output_name, with_extension  # noqa: E402
from extraction import save_tables  # noqa: E402
from formatters import _FMT_MD_FENCE_RE, _XML_ENTITY_DECL_RE, _read_text_file, _strip_xml_ws  # noqa: E402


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
    from conversions import _json_rows_to_table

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
    from conversions import _html_string_to_pdf_bytes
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
    from conversions import _html_string_to_pdf_bytes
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

    from conversions import _parse_markdown_blocks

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
                from conversions import _markdown_table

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

