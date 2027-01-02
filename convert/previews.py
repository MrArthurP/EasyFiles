"""HTML preview renderers and lightweight syntax highlighters for the in-app viewer."""

import codecs
import csv
import html as html_lib
import io
import json
import re
import sys
from datetime import date, datetime, time
from pathlib import Path

_MAIN_DIR = str(Path(__file__).resolve().parent.parent / "main")
if _MAIN_DIR not in sys.path:
    sys.path.insert(0, _MAIN_DIR)

from formatters import _detect_csv_delimiter, _read_text_file  # noqa: E402


def _excel_cell_value(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0, 0) else value.isoformat(sep=" ")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


_HTML_TAG_RE = re.compile(r"^(</?)([A-Za-z][A-Za-z0-9-]*)([\s\S]*?)(/?>)$")
_HTML_ATTR_RE = re.compile(r"""([A-Za-z_:][A-Za-z0-9_.:-]*)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s"'=<>`]+))?""")
_MD_CODE_TOKEN_RE = re.compile(
    r"`[^`\n]+`"
    r"|<!--[\s\S]*?-->"
    r"|</?[A-Za-z][A-Za-z0-9-]*(?:\s+[^<>]*)?/?>"
    r"|!?\[[^\]\n]*\]\([^)\n]*\)"
    r"|\*\*\*[^*\n]+\*\*\*"
    r"|\*\*[^*\n]+\*\*|__[^_\n]+__"
    r"|(?<!\*)\*[^*\n]+\*(?!\*)|(?<!\w)_[^_\n]+_(?!\w)"
    r"|~~[^~\n]+~~"
    r"|\|"
)


def _highlight_html_tag(raw_tag: str) -> str:
    match = _HTML_TAG_RE.match(raw_tag)
    if not match:
        return html_lib.escape(raw_tag)
    open_br, tag_name, attrs_raw, close_br = match.groups()
    out = [
        f'<span class="tok-punct">{html_lib.escape(open_br)}</span>',
        f'<span class="tok-html-tag">{html_lib.escape(tag_name)}</span>',
    ]
    pos = 0
    for attr in _HTML_ATTR_RE.finditer(attrs_raw):
        if attr.start() > pos:
            out.append(html_lib.escape(attrs_raw[pos : attr.start()]))
        attr_name, attr_val = attr.group(1), attr.group(2)
        out.append(f'<span class="tok-html-attr">{html_lib.escape(attr_name)}</span>')
        if attr_val is not None:
            between = attrs_raw[attr.start(1) + len(attr_name) : attr.start(2)]
            out.append(f'<span class="tok-punct">{html_lib.escape(between)}</span>')
            out.append(f'<span class="tok-html-val">{html_lib.escape(attr_val)}</span>')
        pos = attr.end()
    if pos < len(attrs_raw):
        out.append(html_lib.escape(attrs_raw[pos:]))
    out.append(f'<span class="tok-punct">{html_lib.escape(close_br)}</span>')
    return "".join(out)


def _highlight_html_line(line: str) -> str:
    pattern = re.compile(r"<!--[\s\S]*?-->|</?[A-Za-z][A-Za-z0-9-]*(?:\s+[^<>]*)?/?>")
    out: list[str] = []
    pos = 0
    for match in pattern.finditer(line):
        if match.start() > pos:
            out.append(html_lib.escape(line[pos : match.start()]))
        tok = match.group(0)
        if tok.startswith("<!--"):
            out.append(f'<span class="tok-comment">{html_lib.escape(tok)}</span>')
        else:
            out.append(_highlight_html_tag(tok))
        pos = match.end()
    if pos < len(line):
        out.append(html_lib.escape(line[pos:]))
    return "".join(out)


