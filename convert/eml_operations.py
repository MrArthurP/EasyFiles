"""Local viewer, header/body editor and converters for RFC 5322 email (.eml) files."""

import base64
import html as html_lib
import re
import sys
import tempfile
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))
from downloads import output_file, temporary_output_dir, with_extension

_CID_SRC_RE = re.compile(r'src\s*=\s*(["\'])cid:([^"\']+)\1', re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_DANGEROUS_BLOCKS_RE = re.compile(
    r"<(script|noscript|iframe|object|embed|applet)\b[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_DANGEROUS_VOID_RE = re.compile(r"<(?:link|base|meta|iframe|embed|object)\b[^>]*>", re.IGNORECASE)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
_BODY_EXTRACT_RE = re.compile(r"<body\b([^>]*)>(.*)</body>", re.IGNORECASE | re.DOTALL)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_EVENT_HANDLER_RE = re.compile(r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
_JS_URL_RE = re.compile(r"(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2", re.IGNORECASE)
_CSS_IMPORT_RE = re.compile(r"@import\b[^;]*;", re.IGNORECASE)
_CSS_REMOTE_URL_RE = re.compile(r"url\(\s*(['\"]?)https?://[^)]*\1\s*\)", re.IGNORECASE)
_BGCOLOR_ATTR_RE = re.compile(r"\bbgcolor\s*=\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s>]+))", re.IGNORECASE)
_STYLE_ATTR_RE = re.compile(r"\bstyle\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.IGNORECASE)
_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_ATTR_SRC_RE = re.compile(r"\bsrc\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)
_ATTR_ALT_RE = re.compile(r"\balt\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)
_ATTR_WIDTH_RE = re.compile(r"\bwidth\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)
_ATTR_HEIGHT_RE = re.compile(r"\bheight\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)
_GENERIC_IMG_ALTS = frozenset({"", "image", "imagem", "img", "spacer", "pixel", "blank", "dot", "logo", "icon", "icone"})
_BR_BLOCK_RE = re.compile(r"<(?:br\s*/?|/p|/div|/li|/tr|/h[1-6])>", re.IGNORECASE)
_WS_LINES_RE = re.compile(r"\n{3,}")


def _validate_eml(source: Path) -> None:
    if source.suffix.lower() != ".eml":
        raise ValueError("selecione um arquivo .eml")
    if not source.is_file():
        raise FileNotFoundError(f"arquivo não encontrado: {source}")


def _load_message(source: Path) -> EmailMessage:
    _validate_eml(source)
    raw = source.read_bytes()
    if not raw.strip():
        raise ValueError("o arquivo .eml está vazio")
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    if not isinstance(msg, EmailMessage):
        raise ValueError("não foi possível interpretar o arquivo .eml")
    return msg


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def _html_to_plain_text(raw_html: str) -> str:
    cleaned = _SCRIPT_STYLE_RE.sub("", raw_html or "")
    cleaned = _BR_BLOCK_RE.sub("\n", cleaned)
    cleaned = _TAG_RE.sub("", cleaned)
    cleaned = html_lib.unescape(cleaned)
    lines = [line.rstrip() for line in cleaned.splitlines()]
    return _WS_LINES_RE.sub("\n\n", "\n".join(lines)).strip()


def _extract_bodies_and_attachments(msg: EmailMessage) -> tuple[str, str, list[dict], dict[str, str]]:
    """Return ``(plain_body, html_body, attachments, cid_data_urls)``."""
    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[dict] = []
    cids: dict[str, str] = {}

    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            ctype = part.get_content_type()
            disp = (part.get_content_disposition() or "").lower()
            filename = part.get_filename()
            cid_raw = (part.get("Content-ID") or "").strip().strip("<>")
            payload = part.get_payload(decode=True) or b""

            if cid_raw and ctype.startswith("image/") and payload:
                encoded = base64.b64encode(payload).decode("ascii")
                cids[cid_raw.lower()] = f"data:{ctype};base64,{encoded}"

            if disp == "attachment" or (filename and ctype not in ("text/plain", "text/html")):
                attachments.append({
                    "name": str(filename or "anexo"),
                    "size": len(payload),
                    "size_label": _format_size(len(payload)),
                    "content_type": ctype,
                })
                continue

            if ctype == "text/plain" and disp != "attachment":
                try:
                    plain_parts.append(str(part.get_content()))
                except Exception:
                    plain_parts.append(payload.decode("utf-8", errors="replace"))
            elif ctype == "text/html" and disp != "attachment":
                try:
                    html_parts.append(str(part.get_content()))
                except Exception:
                    html_parts.append(payload.decode("utf-8", errors="replace"))
    else:
        ctype = msg.get_content_type()
        payload = msg.get_payload(decode=True) or b""
        try:
            text = str(msg.get_content())
        except Exception:
            text = payload.decode("utf-8", errors="replace")
        if ctype == "text/html":
            html_parts.append(text)
        else:
            plain_parts.append(text)

    plain_body = "\n\n".join(p.strip("\r\n") for p in plain_parts if p and p.strip())
    html_body = "\n".join(h for h in html_parts if h and h.strip())
    if not plain_body and html_body:
        plain_body = _html_to_plain_text(html_body)
    return plain_body, html_body, attachments, cids


def _inline_cids(html_body: str, cids: dict[str, str]) -> str:
    if not cids or not html_body:
        return html_body

    def _replace(match: re.Match[str]) -> str:
        quote_char = match.group(1)
        cid_key = match.group(2).strip().strip("<>").lower()
        data_url = cids.get(cid_key)
        if not data_url:
            return match.group(0)
        return f"src={quote_char}{data_url}{quote_char}"

    return _CID_SRC_RE.sub(_replace, html_body)


def _header_value(msg: EmailMessage, name: str) -> str:
    raw = msg.get(name)
    return str(raw).strip() if raw is not None else ""


def read_eml_meta(source: Path) -> dict:
    """Return editable headers, plain-text body, sanitized HTML body and attachments for ``source``."""
    msg = _load_message(source)
    plain_body, html_body, attachments, cids = _extract_bodies_and_attachments(msg)
    safe_html = _SCRIPT_STYLE_RE.sub("", _inline_cids(html_body, cids)) if html_body else ""
    return {
        "name": source.name,
        "from": _header_value(msg, "From"),
        "to": _header_value(msg, "To"),
        "cc": _header_value(msg, "Cc"),
        "bcc": _header_value(msg, "Bcc"),
        "subject": _header_value(msg, "Subject"),
        "date": _header_value(msg, "Date"),
        "body": plain_body,
        "has_html": bool(html_body),
        "html_body": safe_html,
        "attachments": attachments,
    }


def _extract_attr(tag: str, pattern: re.Pattern[str]) -> str:
    match = pattern.search(tag)
    if not match:
        return ""
    return next((g for g in match.groups() if g is not None), "").strip()


def _is_tiny_pixel(tag: str) -> bool:
    for pat in (_ATTR_WIDTH_RE, _ATTR_HEIGHT_RE):
        raw = _extract_attr(tag, pat).lower().replace("px", "").strip()
        if raw.isdigit() and int(raw) <= 2:
            return True
    style = _extract_attr(tag, _STYLE_ATTR_RE).lower().replace(" ", "")
    if "display:none" in style or "visibility:hidden" in style:
        return True
    return False


def _clean_remote_images(html_body: str, *, show_alt: bool = True) -> str:
    """Strip tracking pixels and replace unreachable remote images for crisp offline rendering."""
    def _replace(match: re.Match[str]) -> str:
        tag = match.group(0)
        src = _extract_attr(tag, _ATTR_SRC_RE)
        if not src or src.lower().startswith("data:") or src.lower().startswith("cid:"):
            return tag
        if _is_tiny_pixel(tag):
            return ""
        if src.lower().startswith(("http://", "https://", "//")):
            if not show_alt:
                return ""
            alt = html_lib.unescape(_extract_attr(tag, _ATTR_ALT_RE)).strip()
            if alt.lower() in _GENERIC_IMG_ALTS or len(alt) < 2:
                return ""
            return f'<span class="eml-remote-alt">[{html_lib.escape(alt)}]</span>'
        return ""

    return _IMG_TAG_RE.sub(_replace, html_body)


def _prepare_email_html_parts(
    html_body: str,
    cids: dict[str, str],
    *,
    keep_styles: bool = True,
    offline_images: bool = False,
) -> tuple[str, str, str]:
    """Sanitize and unwrap an email HTML document into ``(extra_css, body_style, inner_html)``."""
    raw = _inline_cids(html_body, cids)
    raw = _DANGEROUS_BLOCKS_RE.sub("", raw)
    raw = _HTML_COMMENT_RE.sub("", raw)

    styles: list[str] = []
    if keep_styles:
        for css in _STYLE_BLOCK_RE.findall(raw):
            cleaned_css = _CSS_IMPORT_RE.sub("", css)
            cleaned_css = _CSS_REMOTE_URL_RE.sub("none", cleaned_css)
            if cleaned_css.strip():
                styles.append(cleaned_css)
    raw = _STYLE_BLOCK_RE.sub("", raw)
    raw = _DANGEROUS_VOID_RE.sub("", raw)

    body_style_parts: list[str] = []
    body_match = _BODY_EXTRACT_RE.search(raw)
    if body_match:
        attrs, inner = body_match.group(1), body_match.group(2)
        bg = _extract_attr(attrs, _BGCOLOR_ATTR_RE)
        if bg:
            body_style_parts.append(f"background-color: {bg}")
        inline_style = _extract_attr(attrs, _STYLE_ATTR_RE)
        if inline_style:
            cleaned_style = _CSS_REMOTE_URL_RE.sub("none", inline_style)
            body_style_parts.append(cleaned_style.strip().rstrip(";"))
        raw = inner

    raw = _EVENT_HANDLER_RE.sub("", raw)
    raw = _JS_URL_RE.sub(r'\1=\2#\2', raw)
    if offline_images:
        raw = _clean_remote_images(raw, show_alt=True)

    return "\n".join(styles), "; ".join(p for p in body_style_parts if p), raw


def _build_eml_html(
    source: Path,
    *,
    dark: bool = False,
    for_pdf: bool = False,
    keep_styles: bool = True,
    offline_images: bool = False,
) -> str:
    msg = _load_message(source)
    plain_body, html_body, attachments, cids = _extract_bodies_and_attachments(msg)

    subject = _header_value(msg, "Subject") or "(Sem assunto)"
    header_rows = []
    for label, hdr in (("De", "From"), ("Para", "To"), ("Cc", "Cc"), ("Cco", "Bcc"), ("Data", "Date")):
        val = _header_value(msg, hdr)
        if val:
            header_rows.append(
                f'<tr><th class="eml-lbl">{label}</th>'
                f'<td class="eml-val">{html_lib.escape(val)}</td></tr>'
            )

    if attachments:
        chips = " ".join(
            f'<span class="eml-att">{html_lib.escape(att["name"])}'
            f' <small>({html_lib.escape(att["size_label"])})</small></span>'
            for att in attachments
        )
        header_rows.append(
            f'<tr><th class="eml-lbl">Anexos</th>'
            f'<td class="eml-val"><div class="eml-atts">{chips}</div></td></tr>'
        )

    extra_css = ""
    if html_body:
        extra_css, body_style, safe_body = _prepare_email_html_parts(
            html_body,
            cids,
            keep_styles=keep_styles,
            offline_images=offline_images,
        )
        style_attr = f' style="{html_lib.escape(body_style, quote=True)}"' if body_style else ""
        body_inner = f'<div class="eml-html-body"{style_attr}>{safe_body}</div>'
    else:
        body_inner = f'<pre class="eml-text-body">{html_lib.escape(plain_body or "(Sem conteúdo)")}</pre>'

    bg = "#15161A" if dark else "#F4F5F7"
    card_bg = "#1E1F24" if dark else "#FFFFFF"
    head_bg = "#1B1C22" if dark else "#F7F8FA"
    text_color = "#F2F2F4" if dark else "#17181C"
    muted = "#9A9CA6" if dark else "#5C6170"
    border = "#34363E" if dark else "#D8DCE4"
    chip_bg = "#2A2C36" if dark else "#EEF1F5"
    body_bg = "#FFFFFF" if html_body else card_bg
    body_text = "#17181C" if html_body else text_color

    imp = " !important" if keep_styles else ""
    print_css = (
        f"@page {{ size: A4; margin: 12mm 10mm; }}\n"
        f"* {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}\n"
        f"body {{ padding: 0{imp}; background: #FFFFFF{imp}; }}\n"
        f".eml-card {{ border: 1px solid #D8DCE4{imp}; border-radius: 8px{imp}; box-shadow: none{imp}; max-width: none{imp}; width: 100%{imp}; }}\n"
        f".eml-html-body {{ overflow: visible{imp}; }}\n"
        f".eml-html-body > table {{ max-width: 100%{imp}; }}\n"
        "tr { page-break-inside: avoid; }\n"
        if for_pdf
        else "@media print { body { padding: 0; background: #fff; } .eml-card { border: 0; box-shadow: none; max-width: none; } }\n"
    )

    extra_style_tag = f"<style>\n{extra_css}\n</style>" if extra_css else ""

    return (
        "<!doctype html>\n"
        '<html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{html_lib.escape(subject)}</title>"
        f"{extra_style_tag}"
        "<style>"
        "html, body { margin: 0; padding: 0; }"
        f"body {{ padding: {'0' if for_pdf else '18px'}{imp}; background: {bg}{imp}; color: {text_color}{imp}; font: 14px/1.55 'Segoe UI', system-ui, sans-serif{imp}; }}"
        f".eml-card {{ box-sizing: border-box{imp}; max-width: {'100%' if for_pdf else '820px'}{imp}; margin: 0 auto{imp}; background: {card_bg}{imp}; border: 1px solid {border}{imp}; border-radius: 10px{imp}; overflow: hidden{imp}; box-shadow: {'none' if for_pdf else ('0 6px 24px rgba(0,0,0,0.35)' if dark else '0 6px 24px rgba(0,0,0,0.08)')}; }}"
        f".eml-card > .eml-head {{ box-sizing: border-box{imp}; padding: 14px 18px{imp}; background: {head_bg}{imp}; border-bottom: 1px solid {border}{imp}; text-align: left{imp}; }}"
        f".eml-card > .eml-head > .eml-subject {{ margin: 0 0 10px 0{imp}; padding: 0{imp}; font: 700 17px/1.3 'Segoe UI', system-ui, sans-serif{imp}; color: {text_color}{imp}; word-break: break-word{imp}; text-align: left{imp}; }}"
        f".eml-head-table {{ width: 100%{imp}; border-collapse: collapse{imp}; border: 0{imp}; margin: 0{imp}; background: transparent{imp}; }}"
        f".eml-head-table tr {{ border: 0{imp}; background: transparent{imp}; }}"
        f".eml-head-table .eml-lbl {{ width: 64px{imp}; padding: 2px 10px 2px 0{imp}; border: 0{imp}; font: 700 12.5px/1.45 'Segoe UI', system-ui, sans-serif{imp}; color: {muted}{imp}; text-align: left{imp}; vertical-align: top{imp}; {'white-space: nowrap' + imp + ';' if keep_styles else ''} background: transparent{imp}; }}"
        f".eml-head-table .eml-val {{ padding: 2px 0{imp}; border: 0{imp}; font: 400 12.5px/1.45 'Segoe UI', system-ui, sans-serif{imp}; color: {text_color}{imp}; text-align: left{imp}; vertical-align: top{imp}; word-break: break-word{imp}; background: transparent{imp}; }}"
        f".eml-atts {{ display: block{imp}; }}"
        f".eml-att {{ display: inline-block{imp}; margin: 1px 4px 1px 0{imp}; padding: 1px 7px{imp}; border-radius: 999px{imp}; background: {chip_bg}{imp}; border: 1px solid {border}{imp}; font-size: 11.5px{imp}; color: {text_color}{imp}; }}"
        f".eml-att small {{ color: {muted}{imp}; }}"
        f".eml-body {{ box-sizing: border-box{imp}; padding: 16px 18px{imp}; background: {body_bg}{imp}; color: {body_text}{imp}; overflow-x: auto; }}"
        f".eml-text-body {{ margin: 0; white-space: pre-wrap; word-break: break-word; font: 13.5px/1.6 'Segoe UI', system-ui, sans-serif; color: {body_text}; }}"
        ".eml-html-body img { max-width: 100%; height: auto; }"
        ".eml-remote-alt { display: inline-block; padding: 1px 5px; border-radius: 4px; background: #F1F5F9; border: 1px solid #CBD5E1; color: #64748B; font: 11px/1.3 'Segoe UI', system-ui, sans-serif; }"
        f"{print_css}"
        "</style></head><body>"
        f'<article class="eml-card"><header class="eml-head"><h1 class="eml-subject">{html_lib.escape(subject)}</h1>'
        f'<table class="eml-head-table"><tbody>{"".join(header_rows)}</tbody></table></header>'
        f'<main class="eml-body">{body_inner}</main></article>'
        "</body></html>"
    )


def render_eml_preview(source: Path) -> dict:
    """Render an EML preview (visual email view + raw source tab) for EasyFiles' internal viewer."""
    _validate_eml(source)
    raw_text = source.read_bytes().decode("utf-8", errors="replace")
    visual_html = _build_eml_html(source, dark=True, keep_styles=True, offline_images=True)
    code_html = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:14px;background:#15161A;color:#E5E7EB;font:12px/1.5 Consolas,'Courier New',monospace;}"
        "pre{margin:0;white-space:pre-wrap;word-break:break-word;}"
        f"</style></head><body><pre>{html_lib.escape(raw_text)}</pre></body></html>"
    )
    return {
        "name": source.name,
        "html": visual_html,
        "code_html": code_html,
        "viewer_width": 860,
    }


def _set_or_remove_header(msg: EmailMessage, header_name: str, value: str | None) -> None:
    if value is None:
        return
    cleaned = str(value).strip()
    while header_name in msg:
        del msg[header_name]
    if cleaned:
        msg[header_name] = cleaned


def _update_plain_body(msg: EmailMessage, new_body: str) -> None:
    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            disp = (part.get_content_disposition() or "").lower()
            if part.get_content_type() == "text/plain" and disp != "attachment":
                part.set_content(new_body, subtype="plain", charset="utf-8")
                return
        # No existing plain-text part found — attach one while keeping HTML/attachments intact.
        new_part = EmailMessage()
        new_part.set_content(new_body, subtype="plain", charset="utf-8")
        msg.attach(new_part)
    else:
        if msg.get_content_type() == "text/plain":
            msg.set_content(new_body, subtype="plain", charset="utf-8")
        else:
            # Preserve existing HTML body while adding the plain text alternative
            orig_html = str(msg.get_content())
            msg.set_content(new_body, subtype="plain", charset="utf-8")
            msg.add_alternative(orig_html, subtype="html")


def edit_eml(
    source: Path,
    output_name: str,
    *,
    from_addr: str | None = None,
    to_addr: str | None = None,
    cc_addr: str | None = None,
    bcc_addr: str | None = None,
    subject: str | None = None,
    date_text: str | None = None,
    body_text: str | None = None,
) -> Path:
    """Create a modified copy of ``source`` updating headers (and optionally plain-text body)."""
    msg = _load_message(source)
    _set_or_remove_header(msg, "From", from_addr)
    _set_or_remove_header(msg, "To", to_addr)
    _set_or_remove_header(msg, "Cc", cc_addr)
    _set_or_remove_header(msg, "Bcc", bcc_addr)
    _set_or_remove_header(msg, "Subject", subject)
    _set_or_remove_header(msg, "Date", date_text)

    if body_text is not None:
        orig_plain, _orig_html, _atts, _cids = _extract_bodies_and_attachments(msg)
        if body_text.replace("\r\n", "\n") != orig_plain.replace("\r\n", "\n"):
            _update_plain_body(msg, body_text)

    out_name = with_extension(output_name, ".eml")
    with output_file(out_name) as (output, file):
        file.write(msg.as_bytes(policy=policy.default))
    return output


def eml_to_html(source: Path, name: str) -> Path:
    """Convert an .eml file into a standalone styled HTML5 document."""
    html_text = _build_eml_html(source, dark=False)
    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(html_text.encode("utf-8"))
    return output


def eml_to_txt(source: Path, name: str) -> Path:
    """Convert an .eml file into a readable UTF-8 plain-text file."""
    meta = read_eml_meta(source)
    lines: list[str] = []
    for label, key in (("De", "from"), ("Para", "to"), ("Cc", "cc"), ("Cco", "bcc"), ("Data", "date"), ("Assunto", "subject")):
        if meta[key]:
            lines.append(f"{label}: {meta[key]}")
    if meta["attachments"]:
        names = ", ".join(f'{a["name"]} ({a["size_label"]})' for a in meta["attachments"])
        lines.append(f"Anexos: {names}")
    if lines:
        lines.append("-" * 60)
    lines.append(meta["body"] or "(Sem conteúdo)")
    out_name = with_extension(name, ".txt")
    with output_file(out_name) as (output, file):
        file.write("\n".join(lines).encode("utf-8"))
    return output


def eml_to_markdown(source: Path, name: str) -> Path:
    """Convert an .eml file into a clean Markdown document."""
    meta = read_eml_meta(source)
    subject = meta["subject"] or source.stem
    lines = [f"# {subject}", ""]
    for label, key in (("De", "from"), ("Para", "to"), ("Cc", "cc"), ("Cco", "bcc"), ("Data", "date")):
        if meta[key]:
            lines.append(f"- **{label}:** {meta[key]}")
    if meta["attachments"]:
        lines.append("- **Anexos:** " + ", ".join(f'`{a["name"]}` ({a["size_label"]})' for a in meta["attachments"]))
    lines.extend(["", "---", "", meta["body"] or "(Sem conteúdo)", ""])
    out_name = with_extension(name, ".md")
    with output_file(out_name) as (output, file):
        file.write("\n".join(lines).encode("utf-8"))
    return output


def eml_to_pdf(source: Path, name: str) -> Path:
    """Convert an .eml file into a PDF document preserving headers, layout and images.

    Uses a locally installed Chromium browser (Microsoft Edge / Chrome) in strictly offline
    headless print-to-PDF mode for faithful layout rendering (tables, Flexbox, colors, CSS),
    falling back cleanly to ``pymupdf.Story`` if no browser binary is available.
    """
    import conversions

    out_name = with_extension(name, ".pdf")
    rich_html = _build_eml_html(source, dark=False, for_pdf=True, keep_styles=True, offline_images=True)
    pdf_bytes = conversions._html_to_pdf_via_chromium(rich_html)
    if pdf_bytes is None:
        fallback_html = _build_eml_html(source, dark=False, for_pdf=True, keep_styles=False, offline_images=True)
        pdf_bytes = conversions._html_string_to_pdf_bytes(fallback_html)

    with output_file(out_name) as (output, file):
        file.write(pdf_bytes)
    return output


def eml_to_word(source: Path, name: str) -> Path:
    """Convert an .eml file into a Word (.docx) document."""
    import conversions

    out_name = with_extension(name, ".docx")
    with tempfile.TemporaryDirectory(prefix="easyfiles_eml_docx_") as temp:
        temp_dir = Path(temp)
        with temporary_output_dir(temp_dir):
            html_path = eml_to_html(source, f"{source.stem}.html")
        return conversions.html_to_word(html_path, out_name)
