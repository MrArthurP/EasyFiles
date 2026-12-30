"""Render PowerPoint (.pptx) presentations into self-contained HTML slides for the in-app viewer."""

import base64
import html as html_lib
import io
import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.dml import MSO_COLOR_TYPE, MSO_FILL, MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.shapes.picture import Picture
from pptx.shapes.placeholder import PlaceholderPicture

_ALIGN_CSS = {
    PP_ALIGN.LEFT: "left",
    PP_ALIGN.CENTER: "center",
    PP_ALIGN.RIGHT: "right",
    PP_ALIGN.JUSTIFY: "justify",
}

_ANCHOR_CSS = {
    MSO_ANCHOR.TOP: "flex-start",
    MSO_ANCHOR.MIDDLE: "center",
    MSO_ANCHOR.BOTTOM: "flex-end",
}

_THEME_XML_MAP = {
    MSO_THEME_COLOR.DARK_1: "dk1",
    MSO_THEME_COLOR.TEXT_1: "dk1",
    MSO_THEME_COLOR.LIGHT_1: "lt1",
    MSO_THEME_COLOR.BACKGROUND_1: "lt1",
    MSO_THEME_COLOR.DARK_2: "dk2",
    MSO_THEME_COLOR.TEXT_2: "dk2",
    MSO_THEME_COLOR.LIGHT_2: "lt2",
    MSO_THEME_COLOR.BACKGROUND_2: "lt2",
    MSO_THEME_COLOR.ACCENT_1: "accent1",
    MSO_THEME_COLOR.ACCENT_2: "accent2",
    MSO_THEME_COLOR.ACCENT_3: "accent3",
    MSO_THEME_COLOR.ACCENT_4: "accent4",
    MSO_THEME_COLOR.ACCENT_5: "accent5",
    MSO_THEME_COLOR.ACCENT_6: "accent6",
    MSO_THEME_COLOR.HYPERLINK: "hlink",
    MSO_THEME_COLOR.FOLLOWED_HYPERLINK: "folHlink",
}

_DEFAULT_THEME = {
    "dk1": "#111827",
    "lt1": "#FFFFFF",
    "dk2": "#1F2937",
    "lt2": "#F3F4F6",
    "accent1": "#3B82F6",
    "accent2": "#F97316",
    "accent3": "#6B7280",
    "accent4": "#EAB308",
    "accent5": "#0EA5E9",
    "accent6": "#22C55E",
    "hlink": "#2563EB",
    "folHlink": "#7C3AED",
}

_THEME_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme"


_SAFE_LINK_RE = re.compile(r"^(?:https?://|mailto:)", re.I)


def _extract_theme_colors(presentation: Presentation) -> dict[str, str]:
    colors = dict(_DEFAULT_THEME)
    try:
        master = presentation.slide_masters[0]
    except IndexError:
        return colors
    theme_part = None
    for rel in master.part.rels.values():
        if rel.reltype == _THEME_REL:
            theme_part = rel.target_part
            break
    if theme_part is None:
        return colors
    try:
        from lxml import etree

        root = etree.fromstring(theme_part.blob)
        clr_scheme = root.find(f".//{qn('a:clrScheme')}")
        if clr_scheme is None:
            return colors
        for child in clr_scheme:
            local = child.tag.split("}", 1)[-1]
            srgb = child.find(qn("a:srgbClr"))
            if srgb is not None and srgb.get("val"):
                colors[local] = f"#{srgb.get('val')}"
                continue
            sys_clr = child.find(qn("a:sysClr"))
            if sys_clr is not None and sys_clr.get("lastClr"):
                colors[local] = f"#{sys_clr.get('lastClr')}"
    except Exception:
        pass
    return colors