def _highlight_md_inline(text: str) -> str:
    out: list[str] = []
    pos = 0
    for match in _MD_CODE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            out.append(html_lib.escape(text[pos : match.start()]))
        tok = match.group(0)
        if tok.startswith("`"):
            out.append(f'<span class="tok-code">{html_lib.escape(tok)}</span>')
        elif tok.startswith("<!--"):
            out.append(f'<span class="tok-comment">{html_lib.escape(tok)}</span>')
        elif tok.startswith("<"):
            out.append(_highlight_html_tag(tok))
        elif tok.startswith(("![", "[")):
            split_idx = tok.rfind("](")
            prefix_end = 2 if tok.startswith("![") else 1
            label = tok[prefix_end:split_idx]
            url = tok[split_idx + 2 : -1]
            out.append(
                f'<span class="tok-punct">{html_lib.escape(tok[:prefix_end])}</span>'
                f'<span class="tok-link-text">{html_lib.escape(label)}</span>'
                f'<span class="tok-punct">](</span>'
                f'<span class="tok-link-url">{html_lib.escape(url)}</span>'
                f'<span class="tok-punct">)</span>'
            )
        elif tok.startswith("***") and tok.endswith("***"):
            out.append(
                f'<span class="tok-punct">***</span>'
                f'<span class="tok-bold-italic">{html_lib.escape(tok[3:-3])}</span>'
                f'<span class="tok-punct">***</span>'
            )
        elif (tok.startswith("**") and tok.endswith("**")) or (tok.startswith("__") and tok.endswith("__")):
            marker = tok[:2]
            out.append(
                f'<span class="tok-punct">{marker}</span>'
                f'<span class="tok-bold">{html_lib.escape(tok[2:-2])}</span>'
                f'<span class="tok-punct">{marker}</span>'
            )
        elif (tok.startswith("*") and tok.endswith("*")) or (tok.startswith("_") and tok.endswith("_")):
            marker = tok[0]
            out.append(
                f'<span class="tok-punct">{marker}</span>'
                f'<span class="tok-italic">{html_lib.escape(tok[1:-1])}</span>'
                f'<span class="tok-punct">{marker}</span>'
            )
        elif tok.startswith("~~") and tok.endswith("~~"):
            out.append(
                f'<span class="tok-punct">~~</span>'
                f'<span class="tok-strike">{html_lib.escape(tok[2:-2])}</span>'
                f'<span class="tok-punct">~~</span>'
            )
        elif tok == "|":
            out.append('<span class="tok-pipe">|</span>')
        else:
            out.append(html_lib.escape(tok))
        pos = match.end()
    if pos < len(text):
        out.append(html_lib.escape(text[pos:]))
    return "".join(out)


_MD_CODE_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_MD_CODE_HEADING_RE = re.compile(r"^(\s*#{1,6})(\s+)(.*)$")
_MD_CODE_QUOTE_RE = re.compile(r"^(\s*>+\s?)(.*)$")
_MD_CODE_HR_RE = re.compile(r"^\s*(?:[-*_]\s*){3,}$")
_MD_CODE_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*(?::?-{3,}:?)?\s*\|?\s*$")
_MD_CODE_TABLE_PIPE_RE = re.compile(r"(\||:?-{3,}:?)")
_MD_CODE_LIST_RE = re.compile(r"^(\s*(?:[-*+]|\d+\.)\s+)(.*)$")


def _render_markdown_code_html(md_text: str, page_w: int) -> str:
    rows: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""

    for line_no, line in enumerate(md_text.splitlines() or [""], start=1):
        row_class = "code-row"
        stripped_line = line.strip()
        fence_match = None if in_fence else _MD_CODE_FENCE_RE.match(line)
        if not in_fence and fence_match:
            seq, rest = fence_match.groups()
            in_fence = True
            fence_char, fence_len = seq[0], len(seq)
            fence_lang = rest.strip().split()[0].lower() if rest.strip() else ""
            row_class += " in-fence"
            rendered = (
                f'<span class="tok-fence">{html_lib.escape(seq)}</span>'
                f'<span class="tok-fence-lang">{html_lib.escape(rest)}</span>'
            )
        elif in_fence and len(stripped_line) >= fence_len and set(stripped_line) == {fence_char}:
            in_fence = False
            fence_lang = ""
            row_class += " in-fence"
            rendered = f'<span class="tok-fence">{html_lib.escape(line)}</span>'
        elif in_fence:
            row_class += " in-fence"
            rendered = (
                _highlight_html_line(line)
                if fence_lang in ("html", "htm", "xml", "svg")
                else f'<span class="tok-code-block">{html_lib.escape(line)}</span>'
            )
        elif heading_match := _MD_CODE_HEADING_RE.match(line):
            hashes, spaces, body = heading_match.groups()
            level = min(6, len(hashes.strip()))
            rendered = (
                f'<span class="tok-h-mark">{html_lib.escape(hashes)}{html_lib.escape(spaces)}</span>'
                f'<span class="tok-h-text tok-h-{level}">{_highlight_md_inline(body)}</span>'
            )
        elif quote_match := _MD_CODE_QUOTE_RE.match(line):
            mark, body = quote_match.groups()
            rendered = (
                f'<span class="tok-quote-mark">{html_lib.escape(mark)}</span>'
                f'<span class="tok-quote">{_highlight_md_inline(body)}</span>'
            )
        elif _MD_CODE_HR_RE.match(line):
            rendered = f'<span class="tok-hr">{html_lib.escape(line)}</span>'
        elif _MD_CODE_TABLE_SEP_RE.match(line):
            rendered = _MD_CODE_TABLE_PIPE_RE.sub(
                lambda m: (
                    '<span class="tok-pipe">|</span>'
                    if m.group(0) == "|"
                    else f'<span class="tok-table-sep">{html_lib.escape(m.group(0))}</span>'
                ),
                html_lib.escape(line),
            )
        elif list_match := _MD_CODE_LIST_RE.match(line):
            bullet, body = list_match.groups()
            rendered = (
                f'<span class="tok-list-mark">{html_lib.escape(bullet)}</span>'
                f"{_highlight_md_inline(body)}"
            )
        else:
            rendered = _highlight_md_inline(line)

        if not rendered:
            rendered = "&nbsp;"
        rows.append(
            f'<div class="{row_class}"><span class="line-no">{line_no}</span>'
            f'<span class="line-code">{rendered}</span></div>'
        )

    return _wrap_code_sheet_html(rows, page_w)


