"""Text and structured-data formatters (JSON, XML, HTML, CSV, Markdown, TXT)."""

import codecs
import csv
import html as html_lib
import io
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

_MAIN_DIR = str(Path(__file__).resolve().parent.parent / "main")
if _MAIN_DIR not in sys.path:
    sys.path.insert(0, _MAIN_DIR)

from downloads import output_file, with_extension  # noqa: E402

_MULTI_BLANK_LINE_RE = re.compile(r"\n{3,}")


def _detect_csv_delimiter(sample: str, suffix: str) -> str:
    if suffix == ".tsv":
        return "\t"
    try:
        dialect = csv.Sniffer().sniff(sample[:4096], delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        counts = [(sample.count(sep), sep) for sep in (";", ",", "\t", "|")]
        best_count, best_sep = max(counts, key=lambda item: item[0])
        return best_sep if best_count > 0 else ","


def _read_text_file(source: Path) -> str:
    raw = source.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


_MD_TABLE_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")


def _split_md_table_row(line: str, *, unescape_pipes: bool = True) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    if unescape_pipes:
        return [cell.replace(r"\|", "|").strip() for cell in _MD_TABLE_CELL_SPLIT_RE.split(stripped)]
    return [cell.strip() for cell in _MD_TABLE_CELL_SPLIT_RE.split(stripped)]


def format_json(source: Path, name: str, mode: str = "Formatar (indentado)") -> Path:
    """Format (pretty-print) or minify a .json file cleanly."""
    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    if mode == "Minificar (compacto)":
        rendered = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    else:
        rendered = json.dumps(data, ensure_ascii=False, indent=2)
    with output_file(with_extension(name, ".json")) as (output, file):
        file.write((rendered + "\n").encode("utf-8"))
    return output


_XML_ENTITY_DECL_RE = re.compile(r"<!\s*ENTITY\b", re.IGNORECASE)
_HTML_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
_HTML_RAW_PRESERVE_TAGS = frozenset({"pre", "textarea", "script", "style"})
_HTML_COMMENT_WS_RE = re.compile(r"\s+")
_FMT_MD_FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})")
_FMT_MD_HEADING_RE = re.compile(r"^#{1,6}\s+")
_FMT_MD_UL_RE = re.compile(r"^(\s*)([-*+])(\s+)(.*)$")
_FMT_MD_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")


def _strip_xml_ws(elem) -> None:
    if elem.text is not None and not elem.text.strip():
        elem.text = None
    if elem.tail is not None and not elem.tail.strip():
        elem.tail = None
    for child in elem:
        _strip_xml_ws(child)


def format_xml(source: Path, name: str, mode: str = "Formatar (indentado)") -> Path:
    """Validate and format (pretty-print) or minify an .xml file cleanly."""
    import xml.etree.ElementTree as ET

    text = _read_text_file(source)
    if _XML_ENTITY_DECL_RE.search(text):
        raise ValueError("XML não suportado: declarações <!ENTITY> não são permitidas por segurança")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc

    _strip_xml_ws(root)
    if mode != "Minificar (compacto)":
        ET.indent(root, space="  ", level=0)
    rendered = ET.tostring(root, encoding="unicode", xml_declaration=True)
    with output_file(with_extension(name, ".xml")) as (output, file):
        file.write((rendered + "\n").encode("utf-8"))
    return output


def _format_html_attrs(attrs: list[tuple[str, str | None]]) -> str:
    parts: list[str] = []
    for k, v in attrs:
        if v is None:
            parts.append(k)
        else:
            parts.append(f'{k}="{html_lib.escape(v, quote=True)}"')
    return (" " + " ".join(parts)) if parts else ""