def _apply_brightness(hex_color: str, brightness: float) -> str:
    if not brightness:
        return hex_color
    raw = hex_color.lstrip("#")
    if len(raw) != 6:
        return hex_color
    r, g, b = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    if brightness > 0:
        r = round(r + (255 - r) * brightness)
        g = round(g + (255 - g) * brightness)
        b = round(b + (255 - b) * brightness)
    else:
        factor = 1.0 + brightness
        r = round(r * factor)
        g = round(g * factor)
        b = round(b * factor)
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def _luminance(hex_color: str) -> float:
    raw = hex_color.lstrip("#")
    if len(raw) != 6:
        return 1.0
    r, g, b = int(raw[0:2], 16) / 255.0, int(raw[2:4], 16) / 255.0, int(raw[4:6], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _resolve_color(color_format, theme_colors: dict[str, str]) -> str | None:
    if color_format is None:
        return None
    try:
        ctype = color_format.type
    except (AttributeError, TypeError, ValueError):
        return None
    base: str | None = None
    if ctype == MSO_COLOR_TYPE.RGB and color_format.rgb is not None:
        base = f"#{color_format.rgb}"
    elif ctype == MSO_COLOR_TYPE.SCHEME:
        key = _THEME_XML_MAP.get(color_format.theme_color)
        if key:
            base = theme_colors.get(key)
    if not base:
        return None
    try:
        brightness = float(getattr(color_format, "brightness", 0.0) or 0.0)
    except (TypeError, ValueError):
        brightness = 0.0
    return _apply_brightness(base, brightness)


def _fill_css(fill, theme_colors: dict[str, str]) -> tuple[str | None, float | None]:
    if fill is None:
        return None, None
    try:
        ftype = fill.type
    except (AttributeError, TypeError, ValueError):
        return None, None
    if ftype == MSO_FILL.SOLID:
        color = _resolve_color(fill.fore_color, theme_colors)
        if color:
            return f"background-color:{color};", _luminance(color)
    elif ftype == MSO_FILL.GRADIENT:
        stops = []
        lums = []
        for stop in getattr(fill, "gradient_stops", ()):
            color = _resolve_color(stop.color, theme_colors)
            if color:
                pos = round(float(getattr(stop, "position", 0.0) or 0.0) * 100)
                stops.append(f"{color} {pos}%")
                lums.append(_luminance(color))
        if len(stops) >= 2:
            angle = round((float(getattr(fill, "gradient_angle", 0.0) or 0.0) + 90.0) % 360.0)
            avg_lum = sum(lums) / len(lums)
            return f"background-image:linear-gradient({angle}deg, {', '.join(stops)});", avg_lum
        if len(stops) == 1:
            color = stops[0].split()[0]
            return f"background-color:{color};", lums[0]
    return None, None


def _blob_to_data_url(blob: bytes, content_type: str | None) -> str | None:
    if not blob:
        return None
    ctype = (content_type or "image/png").lower()
    if ctype in ("image/x-wmf", "image/x-emf", "image/emf", "image/wmf"):
        try:
            with Image.open(io.BytesIO(blob)) as im:
                buf = io.BytesIO()
                im.convert("RGBA").save(buf, format="PNG")
                blob = buf.getvalue()
                ctype = "image/png"
        except Exception:
            return None
    elif not ctype.startswith("image/"):
        ctype = "image/png"
    encoded = base64.b64encode(blob).decode("ascii")
    return f"data:{ctype};base64,{encoded}"


def _bg_blip_data_url(owner) -> str | None:
    el = getattr(owner, "_element", None)
    part = getattr(owner, "part", None)
    if el is None or part is None:
        return None
    bg = el.find(f".//{qn('p:bg')}/{qn('p:bgPr')}/{qn('a:blipFill')}/{qn('a:blip')}")
    if bg is None:
        return None
    rid = bg.get(qn("r:embed")) or bg.get(qn("r:link"))
    if not rid:
        return None
    rel = part.rels.get(rid)
    if rel is None or rel.is_external:
        return None
    target = rel.target_part
    return _blob_to_data_url(target.blob, getattr(target, "content_type", None))


def _slide_background_css(slide, theme_colors: dict[str, str]) -> tuple[str, bool]:
    owners = [slide]
    layout = getattr(slide, "slide_layout", None)
    if layout is not None:
        owners.append(layout)
        master = getattr(layout, "slide_master", None)
        if master is not None:
            owners.append(master)

    for owner in owners:
        try:
            bg = owner.background
            css, lum = _fill_css(bg.fill, theme_colors)
            if css:
                return css, (lum is not None and lum < 0.45)
        except Exception:
            pass
        img_url = _bg_blip_data_url(owner)
        if img_url:
            return (
                f'background-image:url("{img_url}");background-size:cover;background-position:center;',
                False,
            )
    return "background-color:#FFFFFF;", False


def _line_css(shape, theme_colors: dict[str, str], font_scale: float) -> str:
    try:
        line = shape.line
        if line is None or line.fill.type != MSO_FILL.SOLID:
            return ""
        color = _resolve_color(line.color, theme_colors)
        if not color:
            return ""
        width_pt = (float(line.width) / 12700.0) if line.width else 1.0
        width_px = max(1.0, width_pt * font_scale)
        return f"border:{width_px:.2f}px solid {color};"
    except Exception:
        return ""


def _bullet_prefix(paragraph, shape, idx_counters: dict[int, int]) -> str | None:
    ppr = paragraph._p.find(qn("a:pPr"))
    level = int(getattr(paragraph, "level", 0) or 0)
    if ppr is not None:
        if ppr.find(qn("a:buNone")) is not None:
            return None
        bu_char = ppr.find(qn("a:buChar"))
        if bu_char is not None:
            return bu_char.get("char") or "•"
        if ppr.find(qn("a:buAutoNum")) is not None:
            idx_counters[level] = idx_counters.get(level, 0) + 1
            return f"{idx_counters[level]}."
    try:
        if shape is not None and getattr(shape, "is_placeholder", False):
            ptype = shape.placeholder_format.type
            if ptype in (PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.OBJECT) and paragraph.text.strip():
                if level > 0 or (ppr is not None and ppr.get("marL")):
                    return "•" if level == 0 else "◦"
    except Exception:
        pass
    return None


def _run_html(run, paragraph, theme_colors: dict[str, str], font_scale: float, default_color: str) -> str:
    text = run.text or ""
    escaped = html_lib.escape(text).replace("\n", "<br>")
    if not escaped:
        return ""
    font = run.font
    p_font = getattr(paragraph, "font", None)
    styles: list[str] = []

    size = getattr(font, "size", None) or (getattr(p_font, "size", None) if p_font is not None else None)
    pt = (float(size) / 12700.0) if size else 15.0
    styles.append(f"font-size:{max(7.0, pt * font_scale):.2f}px")

    family = getattr(font, "name", None) or (getattr(p_font, "name", None) if p_font is not None else None)
    if family:
        safe_fam = html_lib.escape(family, quote=True)
        styles.append(f"font-family:'{safe_fam}','Segoe UI',Arial,sans-serif")

    bold = getattr(font, "bold", None)
    if bold is None and p_font is not None:
        bold = getattr(p_font, "bold", None)
    if bold:
        styles.append("font-weight:700")

    italic = getattr(font, "italic", None)
    if italic is None and p_font is not None:
        italic = getattr(p_font, "italic", None)
    if italic:
        styles.append("font-style:italic")

    underline = getattr(font, "underline", None)
    if underline:
        styles.append("text-decoration:underline")

    color = _resolve_color(getattr(font, "color", None), theme_colors)
    if not color and p_font is not None:
        color = _resolve_color(getattr(p_font, "color", None), theme_colors)
    styles.append(f"color:{color or default_color}")

    span = f'<span style="{";".join(styles)};">{escaped}</span>'
    try:
        href = run.hyperlink.address if run.hyperlink is not None else None
    except Exception:
        href = None
    if href and _SAFE_LINK_RE.match(href):
        return f'<a class="ppt-link" href="{html_lib.escape(href, quote=True)}" target="_blank" rel="noopener">{span}</a>'
    return span


def _text_frame_html(
    frame,
    theme_colors: dict[str, str],
    font_scale: float,
    default_color: str,
    *,
    shape=None,
) -> str:
    paragraphs_html: list[str] = []
    idx_counters: dict[int, int] = {}
    for paragraph in frame.paragraphs:
        align = _ALIGN_CSS.get(getattr(paragraph, "alignment", None), "left")
        level = max(0, int(getattr(paragraph, "level", 0) or 0))
        indent_px = round(level * 14 * font_scale)
        p_styles = [f"text-align:{align}", f"padding-left:{indent_px}px"]
        if paragraph.space_before:
            p_styles.append(f"margin-top:{float(paragraph.space_before) / 12700.0 * font_scale:.1f}px")
        if paragraph.space_after:
            p_styles.append(f"margin-bottom:{float(paragraph.space_after) / 12700.0 * font_scale:.1f}px")

        runs = [
            _run_html(run, paragraph, theme_colors, font_scale, default_color)
            for run in paragraph.runs
        ]
        inner = "".join(runs)
        if not inner and (paragraph.text or "").strip():
            fallback_pt = 15.0 * font_scale
            inner = f'<span style="font-size:{fallback_pt:.2f}px;color:{default_color};">{html_lib.escape(paragraph.text)}</span>'
        if not inner:
            inner = "&nbsp;"
        bullet = _bullet_prefix(paragraph, shape, idx_counters)
        if bullet:
            bullet_esc = html_lib.escape(bullet)
            inner = f'<span class="ppt-bullet" style="color:{default_color};">{bullet_esc}</span><span class="ppt-li-text">{inner}</span>'
            p_styles.append("display:flex;gap:6px;align-items:baseline")
        paragraphs_html.append(f'<p class="ppt-p" style="{";".join(p_styles)};">{inner}</p>')

    pad_l = round((float(frame.margin_left or 91440) / 9525.0) * (font_scale / (96.0 / 72.0)))
    pad_r = round((float(frame.margin_right or 91440) / 9525.0) * (font_scale / (96.0 / 72.0)))
    pad_t = round((float(frame.margin_top or 45720) / 9525.0) * (font_scale / (96.0 / 72.0)))
    pad_b = round((float(frame.margin_bottom or 45720) / 9525.0) * (font_scale / (96.0 / 72.0)))
    justify = _ANCHOR_CSS.get(getattr(frame, "vertical_anchor", None), "flex-start")
    return (
        f'<div class="ppt-tf" style="justify-content:{justify};'
        f'padding:{pad_t}px {pad_r}px {pad_b}px {pad_l}px;">'
        + "".join(paragraphs_html)
        + "</div>"
    )


def _table_html(table, theme_colors: dict[str, str], font_scale: float, default_color: str) -> str:
    total_w = sum(max(1, int(col.width)) for col in table.columns) or 1
    cols_html = "".join(
        f'<col style="width:{(int(col.width) / total_w) * 100:.3f}%;">'
        for col in table.columns
    )
    rows_html: list[str] = []
    for row in table.rows:
        cells_html: list[str] = []
        for cell in row.cells:
            if cell.is_spanned:
                continue
            attrs = []
            if cell.span_width > 1:
                attrs.append(f'colspan="{cell.span_width}"')
            if cell.span_height > 1:
                attrs.append(f'rowspan="{cell.span_height}"')
            fill_css, cell_lum = _fill_css(getattr(cell, "fill", None), theme_colors)
            cell_default = "#F8FAFC" if (cell_lum is not None and cell_lum < 0.45) else "#111827"
            if fill_css is None:
                cell_default = default_color
            style_bits = ["border:1px solid #CBD5E1;vertical-align:middle;"]
            if fill_css:
                style_bits.append(fill_css)
            content = _text_frame_html(cell.text_frame, theme_colors, font_scale, cell_default)
            attr_str = f" {' '.join(attrs)}" if attrs else ""
            cells_html.append(f'<td{attr_str} style="{"".join(style_bits)}">{content}</td>')
        rows_html.append(f"<tr>{''.join(cells_html)}</tr>")
    return f'<table class="ppt-table"><colgroup>{cols_html}</colgroup><tbody>{"".join(rows_html)}</tbody></table>'


def _group_child_bounds(group) -> tuple[int, int, int, int]:
    try:
        xfrm = group._element.xfrm
        if xfrm is not None and xfrm.chOff is not None and xfrm.chExt is not None:
            cx = int(xfrm.chExt.cx or group.width or 1)
            cy = int(xfrm.chExt.cy or group.height or 1)
            return int(xfrm.chOff.x or 0), int(xfrm.chOff.y or 0), max(1, cx), max(1, cy)
    except Exception:
        pass
    return 0, 0, max(1, int(group.width or 1)), max(1, int(group.height or 1))


def _render_shape(
    shape,
    *,
    origin_x: int,
    origin_y: int,
    container_w: int,
    container_h: int,
    theme_colors: dict[str, str],
    font_scale: float,
    slide_dark: bool,
) -> str:
    left_emu = int(getattr(shape, "left", 0) or 0) - origin_x
    top_emu = int(getattr(shape, "top", 0) or 0) - origin_y
    width_emu = max(1, int(getattr(shape, "width", 1) or 1))
    height_emu = max(1, int(getattr(shape, "height", 1) or 1))

    left_pct = (left_emu / max(1, container_w)) * 100.0
    top_pct = (top_emu / max(1, container_h)) * 100.0
    width_pct = (width_emu / max(1, container_w)) * 100.0
    height_pct = (height_emu / max(1, container_h)) * 100.0

    rot = float(getattr(shape, "rotation", 0.0) or 0.0)
    rot_css = f"transform:rotate({rot:.2f}deg);" if abs(rot) > 0.05 else ""
    box_style = (
        f"left:{left_pct:.3f}%;top:{top_pct:.3f}%;"
        f"width:{width_pct:.3f}%;height:{height_pct:.3f}%;{rot_css}"
    )

    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        ch_x, ch_y, ch_w, ch_h = _group_child_bounds(shape)
        children = "".join(
            _render_shape(
                child,
                origin_x=ch_x,
                origin_y=ch_y,
                container_w=ch_w,
                container_h=ch_h,
                theme_colors=theme_colors,
                font_scale=font_scale,
                slide_dark=slide_dark,
            )
            for child in shape.shapes
        )
        return f'<div class="ppt-shape ppt-group" style="{box_style}">{children}</div>'

    if shape.shape_type == MSO_SHAPE_TYPE.LINE:
        stroke = "#64748B"
        stroke_w = 2.0
        try:
            resolved = _resolve_color(shape.line.color, theme_colors)
            if resolved:
                stroke = resolved
            if shape.line.width:
                stroke_w = max(1.0, (float(shape.line.width) / 12700.0) * font_scale)
        except Exception:
            pass
        return (
            f'<div class="ppt-shape ppt-line" style="{box_style}">'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" width="100%" height="100%">'
            f'<line x1="0" y1="50" x2="100" y2="50" stroke="{stroke}" stroke-width="{stroke_w:.2f}" vector-effect="non-scaling-stroke"/>'
            f"</svg></div>"
        )

    if isinstance(shape, (Picture, PlaceholderPicture)):
        try:
            src = _blob_to_data_url(shape.image.blob, shape.image.content_type)
        except Exception:
            src = None
        if not src:
            return ""
        border = _line_css(shape, theme_colors, font_scale)
        return (
            f'<div class="ppt-shape ppt-pic" style="{box_style}{border}">'
            f'<img src="{src}" alt="" style="width:100%;height:100%;object-fit:fill;display:block;">'
            f"</div>"
        )

    if getattr(shape, "has_table", False):
        default_color = "#F8FAFC" if slide_dark else "#111827"
        return (
            f'<div class="ppt-shape" style="{box_style}">'
            f"{_table_html(shape.table, theme_colors, font_scale, default_color)}"
            f"</div>"
        )

    fill_css, fill_lum = _fill_css(getattr(shape, "fill", None), theme_colors)
    border_css = _line_css(shape, theme_colors, font_scale)
    radius_css = ""
    try:
        atype = shape.auto_shape_type
        if atype == MSO_SHAPE.OVAL:
            radius_css = "border-radius:50%;"
        elif atype == MSO_SHAPE.ROUNDED_RECTANGLE:
            radius_css = "border-radius:10px;"
    except Exception:
        pass

    is_dark = (fill_lum < 0.45) if fill_lum is not None else slide_dark
    default_color = "#F8FAFC" if is_dark else "#111827"
    inner = ""
    if getattr(shape, "has_text_frame", False):
        inner = _text_frame_html(
            shape.text_frame, theme_colors, font_scale, default_color, shape=shape,
        )

    if not fill_css and not border_css and not inner:
        return ""
    return f'<div class="ppt-shape" style="{box_style}{fill_css or ""}{border_css}{radius_css}">{inner}</div>'


def render_pptx_preview(source: Path) -> dict:
    """Render a PowerPoint .pptx presentation into HTML slides with speaker notes."""
    if source.suffix.lower() != ".pptx":
        raise ValueError("O visualizador interno suporta apenas apresentações .pptx.")

    presentation = Presentation(source)
    theme_colors = _extract_theme_colors(presentation)

    emu_w = max(1, int(presentation.slide_width or 9144000))
    emu_h = max(1, int(presentation.slide_height or 6858000))
    raw_px_w = emu_w / 9525.0
    slide_w_px = max(640, min(900, round(raw_px_w)))
    slide_h_px = max(240, round(slide_w_px * (emu_h / emu_w)))
    font_scale = (slide_w_px / raw_px_w) * (96.0 / 72.0)

    total_slides = len(presentation.slides)
    slides_html: list[str] = []
    for index, slide in enumerate(presentation.slides, start=1):
        bg_css, slide_dark = _slide_background_css(slide, theme_colors)
        shapes_html = "".join(
            _render_shape(
                shape,
                origin_x=0,
                origin_y=0,
                container_w=emu_w,
                container_h=emu_h,
                theme_colors=theme_colors,
                font_scale=font_scale,
                slide_dark=slide_dark,
            )
            for shape in slide.shapes
        )
        notes_block = ""
        if slide.has_notes_slide:
            notes_text = slide.notes_slide.notes_text_frame.text.strip()
            if notes_text:
                escaped_notes = "<br>".join(html_lib.escape(line) for line in notes_text.splitlines())
                notes_block = f'<div class="ppt-notes"><strong>Notas do apresentador:</strong> {escaped_notes}</div>'

        slides_html.append(
            f'<section class="ppt-slide-wrap">'
            f'<div class="ppt-slide-head">Slide {index} de {total_slides}</div>'
            f'<article class="ppt-slide" style="width:{slide_w_px}px;height:{slide_h_px}px;{bg_css}">'
            f"{shapes_html}"
            f"</article>"
            f"{notes_block}"
            f"</section>"
        )

    if not slides_html:
        slides_html.append(
            '<section class="ppt-slide-wrap">'
            f'<article class="ppt-slide ppt-empty" style="width:{slide_w_px}px;height:{slide_h_px}px;">'
            "Apresentação sem slides."
            "</article></section>"
        )

    doc_html = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:12px;background:#16171C;color:#F2F2F4;"
        "font:13px/1.4 'Segoe UI',Calibri,Arial,sans-serif;}"
        ".ppt-deck{display:flex;flex-direction:column;align-items:center;gap:18px;}"
        ".ppt-slide-wrap{display:flex;flex-direction:column;align-items:center;gap:6px;}"
        f".ppt-slide-head{{width:{slide_w_px}px;color:#9A9CA6;font-size:11px;font-weight:600;}}"
        ".ppt-slide{position:relative;overflow:hidden;box-shadow:0 8px 28px rgba(0,0,0,.5);border-radius:4px;background:#FFFFFF;}"
        ".ppt-empty{display:flex;align-items:center;justify-content:center;color:#6B7280;font-size:15px;}"
        ".ppt-shape{position:absolute;box-sizing:border-box;overflow:visible;transform-origin:center center;}"
        ".ppt-tf{width:100%;height:100%;box-sizing:border-box;display:flex;flex-direction:column;overflow:hidden;}"
        ".ppt-p{margin:0;word-wrap:break-word;overflow-wrap:anywhere;line-height:1.22;}"
        ".ppt-bullet{flex:none;font-weight:600;}"
        ".ppt-li-text{flex:1;min-width:0;}"
        ".ppt-link{color:inherit;text-decoration:underline;}"
        ".ppt-table{width:100%;height:100%;border-collapse:collapse;table-layout:fixed;}"
        ".ppt-table td{padding:3px 5px;}"
        f".ppt-notes{{width:{slide_w_px}px;box-sizing:border-box;padding:8px 10px;border-radius:6px;"
        "background:#1E2027;border:1px solid #30333D;color:#D1D5DB;font-size:12px;line-height:1.4;}"
        "</style></head><body><div class='ppt-deck'>"
        + "".join(slides_html)
        + "</div></body></html>"
    )
    return {
        "html": doc_html,
        "page_count": total_slides,
        "name": source.name,
        "viewer_width": slide_w_px + 64,
    }