_JSON_TOKEN_RE = re.compile(
    r'("(?:\\.|[^"\\])*")(\s*:)?|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|\b(true|false|null)\b|([{}\[\],:])'
)
_INI_SECTION_RE = re.compile(r"^(\s*\[[^\]]+\]\s*)(.*)$")
_INI_KV_RE = re.compile(r"^(\s*[^=\s][^=]*?)(\s*=\s*)(.*)$")
_INI_COMMENT_RE = re.compile(r"^\s*[;#].*$")


def _wrap_code_sheet_html(rows: list[str], page_w: int, banner_html: str = "") -> str:
    return (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:12px;background:#16171C;color:#E5E7EB;"
        "font:12.5px/1.6 'Consolas','Cascadia Mono','Courier New',monospace;}"
        ".code-canvas{display:flex;flex-direction:column;align-items:center;gap:8px;}"
        f".code-banner{{box-sizing:border-box;width:{page_w}px;padding:7px 12px;border-radius:6px;"
        "background:#262933;border:1px solid #383D4D;color:#E2E8F0;"
        "font:11.5px/1.4 'Segoe UI',Calibri,Arial,sans-serif;}"
        f".code-sheet{{box-sizing:border-box;width:{page_w}px;min-height:760px;padding:14px 0;"
        "background:#1E2028;border:1px solid #303440;border-radius:6px;box-shadow:0 6px 24px rgba(0,0,0,.45);}"
        ".code-row{display:flex;align-items:flex-start;padding:0 14px 0 0;}"
        ".code-row.in-fence{background:rgba(255,255,255,.03);}"
        ".line-no{flex:none;width:48px;padding-right:12px;text-align:right;color:#64748B;user-select:none;}"
        ".line-code{flex:1;min-width:0;white-space:pre-wrap;word-wrap:break-word;overflow-wrap:anywhere;}"
        ".tok-h-mark{color:#C084FC;font-weight:700;}"
        ".tok-h-text{color:#60A5FA;font-weight:700;}"
        ".tok-h-1{color:#7DD3FC;}"
        ".tok-h-2{color:#60A5FA;}"
        ".tok-h-3{color:#93C5FD;}"
        ".tok-bold{color:#FACC15;font-weight:700;}"
        ".tok-italic{color:#67E8F9;font-style:italic;}"
        ".tok-bold-italic{color:#FDE68A;font-weight:700;font-style:italic;}"
        ".tok-strike{color:#FDA4AF;text-decoration:line-through;}"
        ".tok-code{color:#A7F3D0;background:rgba(167,243,208,.1);padding:0 3px;border-radius:3px;}"
        ".tok-code-block{color:#CBD5E1;}"
        ".tok-fence{color:#FBBF24;font-weight:700;}"
        ".tok-fence-lang{color:#38BDF8;font-style:italic;}"
        ".tok-html-tag{color:#F87171;}"
        ".tok-html-attr{color:#FDBA74;}"
        ".tok-html-val{color:#4ADE80;}"
        ".tok-comment{color:#6EE7B7;opacity:.68;font-style:italic;}"
        ".tok-link-text{color:#38BDF8;}"
        ".tok-link-url{color:#4ADE80;text-decoration:underline;}"
        ".tok-list-mark{color:#FB923C;font-weight:700;}"
        ".tok-quote-mark{color:#C084FC;font-weight:700;}"
        ".tok-quote{color:#CBD5E1;font-style:italic;}"
        ".tok-pipe{color:#38BDF8;font-weight:700;}"
        ".tok-table-sep,.tok-hr{color:#F472B6;font-weight:700;}"
        ".tok-punct{color:#94A3B8;}"
        ".tok-json-key{color:#7DD3FC;font-weight:600;}"
        ".tok-json-str{color:#86EFAC;}"
        ".tok-json-num{color:#FBBF24;}"
        ".tok-json-bool{color:#C084FC;font-weight:600;}"
        ".tok-ini-section{color:#F472B6;font-weight:700;}"
        ".tok-ini-key{color:#60A5FA;}"
        "</style></head><body><div class='code-canvas'>"
        f"{banner_html}<div class='code-sheet'>"
        + "".join(rows)
        + "</div></div></body></html>"
    )