def format_html(source: Path, name: str, mode: str = "Formatar (indentado)") -> Path:
    """Format (indent) or minify an .html/.htm file preserving raw blocks (<pre>, <script>, <style>)."""
    from html.parser import HTMLParser

    text = _read_text_file(source)
    minify = mode == "Minificar (compacto)"
    out: list[str] = []
    state = {"depth": 0, "raw_depth": 0}

    class _FmtParser(HTMLParser):
        def _indent(self) -> str:
            return "  " * max(0, state["depth"])

        def handle_decl(self, decl: str) -> None:
            token = f"<!{decl.strip()}>"
            out.append(token if minify else f"{token}\n")

        def handle_comment(self, data: str) -> None:
            if minify:
                if data.lstrip().startswith("[if "):
                    out.append(f"<!--{data}-->")
                return
            out.append(f"{self._indent()}<!--{data}-->\n")

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            t = tag.lower()
            token = f"<{t}{_format_html_attrs(attrs)}>"
            if minify:
                out.append(token)
            elif state["raw_depth"] > 0:
                out.append(token)
            else:
                out.append(f"{self._indent()}{token}\n")
            if t in _HTML_RAW_PRESERVE_TAGS:
                state["raw_depth"] += 1
            if t not in _HTML_VOID_TAGS:
                state["depth"] += 1

        def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            t = tag.lower()
            token = f"<{t}{_format_html_attrs(attrs)} />" if not minify else f"<{t}{_format_html_attrs(attrs)}>"
            if minify or state["raw_depth"] > 0:
                out.append(token)
            else:
                out.append(f"{self._indent()}{token}\n")

        def handle_endtag(self, tag: str) -> None:
            t = tag.lower()
            if t in _HTML_VOID_TAGS:
                return
            was_raw = state["raw_depth"] > 0
            if t in _HTML_RAW_PRESERVE_TAGS and state["raw_depth"] > 0:
                state["raw_depth"] -= 1
            if state["depth"] > 0:
                state["depth"] -= 1
            token = f"</{t}>"
            if minify or (was_raw and state["raw_depth"] > 0):
                out.append(token)
            else:
                out.append(f"{self._indent()}{token}\n")

        def handle_data(self, data: str) -> None:
            if state["raw_depth"] > 0:
                out.append(data)
                return
            if minify:
                collapsed = _HTML_COMMENT_WS_RE.sub(" ", data)
                if collapsed.strip():
                    out.append(collapsed)
                return
            stripped = data.strip()
            if not stripped:
                return
            for line in stripped.splitlines():
                clean_line = line.strip()
                if clean_line:
                    out.append(f"{self._indent()}{clean_line}\n")

        def handle_entityref(self, name_ref: str) -> None:
            out.append(f"&{name_ref};")

        def handle_charref(self, name_ref: str) -> None:
            out.append(f"&#{name_ref};")

    parser = _FmtParser(convert_charrefs=False)
    parser.feed(text)
    parser.close()

    rendered = "".join(out)
    if not minify:
        rendered = _MULTI_BLANK_LINE_RE.sub("\n\n", rendered).strip("\n") + "\n"
    else:
        rendered = rendered.strip() + "\n"
    with output_file(with_extension(name, ".html")) as (output, file):
        file.write(rendered.encode("utf-8"))
    return output


def _resolve_text_encoding(encoding_mode: str) -> str:
    return {
        "UTF-8 com BOM (Excel)": "utf-8-sig",
        "Windows-1252": "cp1252",
    }.get(encoding_mode, "utf-8")


def format_csv(
    source: Path,
    name: str,
    delimiter: str = "Ponto e vírgula (;)",
    encoding_mode: str = "UTF-8",
    line_ending: str = "CRLF (Windows)",
    quoting: str = "Mínimo",
) -> Path:
    """Validate column consistency and standardize delimiter, encoding, quoting and line endings of a CSV/TSV file."""
    text = _read_text_file(source)
    src_delim = _detect_csv_delimiter(text, source.suffix.lower())
    rows = list(csv.reader(io.StringIO(text), delimiter=src_delim))
    if not rows:
        raise ValueError("o arquivo CSV está vazio")

    non_empty = [(idx + 1, row) for idx, row in enumerate(rows) if any(cell != "" for cell in row)]
    if non_empty:
        expected = len(non_empty[0][1])
        for line_no, row in non_empty[1:]:
            if len(row) != expected:
                raise ValueError(
                    f"CSV inconsistente: linha {line_no} tem {len(row)} coluna(s), esperado {expected}"
                )

    target_delim = {
        "Vírgula (,)": ",",
        "Ponto e vírgula (;)": ";",
        "Tab (\\t)": "\t",
    }.get(delimiter, src_delim)
    newline = "\r\n" if "CRLF" in line_ending else "\n"
    quote_mode = csv.QUOTE_ALL if quoting == "Todos os campos" else csv.QUOTE_MINIMAL
    enc = _resolve_text_encoding(encoding_mode)

    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=target_delim, lineterminator=newline, quoting=quote_mode)
    writer.writerows(rows)
    ext = ".tsv" if target_delim == "\t" else ".csv"
    encoded = buf.getvalue().encode(enc, errors="replace" if enc == "cp1252" else "strict")
    with output_file(with_extension(name, ext)) as (output, file):
        file.write(encoded)
    return output