def render_pptx_slides(source: Path) -> dict:
    """Render each slide of a ``.pptx`` as standalone HTML for the interactive slide organizer."""
    if source.suffix.lower() != ".pptx":
        raise ValueError("O organizador visual suporta apenas apresentações .pptx.")

    presentation = Presentation(source)
    theme_colors = _extract_theme_colors(presentation)
    emu_w = max(1, int(presentation.slide_width or 9144000))
    emu_h = max(1, int(presentation.slide_height or 6858000))
    raw_px_w = emu_w / 9525.0
    slide_w_px = max(640, min(900, round(raw_px_w)))
    slide_h_px = max(240, round(slide_w_px * (emu_h / emu_w)))
    font_scale = (slide_w_px / raw_px_w) * (96.0 / 72.0)

    slides_out: list[dict] = []
    for index, slide in enumerate(presentation.slides, start=1):
        bg_css, slide_dark = _slide_background_css(slide, theme_colors)
        shapes_html = "".join(
            _render_shape(
                shape,
                origin_x=0,
                origin_y=0,
                container_w=emu_w,
                container_h=emu_h,
                theme_colors=theme_colors,
                font_scale=font_scale,
                slide_dark=slide_dark,
            )
            for shape in slide.shapes
        )
        title_text = ""
        for shape in slide.shapes:
            if shape.has_text_frame:
                candidate = shape.text_frame.text.strip().splitlines()
                if candidate and candidate[0].strip():
                    title_text = candidate[0].strip()[:60]
                    break
        doc_html = (
            "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>"
            "html,body{margin:0;padding:0;background:#16171C;overflow:auto;font:13px/1.4 'Segoe UI',Calibri,Arial,sans-serif;"
            "scrollbar-width:thin;scrollbar-color:#3F4452 transparent;}"
            "::-webkit-scrollbar{width:7px;height:7px;}"
            "::-webkit-scrollbar-track{background:transparent;}"
            "::-webkit-scrollbar-thumb{background:#3F4452;border-radius:999px;}"
            "::-webkit-scrollbar-thumb:hover{background:#52586A;}"
            ".ppt-stage{display:flex;justify-content:center;align-items:flex-start;padding:12px;min-height:100%;box-sizing:border-box;}"
            ".ppt-slide{position:relative;overflow:hidden;box-shadow:0 8px 28px rgba(0,0,0,.5);border-radius:4px;background:#FFFFFF;flex:none;}"
            ".ppt-shape{position:absolute;box-sizing:border-box;overflow:visible;transform-origin:center center;}"
            ".ppt-tf{width:100%;height:100%;box-sizing:border-box;display:flex;flex-direction:column;overflow:hidden;}"
            ".ppt-p{margin:0;word-wrap:break-word;overflow-wrap:anywhere;line-height:1.22;}"
            ".ppt-bullet{flex:none;font-weight:600;}"
            ".ppt-li-text{flex:1;min-width:0;}"
            ".ppt-link{color:inherit;text-decoration:underline;}"
            ".ppt-table{width:100%;height:100%;border-collapse:collapse;table-layout:fixed;}"
            ".ppt-table td{padding:3px 5px;}"
            "</style></head><body><div class='ppt-stage'>"
            f'<article class="ppt-slide" style="width:{slide_w_px}px;height:{slide_h_px}px;{bg_css}">{shapes_html}</article>'
            "</div></body></html>"
        )
        slides_out.append({
            "index": index,
            "title": title_text or f"Slide {index}",
            "width": slide_w_px,
            "height": slide_h_px,
            "html": doc_html,
        })

    return {
        "name": source.name,
        "slide_count": len(slides_out),
        "width": slide_w_px,
        "height": slide_h_px,
        "slides": slides_out,
    }