def _read_generic_text_file(source: Path, max_bytes: int = 2_000_000) -> tuple[str, bool, str]:
    """Read a text file up to ``max_bytes``, supporting UTF-8/UTF-16/CP1252 and rejecting binary files."""
    with source.open("rb") as handle:
        raw = handle.read(max_bytes + 1)
    truncated = len(raw) > max_bytes
    if truncated:
        raw = raw[:max_bytes]

    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        if len(raw) % 2:
            raw = raw[:-1]
        return raw.decode("utf-16", errors="replace"), truncated, "UTF-16"

    if b"\x00" in raw[:8192]:
        raise ValueError("O arquivo parece ser binário e não pode ser aberto no visualizador de texto.")

    try:
        return raw.decode("utf-8-sig"), truncated, "UTF-8"
    except UnicodeDecodeError as exc:
        if truncated and exc.start >= len(raw) - 4:
            try:
                return raw[: exc.start].decode("utf-8-sig"), True, "UTF-8"
            except UnicodeDecodeError:
                pass
        return raw.decode("cp1252", errors="replace"), truncated, "CP1252"


def _highlight_json_line(line: str) -> str:
    out: list[str] = []
    pos = 0
    for match in _JSON_TOKEN_RE.finditer(line):
        if match.start() > pos:
            out.append(html_lib.escape(line[pos : match.start()]))
        s_val, colon, num_val, bool_val, punct = match.groups()
        if s_val is not None:
            if colon is not None:
                out.append(f'<span class="tok-json-key">{html_lib.escape(s_val)}</span>')
                out.append(f'<span class="tok-punct">{html_lib.escape(colon)}</span>')
            else:
                out.append(f'<span class="tok-json-str">{html_lib.escape(s_val)}</span>')
        elif num_val is not None:
            out.append(f'<span class="tok-json-num">{html_lib.escape(num_val)}</span>')
        elif bool_val is not None:
            out.append(f'<span class="tok-json-bool">{html_lib.escape(bool_val)}</span>')
        else:
            out.append(f'<span class="tok-punct">{html_lib.escape(punct)}</span>')
        pos = match.end()
    if pos < len(line):
        out.append(html_lib.escape(line[pos:]))
    return "".join(out)


def _render_numbered_text_html(text: str, page_w: int, *, mode: str = "plain", banner: str = "") -> str:
    rows: list[str] = []
    for line_no, line in enumerate(text.splitlines() or [""], start=1):
        if mode == "json":
            rendered = _highlight_json_line(line)
        elif mode == "xml":
            rendered = _highlight_html_line(line)
        elif mode == "ini":
            if _INI_COMMENT_RE.match(line):
                rendered = f'<span class="tok-comment">{html_lib.escape(line)}</span>'
            elif sec := _INI_SECTION_RE.match(line):
                head, tail = sec.groups()
                rendered = f'<span class="tok-ini-section">{html_lib.escape(head)}</span>{html_lib.escape(tail)}'
            elif kv := _INI_KV_RE.match(line):
                key, eq, val = kv.groups()
                rendered = (
                    f'<span class="tok-ini-key">{html_lib.escape(key)}</span>'
                    f'<span class="tok-punct">{html_lib.escape(eq)}</span>'
                    f'<span class="tok-json-str">{html_lib.escape(val)}</span>'
                )
            else:
                rendered = html_lib.escape(line)
        else:
            rendered = html_lib.escape(line)
        if not rendered:
            rendered = "&nbsp;"
        rows.append(
            f'<div class="code-row"><span class="line-no">{line_no}</span>'
            f'<span class="line-code">{rendered}</span></div>'
        )
    banner_html = f'<div class="code-banner">{html_lib.escape(banner)}</div>' if banner else ""
    return _wrap_code_sheet_html(rows, page_w, banner_html=banner_html)