def _format_md_table_block(block: list[str]) -> list[str]:
    header = _split_md_table_row(block[0], unescape_pipes=False)
    sep_cells = _split_md_table_row(block[1], unescape_pipes=False)
    data_rows = [_split_md_table_row(line, unescape_pipes=False) for line in block[2:]]
    num_cols = max(len(header), len(sep_cells), *(len(r) for r in data_rows), 1)

    aligns: list[str] = []
    for c in range(num_cols):
        raw_sep = sep_cells[c] if c < len(sep_cells) else "---"
        left = raw_sep.startswith(":")
        right = raw_sep.endswith(":")
        if left and right:
            aligns.append("center")
        elif right:
            aligns.append("right")
        else:
            aligns.append("left")

    all_rows = [header, *data_rows]
    widths = [3] * num_cols
    for r in all_rows:
        for c in range(num_cols):
            val = r[c] if c < len(r) else ""
            widths[c] = max(widths[c], len(val))

    def _render_row(r: list[str]) -> str:
        cells = [(r[c] if c < len(r) else "").ljust(widths[c]) for c in range(num_cols)]
        return "| " + " | ".join(cells) + " |"

    sep_out: list[str] = []
    for c in range(num_cols):
        w = widths[c]
        if aligns[c] == "center":
            sep_out.append(":" + "-" * max(1, w - 2) + ":")
        elif aligns[c] == "right":
            sep_out.append("-" * max(2, w - 1) + ":")
        else:
            sep_out.append("-" * w)

    result = [_render_row(header), "| " + " | ".join(sep_out) + " |"]
    for r in data_rows:
        result.append(_render_row(r))
    return result


def format_markdown(
    source: Path,
    name: str,
    list_marker: str = "Hífen (-)",
    align_tables: str = "Sim",
) -> Path:
    """Normalize spacing, headings, list markers and table alignment in a Markdown (.md) file."""
    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    target_marker = {"Hífen (-)": "-", "Asterisco (*)": "*"}.get(list_marker)
    should_align = align_tables == "Sim"

    i = 0
    while i < len(lines):
        line = lines[i]
        fence_match = _FMT_MD_FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(2)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            out.append(line.rstrip())
            i += 1
            continue

        if in_fence:
            out.append(line)
            i += 1
            continue

        # Detect Markdown table blocks
        if should_align and "|" in line and i + 1 < len(lines) and _FMT_MD_TABLE_SEP_RE.match(lines[i + 1]):
            table_block = [line, lines[i + 1]]
            j = i + 2
            while j < len(lines) and lines[j].strip() and "|" in lines[j] and not _FMT_MD_FENCE_RE.match(lines[j]):
                table_block.append(lines[j])
                j += 1
            if out and out[-1] != "":
                out.append("")
            out.extend(_format_md_table_block(table_block))
            if j < len(lines) and lines[j].strip():
                out.append("")
            i = j
            continue

        cleaned = line.rstrip()
        if not cleaned:
            if out and out[-1] != "":
                out.append("")
            i += 1
            continue

        if _FMT_MD_HEADING_RE.match(cleaned):
            if out and out[-1] != "":
                out.append("")
            out.append(cleaned)
            if i + 1 < len(lines) and lines[i + 1].strip() and not _FMT_MD_HEADING_RE.match(lines[i + 1].strip()):
                out.append("")
            i += 1
            continue

        if target_marker:
            ul_match = _FMT_MD_UL_RE.match(cleaned)
            if ul_match:
                cleaned = f"{ul_match.group(1)}{target_marker} {ul_match.group(4)}"
        out.append(cleaned)
        i += 1

    lo, hi = 0, len(out)
    while lo < hi and out[lo] == "":
        lo += 1
    while hi > lo and out[hi - 1] == "":
        hi -= 1
    out = out[lo:hi]
    rendered = "\n".join(out) + ("\n" if out else "")
    with output_file(with_extension(name, ".md")) as (output, file):
        file.write(rendered.encode("utf-8"))
    return output


def format_txt(
    source: Path,
    name: str,
    line_ending: str = "LF (Unix)",
    encoding_mode: str = "UTF-8",
    blank_lines: str = "Reduzir duplicadas",
) -> Path:
    """Clean trailing whitespace, normalize blank lines, line endings and encoding of a .txt file."""
    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    raw_lines = [line.rstrip() for line in text.split("\n")]

    if blank_lines == "Remover todas":
        lines = [line for line in raw_lines if line != ""]
    elif blank_lines == "Reduzir duplicadas":
        lines = []
        for line in raw_lines:
            if line == "" and lines and lines[-1] == "":
                continue
            lines.append(line)
        lo, hi = 0, len(lines)
        while lo < hi and lines[lo] == "":
            lo += 1
        while hi > lo and lines[hi - 1] == "":
            hi -= 1
        lines = lines[lo:hi]
    else:
        lines = raw_lines

    newline = "\r\n" if "CRLF" in line_ending else "\n"
    enc = _resolve_text_encoding(encoding_mode)
    rendered = newline.join(lines) + (newline if lines else "")
    encoded = rendered.encode(enc, errors="replace" if enc == "cp1252" else "strict")
    with output_file(with_extension(name, ".txt")) as (output, file):
        file.write(encoded)
    return output