def _render_csv_table_html(text: str, suffix: str, page_w: int, extra_banner: str = "") -> tuple[str, int]:
    max_rows = 1200
    max_cols = 80
    delimiter = _detect_csv_delimiter(text, suffix)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows: list[list[str]] = []
    truncated_rows = False
    truncated_cols = False
    for index, row in enumerate(reader):
        if index >= max_rows:
            truncated_rows = True
            break
        if len(row) > max_cols:
            truncated_cols = True
            row = row[:max_cols]
        rows.append(row)

    delim_label = "TAB" if delimiter == "\t" else delimiter
    notes = [f"Delimitador: {delim_label}"]
    if truncated_rows:
        notes.append(f"exibindo as primeiras {max_rows} linhas")
    if truncated_cols:
        notes.append(f"primeiras {max_cols} colunas")
    if extra_banner:
        notes.append(extra_banner)
    banner = " • ".join(notes)

    if not rows:
        table_html = '<div class="empty-grid">Arquivo CSV vazio.</div>'
    else:
        col_count = max(len(r) for r in rows)
        headers = rows[0] + [""] * (col_count - len(rows[0]))
        ths = '<th class="row-num">#</th>' + "".join(
            f"<th>{html_lib.escape(col or f'Coluna {i}')}</th>" for i, col in enumerate(headers, start=1)
        )
        body_rows: list[str] = []
        for r_idx, row in enumerate(rows[1:], start=2):
            padded = row + [""] * (col_count - len(row))
            tds = "".join(f"<td>{html_lib.escape(cell)}</td>" for cell in padded)
            body_rows.append(f'<tr><th class="row-num">{r_idx}</th>{tds}</tr>')
        if not body_rows:
            body_rows.append(f'<tr><th class="row-num">1</th><td colspan="{col_count}" class="muted">Somente cabeçalho</td></tr>')
        table_html = f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"

    doc_html = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:12px;background:#16171C;color:#111827;"
        "font:10pt/1.45 'Segoe UI',Calibri,Arial,sans-serif;}"
        ".csv-wrap{display:flex;flex-direction:column;gap:8px;min-width:min-content;}"
        ".csv-banner{padding:7px 12px;border-radius:6px;background:#262933;border:1px solid #383D4D;"
        "color:#E2E8F0;font-size:11.5px;}"
        f".csv-card{{min-width:{page_w}px;background:#FFFFFF;border-radius:6px;overflow:auto;"
        "box-shadow:0 6px 24px rgba(0,0,0,.45);}"
        "table{border-collapse:collapse;width:100%;font-size:9.5pt;}"
        "th,td{border:1px solid #CBD5E1;padding:5px 9px;text-align:left;vertical-align:top;max-width:320px;"
        "word-wrap:break-word;overflow-wrap:anywhere;}"
        "thead th{position:sticky;top:0;z-index:2;background:#F1F5F9;color:#0F172A;font-weight:700;}"
        "tbody tr:nth-child(even) td{background:#F8FAFC;}"
        "th.row-num{position:sticky;left:0;z-index:1;width:38px;min-width:38px;text-align:right;"
        "background:#F1F5F9;color:#64748B;font-weight:600;user-select:none;}"
        "thead th.row-num{z-index:3;}"
        ".empty-grid{padding:28px;text-align:center;color:#475569;}"
        ".muted{color:#64748B;font-style:italic;text-align:center;}"
        f"</style></head><body><div class='csv-wrap'><div class='csv-banner'>{html_lib.escape(banner)}</div>"
        f"<div class='csv-card'>{table_html}</div></div></body></html>"
    )
    return doc_html, len(rows)


def render_text_preview(source: Path) -> dict:
    """Render .txt, .csv, .json or any generic plain-text file for the built-in viewer."""
    text, truncated, encoding_name = _read_generic_text_file(source)
    suffix = source.suffix.lower()
    page_w = 700
    lines = text.splitlines() or [""]
    line_count = len(lines)
    trunc_note = "Arquivo grande: exibindo os primeiros 2 MB." if truncated else ""

    if suffix in (".json", ".jsonl"):
        raw_html = _render_numbered_text_html(text, page_w, mode="plain", banner=trunc_note)
        pretty_text = None
        invalid_note = ""
        if not truncated:
            try:
                if suffix == ".json":
                    pretty_text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
                else:
                    formatted_items = [
                        json.dumps(json.loads(line), indent=2, ensure_ascii=False)
                        for line in text.splitlines()
                        if line.strip()
                    ]
                    pretty_text = "\n\n".join(formatted_items) if formatted_items else ""
            except ValueError as exc:
                invalid_note = f"JSON inválido ({exc}) — exibindo texto original."
        if pretty_text is not None:
            html = _render_numbered_text_html(pretty_text, page_w, mode="json", banner=trunc_note)
            return {
                "name": source.name,
                "kind": suffix.lstrip(".").upper(),
                "encoding": encoding_name,
                "line_count": len(pretty_text.splitlines() or [""]),
                "truncated": truncated,
                "has_tabs": True,
                "tab_labels": ["Formatado", "Original"],
                "html": html,
                "code_html": raw_html,
                "page_count": 1,
                "viewer_width": page_w + 84,
            }
        banner = " • ".join(p for p in (invalid_note, trunc_note) if p)
        return {
            "name": source.name,
            "kind": suffix.lstrip(".").upper(),
            "encoding": encoding_name,
            "line_count": line_count,
            "truncated": truncated,
            "has_tabs": False,
            "tab_labels": ["Visual", "Código"],
            "html": _render_numbered_text_html(text, page_w, mode="json", banner=banner),
            "code_html": raw_html,
            "page_count": 1,
            "viewer_width": page_w + 84,
        }

    if suffix in (".csv", ".tsv"):
        table_html, row_count = _render_csv_table_html(text, suffix, page_w, extra_banner=trunc_note)
        raw_html = _render_numbered_text_html(text, page_w, mode="plain", banner=trunc_note)
        return {
            "name": source.name,
            "kind": suffix.lstrip(".").upper(),
            "encoding": encoding_name,
            "line_count": row_count,
            "truncated": truncated,
            "has_tabs": True,
            "tab_labels": ["Tabela", "Texto"],
            "html": table_html,
            "code_html": raw_html,
            "page_count": 1,
            "viewer_width": page_w + 100,
        }

    mode = "xml" if suffix in (".xml", ".svg") else ("ini" if suffix in (".ini", ".cfg", ".conf", ".env", ".toml") else "plain")
    kind = suffix.lstrip(".").upper() if suffix else "TEXTO"
    html = _render_numbered_text_html(text, page_w, mode=mode, banner=trunc_note)
    return {
        "name": source.name,
        "kind": kind,
        "encoding": encoding_name,
        "line_count": line_count,
        "truncated": truncated,
        "has_tabs": False,
        "tab_labels": ["Visual", "Código"],
        "html": html,
        "code_html": html,
        "page_count": 1,
        "viewer_width": page_w + 84,
    }


_EXCEL_PREVIEW_READONLY_BYTES = 2 * 1024 * 1024


def render_excel_preview(source: Path, *, max_rows: int = 800, max_cols: int = 80) -> dict:
    """Render an .xlsx/.xlsm workbook as per-sheet HTML tables for the in-app tab viewer."""
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    if source.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("O visualizador interno suporta apenas planilhas .xlsx/.xlsm.")

    use_read_only = False
    try:
        use_read_only = source.stat().st_size >= _EXCEL_PREVIEW_READONLY_BYTES
    except OSError:
        use_read_only = False

    workbook = load_workbook(source, data_only=True, read_only=use_read_only)
    sheets_out: list[dict] = []
    try:
        for ws in workbook.worksheets:
            raw_rows: list[list[object]] = []
            last_r = 0
            last_c = 0
            for r_idx, row in enumerate(
                ws.iter_rows(min_row=1, max_row=max_rows, min_col=1, max_col=max_cols, values_only=True),
                start=1,
            ):
                converted = [_excel_cell_value(cell) for cell in row]
                row_last_c = 0
                for c_idx, val in enumerate(converted, start=1):
                    if val != "":
                        row_last_c = c_idx
                raw_rows.append(converted)
                if row_last_c:
                    last_r = r_idx
                    last_c = max(last_c, row_last_c)

            skip_cells: set[tuple[int, int]] = set()
            span_map: dict[tuple[int, int], tuple[int, int]] = {}
            merged_ranges = () if use_read_only else ws.merged_cells.ranges
            for rng in merged_ranges:
                if rng.min_row > max_rows or rng.min_col > max_cols:
                    continue
                r1, c1 = rng.min_row, rng.min_col
                r2 = min(rng.max_row, max_rows)
                c2 = min(rng.max_col, max_cols)
                anchor_val = ""
                if r1 <= len(raw_rows) and c1 <= len(raw_rows[r1 - 1]):
                    anchor_val = raw_rows[r1 - 1][c1 - 1]
                if anchor_val != "":
                    last_r = max(last_r, r2)
                    last_c = max(last_c, c2)
                rowspan = r2 - r1 + 1
                colspan = c2 - c1 + 1
                if rowspan > 1 or colspan > 1:
                    span_map[(r1, c1)] = (rowspan, colspan)
                    for rr in range(r1, r2 + 1):
                        for cc in range(c1, c2 + 1):
                            if (rr, cc) != (r1, c1):
                                skip_cells.add((rr, cc))

            truncated_rows = (ws.max_row or 0) > max_rows and last_r == max_rows
            truncated_cols = (ws.max_column or 0) > max_cols and last_c == max_cols
            info_parts = [ws.title]
            if last_r and last_c:
                info_parts.append(f"{last_r} linhas × {last_c} colunas")
            else:
                info_parts.append("planilha vazia")
            if truncated_rows:
                info_parts.append(f"limitado às primeiras {max_rows} linhas")
            if truncated_cols:
                info_parts.append(f"primeiras {max_cols} colunas")
            banner = " • ".join(info_parts)

            if last_r == 0 or last_c == 0:
                body_section = '<div class="empty-sheet">Esta aba está vazia.</div>'
            else:
                col_headers = '<th class="corner"></th>' + "".join(
                    f'<th class="col-hdr">{get_column_letter(c)}</th>' for c in range(1, last_c + 1)
                )
                tr_list: list[str] = []
                for r in range(1, last_r + 1):
                    row_vals = raw_rows[r - 1] if r <= len(raw_rows) else []
                    cells_html: list[str] = [f'<th class="row-hdr">{r}</th>']
                    for c in range(1, last_c + 1):
                        if (r, c) in skip_cells:
                            continue
                        val = row_vals[c - 1] if c <= len(row_vals) else ""
                        is_num = isinstance(val, (int, float)) and not isinstance(val, bool)
                        cls = "cell num" if is_num else "cell"
                        attrs = ""
                        if (r, c) in span_map:
                            rs, cs = span_map[(r, c)]
                            if rs > 1:
                                attrs += f' rowspan="{rs}"'
                            if cs > 1:
                                attrs += f' colspan="{cs}"'
                        cells_html.append(f'<td class="{cls}" data-cell="{get_column_letter(c)}{r}"{attrs}>{html_lib.escape(str(val))}</td>')
                    tr_list.append(f"<tr>{''.join(cells_html)}</tr>")
                body_section = (
                    f'<table class="sheet-table"><thead><tr>{col_headers}</tr></thead>'
                    f'<tbody>{"".join(tr_list)}</tbody></table>'
                )

            sheet_html = (
                "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
                "html,body{margin:0;padding:12px;background:#16171C;color:#111827;"
                "font:10pt/1.4 'Segoe UI',Calibri,Arial,sans-serif;}"
                ".xlsx-wrap{display:flex;flex-direction:column;gap:8px;min-width:min-content;}"
                ".xlsx-banner{padding:7px 12px;border-radius:6px;background:#262933;border:1px solid #383D4D;"
                "color:#E2E8F0;font-size:11.5px;}"
                ".xlsx-card{background:#FFFFFF;border-radius:6px;overflow:auto;"
                "box-shadow:0 6px 24px rgba(0,0,0,.45);}"
                ".sheet-table{border-collapse:collapse;width:100%;font-size:9.5pt;}"
                ".sheet-table th,.sheet-table td{border:1px solid #CBD5E1;padding:5px 8px;}"
                ".sheet-table thead th.col-hdr{position:sticky;top:0;z-index:2;background:#F1F5F9;color:#334155;"
                "font-weight:700;text-align:center;min-width:70px;}"
                ".sheet-table th.corner{position:sticky;top:0;left:0;z-index:3;width:38px;min-width:38px;"
                "background:#E2E8F0;}"
                ".sheet-table th.row-hdr{position:sticky;left:0;z-index:1;width:38px;min-width:38px;"
                "background:#F1F5F9;color:#64748B;font-weight:600;text-align:right;user-select:none;}"
                ".sheet-table td.cell{vertical-align:top;max-width:280px;word-wrap:break-word;overflow-wrap:anywhere;}"
                ".sheet-table td.cell.num{text-align:right;font-variant-numeric:tabular-nums;}"
                ".sheet-table tbody tr:first-child td.cell{font-weight:600;background:#F8FAFC;}"
                ".sheet-table tbody tr:nth-child(even) td.cell{background:#F8FAFC;}"
                ".empty-sheet{padding:32px;text-align:center;color:#475569;}"
                f"</style></head><body><div class='xlsx-wrap'>"
                f"<div class='xlsx-banner'>{html_lib.escape(banner)}</div>"
                f"<div class='xlsx-card'>{body_section}</div>"
                "</div></body></html>"
            )
            sheets_out.append({
                "title": ws.title,
                "rows_count": last_r,
                "cols_count": last_c,
                "truncated": truncated_rows or truncated_cols,
                "html": sheet_html,
            })
    finally:
        workbook.close()

    if not sheets_out:
        raise ValueError("A planilha Excel não possui abas para visualizar.")

    return {
        "name": source.name,
        "sheet_count": len(sheets_out),
        "sheets": sheets_out,
        "viewer_width": 840,
    }


def render_markdown_preview(source: Path) -> dict:
    """Render a local .md/.markdown file as styled HTML and syntax-highlighted code for the in-app viewer."""
    if source.suffix.lower() not in (".md", ".markdown"):
        raise ValueError("somente arquivos .md são suportados no visualizador Markdown")
    md_text = _read_text_file(source)
    from conversions import _inline_local_images, _markdown_to_html_string

    body_html = _markdown_to_html_string(md_text or " ", title=source.stem)
    body_match = re.search(r"<body>(.*)</body>", body_html, flags=re.I | re.S)
    inner = body_match.group(1) if body_match else f"<pre>{html_lib.escape(md_text)}</pre>"
    inner = _inline_local_images(inner, source.parent)
    page_w = 684
    doc_html = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:12px;background:#16171C;color:#1A1C23;"
        "font:10.5pt/1.55 'Segoe UI',Calibri,Arial,sans-serif;}"
        ".md-canvas{display:flex;justify-content:center;}"
        f".md-page{{box-sizing:border-box;width:{page_w}px;min-height:760px;padding:34px 40px;"
        "background:#FFFFFF;color:#1A1C23;box-shadow:0 6px 24px rgba(0,0,0,.45);border-radius:3px;}"
        "h1,h2,h3,h4{margin:12pt 0 6pt 0;color:#111827;line-height:1.25;}"
        "h1{font-size:18pt;}h2{font-size:14pt;}h3{font-size:12pt;}"
        "p{margin:0 0 8pt 0;word-wrap:break-word;overflow-wrap:anywhere;}"
        "ul,ol{margin:0 0 8pt 18pt;padding:0;}"
        "table{border-collapse:collapse;width:100%;margin:10pt 0;}"
        "th,td{border:1px solid #CBD5E1;padding:5px 8px;text-align:left;vertical-align:top;word-wrap:break-word;}"
        "th{background:#F1F5F9;}"
        "pre{background:#F4F4F6;padding:8px 10px;border-radius:4px;white-space:pre-wrap;word-wrap:break-word;font-size:9.5pt;}"
        "code{font-family:'Consolas','Courier New',monospace;}"
        "a{color:#2563EB;text-decoration:underline;}"
        "img{max-width:100%;height:auto;}"
        f"</style></head><body><div class='md-canvas'><article class='md-page'>{inner}</article></div></body></html>"
    )
    return {
        "html": doc_html,
        "code_html": _render_markdown_code_html(md_text, page_w),
        "page_count": 1,
        "name": source.name,
        "viewer_width": page_w + 64,
    }

