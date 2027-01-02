"""PDF vector line extraction, inline SVG overlay, and PyMuPDF-guided pdf2docx polishing."""

import re
import shutil
import sys
import tempfile
from bisect import bisect_left
from pathlib import Path

_MAIN_DIR = str(Path(__file__).resolve().parent.parent / "main")
if _MAIN_DIR not in sys.path:
    sys.path.insert(0, _MAIN_DIR)

from downloads import output_file, with_extension  # noqa: E402

_WS_RUN_RE = re.compile(r"\s+")


def _rgb_to_hex(color, default: str = "444444") -> str:
    if not color or len(color) < 3:
        return default
    r, g, b = (max(0, min(255, int(round(float(c) * 255)))) for c in color[:3])
    return f"{r:02X}{g:02X}{b:02X}"


def _is_dashed_spec(dashes) -> bool:
    if not dashes:
        return False
    text = str(dashes).strip()
    return bool(text) and not text.startswith("[]")


def _extract_pdf_horizontal_lines(page) -> list[dict]:
    """Extract thin horizontal vector lines and filled thin horizontal bars from a PDF page."""
    raw: list[dict] = []
    for dr in page.get_drawings():
        rect = dr.get("rect")
        if rect is None:
            continue
        x0, y0, x1, y1 = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
        w = x1 - x0
        h = y1 - y0
        if w < 18.0:
            continue
        items = dr.get("items") or ()
        # Pure horizontal line stroke or thin horizontal bar/rectangle
        if h <= 3.2:
            stroke_color = dr.get("color")
            fill_color = dr.get("fill")
            if stroke_color is None and fill_color is None:
                continue
            color = stroke_color if stroke_color is not None else fill_color
            thickness = max(float(dr.get("width") or 0.0), h if h > 0.25 else 0.75)
            y = (y0 + y1) / 2.0
            raw.append({
                "x0": x0,
                "x1": x1,
                "y": y,
                "width": w,
                "thickness": min(max(thickness, 0.5), 4.5),
                "color_hex": _rgb_to_hex(color),
                "dashed": _is_dashed_spec(dr.get("dashes")),
            })
        elif any(it and it[0] == "l" for it in items) and dr.get("color") is not None:
            lw = max(float(dr.get("width") or 0.75), 0.5)
            col_hex = _rgb_to_hex(dr.get("color"))
            dashed = _is_dashed_spec(dr.get("dashes"))
            for it in items:
                if it and it[0] == "l" and len(it) >= 3:
                    p1, p2 = it[1], it[2]
                    if abs(float(p1.y) - float(p2.y)) <= 1.2 and abs(float(p1.x) - float(p2.x)) >= 18.0:
                        lx0, lx1 = sorted((float(p1.x), float(p2.x)))
                        raw.append({
                            "x0": lx0,
                            "x1": lx1,
                            "y": (float(p1.y) + float(p2.y)) / 2.0,
                            "width": lx1 - lx0,
                            "thickness": min(lw, 4.5),
                            "color_hex": col_hex,
                            "dashed": dashed,
                        })

    # Deduplicate nearly identical overlapping horizontal segments
    raw.sort(key=lambda item: (round(item["y"], 1), round(item["x0"], 1), -item["width"]))
    dedup: list[dict] = []
    for seg in raw:
        if any(
            abs(seg["y"] - prev["y"]) <= 1.5
            and abs(seg["x0"] - prev["x0"]) <= 2.5
            and abs(seg["x1"] - prev["x1"]) <= 2.5
            for prev in dedup
        ):
            continue
        dedup.append(seg)
    return dedup


def _extract_pdf_page_svg(page) -> str:
    """Render PDF vector strokes and filled rectangles into an inline SVG background layer."""
    rect = page.rect
    w_pt = max(1.0, float(rect.width))
    h_pt = max(1.0, float(rect.height))
    elements: list[str] = []
    for dr in page.get_drawings():
        items = dr.get("items") or ()
        if not items:
            continue
        fill = dr.get("fill")
        stroke = dr.get("color")
        if fill is None and stroke is None:
            continue
        fill_attr = f"#{_rgb_to_hex(fill)}" if fill is not None else "none"
        stroke_attr = f"#{_rgb_to_hex(stroke)}" if stroke is not None else "none"
        stroke_w = max(0.25, float(dr.get("width") or 0.75)) if stroke is not None else 0.0
        dash_attr = ""
        if stroke is not None and _is_dashed_spec(dr.get("dashes")):
            dash_attr = ' stroke-dasharray="3,2"'
        for it in items:
            kind = it[0]
            if kind == "l" and len(it) >= 3 and stroke is not None:
                p1, p2 = it[1], it[2]
                elements.append(
                    f'<line x1="{float(p1.x):.2f}" y1="{float(p1.y):.2f}" '
                    f'x2="{float(p2.x):.2f}" y2="{float(p2.y):.2f}" '
                    f'stroke="{stroke_attr}" stroke-width="{stroke_w:.2f}"{dash_attr}/>'
                )
            elif kind == "re" and len(it) >= 2:
                r = it[1]
                rw = max(0.0, float(r.width))
                rh = max(0.0, float(r.height))
                if rw <= 0.0 and rh <= 0.0:
                    continue
                sw_part = f' stroke="{stroke_attr}" stroke-width="{stroke_w:.2f}"{dash_attr}' if stroke is not None else ' stroke="none"'
                elements.append(
                    f'<rect x="{float(r.x0):.2f}" y="{float(r.y0):.2f}" '
                    f'width="{rw:.2f}" height="{rh:.2f}" fill="{fill_attr}"{sw_part}/>'
                )
    if not elements:
        return ""
    return (
        f'<svg class="ef-pdf-vec" viewBox="0 0 {w_pt:.2f} {h_pt:.2f}" '
        f'width="{w_pt:.2f}pt" height="{h_pt:.2f}pt" '
        f'xmlns="http://www.w3.org/2000/svg">'
        + "".join(elements)
        + "</svg>"
    )


def _line_matches_blank_after(line_bbox, seg: dict) -> bool:
    """Return True when a horizontal vector segment lies immediately after a text line on its baseline."""
    _lx0, ly0, lx1, ly1 = (float(v) for v in line_bbox)
    lh = max(1.0, ly1 - ly0)
    if not (ly0 + 0.35 * lh <= seg["y"] <= ly1 + 5.0):
        return False
    gap = seg["x0"] - lx1
    return -8.0 <= gap <= 36.0




def _set_paragraph_border(
    paragraph,
    side: str = "bottom",
    color_hex: str = "9CA3AF",
    sz: int = 6,
    val: str = "single",
    space: int = 2,
) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    edge = p_bdr.find(qn(f"w:{side}"))
    if edge is None:
        edge = OxmlElement(f"w:{side}")
        p_bdr.append(edge)
    edge.set(qn("w:val"), val)
    edge.set(qn("w:sz"), str(max(2, min(48, int(sz)))))
    edge.set(qn("w:space"), str(max(0, min(31, int(space)))))
    edge.set(qn("w:color"), color_hex.lstrip("#").upper() or "444444")


def _keep_word_spaces() -> None:
    # pdf2docx drops whitespace-only spans without style, so the space between
    # words disappears and words are glued together ("Resolvingissues").
    from pdf2docx.image.ImageSpan import ImageSpan
    from pdf2docx.text.Spans import Spans
    from pdf2docx.text.TextSpan import TextSpan

    if getattr(Spans.restore, "keeps_spaces", False):
        return

    def restore(self, raws: list):
        for raw_span in raws:
            if "image" in raw_span:
                span = ImageSpan(raw_span)
            else:
                span = TextSpan(raw_span)
                if not span.text and not span.style:
                    span = None
            self.append(span)
        return self

    restore.keeps_spaces = True
    Spans.restore = restore


def _norm_match_text(text: str) -> str:
    return _WS_RUN_RE.sub(" ", text.replace("\u00a0", " ")).strip().casefold()


def _cell_clear_top_border(cell) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    tc_bdr = tc_pr.find(qn("w:tcBorders"))
    if tc_bdr is None:
        return
    top = tc_bdr.find(qn("w:top"))
    if top is not None:
        top.set(qn("w:val"), "none")
        top.set(qn("w:sz"), "0")
    else:
        el = OxmlElement("w:top")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        tc_bdr.append(el)


def _cell_set_top_border(cell, color_hex: str, sz: int, val: str = "single") -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    tc_bdr = tc_pr.find(qn("w:tcBorders"))
    if tc_bdr is None:
        tc_bdr = OxmlElement("w:tcBorders")
        tc_pr.append(tc_bdr)
    top = tc_bdr.find(qn("w:top"))
    if top is None:
        top = OxmlElement("w:top")
        tc_bdr.append(top)
    top.set(qn("w:val"), val)
    top.set(qn("w:sz"), str(max(2, min(48, int(sz)))))
    top.set(qn("w:space"), "0")
    top.set(qn("w:color"), color_hex.lstrip("#").upper() or "444444")


def _cell_has_visible_top_border(cell) -> bool:
    from docx.oxml.ns import qn

    tc_pr = cell._tc.tcPr
    if tc_pr is None:
        return False
    tc_bdr = tc_pr.find(qn("w:tcBorders"))
    if tc_bdr is None:
        return False
    top = tc_bdr.find(qn("w:top"))
    return top is not None and top.get(qn("w:val"), "none") != "none"


def _append_inline_blank_after_label(paragraph, label_text: str, blank_width_pt: float) -> bool:
    """Append visible underscore fill-in-the-blank characters right after a matching label in a paragraph."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.text.run import Run

    full = paragraph.text
    if full.count("_") >= 5:
        return False
    target_norm = _norm_match_text(label_text)
    if not target_norm:
        return False
    # Measure width with regular underscores (renders crisply in Word, LibreOffice, Google Docs & EasyFiles viewer)
    n_chars = max(6, min(48, int(round(blank_width_pt / 5.4))))
    blank_str = "_" * n_chars

    # Insert directly after the matching run when possible to preserve original label formatting
    children = list(paragraph._p)
    total_children = len(children)
    for idx, child in enumerate(children):
        if child.tag != qn("w:r"):
            continue
        r_obj = Run(child, paragraph)
        r_txt = r_obj.text.strip()
        if r_txt and _norm_match_text(r_txt) == target_norm:
            if idx + 1 < total_children:
                nxt = children[idx + 1]
                if nxt.tag == qn("w:r") and "___" in Run(nxt, paragraph).text:
                    return False
            bl_r = OxmlElement("w:r")
            # Keep same font size/color as label, but non-bold regular stroke so underscores look clean
            orig_rpr = child.find(qn("w:rPr"))
            if orig_rpr is not None and len(orig_rpr):
                import copy

                bl_pr = copy.deepcopy(orig_rpr)
                for btag in ("w:b", "w:bCs", "w:i", "w:iCs", "w:u"):
                    old = bl_pr.find(qn(btag))
                    if old is not None:
                        bl_pr.remove(old)
                bl_r.append(bl_pr)
            bl_t = OxmlElement("w:t")
            bl_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            bl_t.text = f" {blank_str}"
            bl_r.append(bl_t)
            child.addnext(bl_r)
            return True
    return False


def _make_compact_rule_paragraph(anchor_el, doc, color_hex: str, sz: int, val: str, left_pt: float = 0.0, right_pt: float = 0.0, after: bool = False):
    """Insert a ultra-compact empty paragraph carrying a crisp <w:pBdr> horizontal rule (no height bloat)."""
    from docx.oxml import OxmlElement
    from docx.shared import Pt
    from docx.text.paragraph import Paragraph

    rule_p_el = OxmlElement("w:p")
    if after:
        anchor_el.addnext(rule_p_el)
    else:
        anchor_el.addprevious(rule_p_el)
    rule_p = Paragraph(rule_p_el, doc)
    pf = rule_p.paragraph_format
    pf.left_indent = Pt(round(max(0.0, left_pt), 1))
    pf.right_indent = Pt(round(max(0.0, right_pt), 1))
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = Pt(1)
    r = rule_p.add_run("")
    r.font.size = Pt(1)
    _set_paragraph_border(rule_p, side="bottom", color_hex=color_hex, sz=sz, val=val, space=0)
    return rule_p


def _enhance_pdf_docx(source: Path, docx_path: Path) -> None:
    """Post-process pdf2docx output using PyMuPDF geometry to fix alignment, dividers, signature lines and blanks."""
    import pymupdf
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    pages_meta: list[dict] = []
    with pymupdf.open(str(source)) as pdf:
        for page_idx, pdf_page in enumerate(pdf):
            pw = float(pdf_page.rect.width)
            ph = float(pdf_page.rect.height)
            lines: list[dict] = []
            span_items: list[dict] = []
            for block in pdf_page.get_text("dict").get("blocks", ()):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", ()):
                    l_txt = "".join(s.get("text", "") for s in line.get("spans", ()))
                    l_norm = _norm_match_text(l_txt)
                    if not l_norm:
                        continue
                    lb = tuple(float(v) for v in line["bbox"])
                    lines.append({
                        "page": page_idx,
                        "bbox": lb,
                        "text": l_txt,
                        "norm": l_norm,
                        "used": False,
                    })
                    for s in line.get("spans", ()):
                        st = s.get("text", "").strip()
                        if st:
                            sb = tuple(float(v) for v in s["bbox"])
                            span_items.append({"bbox": sb, "text": st, "norm": _norm_match_text(st)})

            # Real bordered tables (skip borderless stream groups)
            table_rects: list[pymupdf.Rect] = []
            try:
                finder = pdf_page.find_tables()
                for t in finder.tables:
                    if t.row_count >= 2:
                        table_rects.append(pymupdf.Rect(t.bbox))
            except Exception:
                pass

            h_lines = _extract_pdf_horizontal_lines(pdf_page)
            dividers: list[dict] = []
            rules: list[dict] = []
            blanks: list[dict] = []
            for seg in h_lines:
                # Check if strictly inside a real bordered grid table
                inside_tbl = any(
                    tr.x0 - 2.0 <= seg["x0"] and seg["x1"] <= tr.x1 + 2.0 and tr.y0 - 2.0 <= seg["y"] <= tr.y1 + 2.0
                    for tr in table_rects
                )
                matched_span = None
                for sp in span_items:
                    if _line_matches_blank_after(sp["bbox"], seg):
                        if matched_span is None or abs(seg["x0"] - sp["bbox"][2]) < abs(seg["x0"] - matched_span["bbox"][2]):
                            matched_span = sp
                if matched_span is not None and seg["width"] < 0.72 * pw:
                    blanks.append({**seg, "label": matched_span["text"], "label_norm": matched_span["norm"]})
                    continue
                if inside_tbl:
                    continue
                if seg["width"] >= 0.52 * pw:
                    dividers.append(seg)
                elif seg["width"] >= 45.0:
                    rules.append(seg)

            # Sort lines by top y for binary-search windowing + O(1) exact-match hash index
            lines.sort(key=lambda ln: ln["bbox"][1])
            line_ys = [ln["bbox"][1] for ln in lines]
            exact_idx: dict[str, list[dict]] = {}
            for ln in lines:
                exact_idx.setdefault(ln["norm"], []).append(ln)

            pages_meta.append({
                "width": pw,
                "height": ph,
                "lines": lines,
                "line_ys": line_ys,
                "exact_idx": exact_idx,
                "dividers": dividers,
                "rules": rules,
                "blanks": blanks,
            })

    if not pages_meta:
        return

    from bisect import bisect_left

    doc = Document(str(docx_path))
    sec = doc.sections[0]
    sec_left = float(sec.left_margin.pt) if sec.left_margin else 45.0
    sec_right = float(sec.right_margin.pt) if sec.right_margin else 45.0
    sec_pw = float(sec.page_width.pt) if sec.page_width else pages_meta[0]["width"]

    def _find_line_match(text_norm: str, start_page: int, min_y: float) -> dict | None:
        if not text_norm:
            return None
        # O(1) amortized exact match via per-page hash table
        for p_idx in range(start_page, len(pages_meta)):
            y_floor = min_y - 6.0 if p_idx == start_page else -10.0
            candidates = pages_meta[p_idx]["exact_idx"].get(text_norm)
            if candidates:
                for ln in candidates:
                    if not ln["used"] and ln["bbox"][1] >= y_floor:
                        return ln
        # Binary-search window (bisect_left) for prefix/substring fallback on wrapped paragraphs
        for p_idx in range(start_page, len(pages_meta)):
            meta_p = pages_meta[p_idx]
            y_floor = min_y - 6.0 if p_idx == start_page else -10.0
            start_i = bisect_left(meta_p["line_ys"], y_floor)
            for ln in meta_p["lines"][start_i:]:
                if ln["used"]:
                    continue
                ln_n = ln["norm"]
                if len(ln_n) >= 12 and text_norm.startswith(ln_n[: min(len(ln_n), 28)]):
                    return ln
                if text_norm in ln_n or ln_n in text_norm:
                    if min(len(text_norm), len(ln_n)) >= max(3, int(0.6 * max(len(text_norm), len(ln_n)))):
                        return ln
        return None

    # Map body elements sequentially to PDF page & vertical coordinates
    cur_page = 0
    cur_y = -10.0
    body_items: list[dict] = []
    for child in list(doc.element.body):
        tag = child.tag
        if tag == qn("w:p"):
            p = Paragraph(child, doc)
            raw_txt = p.text
            is_tabbed = "\t" in raw_txt
            match_key = _norm_match_text(raw_txt.split("\t", 1)[0]) if is_tabbed else _norm_match_text(raw_txt)
            matched = _find_line_match(match_key, cur_page, cur_y) if match_key else None
            if matched is not None:
                matched["used"] = True
                cur_page = matched["page"]
                cur_y = matched["bbox"][1]
                pw = pages_meta[cur_page]["width"]
                x0, y0, x1, y1 = matched["bbox"]
                # Extend y1 across wrapped continuation lines of the same multi-line paragraph
                full_norm = _norm_match_text(raw_txt)
                if not is_tabbed and len(full_norm) > len(matched["norm"]) + 4:
                    for extra in pages_meta[cur_page]["lines"]:
                        if extra["used"] or extra["bbox"][1] < y0 - 1.0:
                            continue
                        if extra["bbox"][1] - y1 > 24.0:
                            break
                        if len(extra["norm"]) >= 8 and extra["norm"][:20] in full_norm:
                            extra["used"] = True
                            y1 = max(y1, extra["bbox"][3])
                            cur_y = max(cur_y, extra["bbox"][1])
                # 1. Fix alignment relative to TRUE page center (pdf2docx uses asymmetric section margins!)
                if not is_tabbed and len(full_norm) <= len(matched["norm"]) + 4:
                    center_err = abs(((x0 + x1) / 2.0) - (pw / 2.0))
                    if center_err <= 13.5 and x0 >= 0.14 * pw and (pw - x1) >= 0.14 * pw:
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        p.paragraph_format.left_indent = Pt(0)
                        p.paragraph_format.right_indent = Pt(0)
                        p.paragraph_format.first_line_indent = Pt(0)
                    elif x0 >= 0.48 * pw and (pw - x1) <= 0.16 * pw:
                        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                        p.paragraph_format.left_indent = Pt(0)
                body_items.append({"kind": "p", "obj": p, "page": cur_page, "y0": y0, "y1": y1, "x0": x0, "x1": x1})
            else:
                body_items.append({"kind": "p", "obj": p, "page": cur_page, "y0": None, "y1": None, "x0": None, "x1": None})
        elif tag == qn("w:tbl"):
            tbl = Table(child, doc)
            tbl_y0 = None
            tbl_y1 = None
            tbl_page = cur_page
            for row in tbl.rows:
                for cell in row.cells:
                    for cp in cell.paragraphs:
                        cnorm = _norm_match_text(cp.text)
                        cm = _find_line_match(cnorm, cur_page, cur_y) if cnorm else None
                        if cm is not None:
                            cm["used"] = True
                            tbl_page = cm["page"]
                            cur_page = cm["page"]
                            cur_y = max(cur_y, cm["bbox"][1])
                            tbl_y0 = cm["bbox"][1] if tbl_y0 is None else min(tbl_y0, cm["bbox"][1])
                            tbl_y1 = cm["bbox"][3] if tbl_y1 is None else max(tbl_y1, cm["bbox"][3])
                            # Restore fill-in-the-blank lines inside borderless form tables (e.g. "CPF:", "Data nasc.:", "Nome:", "RG:")
                            for bl in pages_meta[tbl_page]["blanks"]:
                                if abs(bl["y"] - cm["bbox"][3]) <= 7.0 or (cm["bbox"][1] <= bl["y"] <= cm["bbox"][3] + 5.0):
                                    if bl["label_norm"] in cnorm:
                                        _append_inline_blank_after_label(cp, bl["label"], bl["width"])
            body_items.append({"kind": "tbl", "obj": tbl, "page": tbl_page, "y0": tbl_y0, "y1": tbl_y1})

    # 2. Restore fill-in-the-blank vector lines on top-level paragraphs too
    for item in body_items:
        if item["kind"] != "p":
            continue
        p = item["obj"]
        pnorm = _norm_match_text(p.text)
        if not pnorm:
            continue
        p_meta = pages_meta[item["page"]]
        for bl in p_meta["blanks"]:
            if bl["label_norm"] in pnorm:
                _append_inline_blank_after_label(p, bl["label"], bl["width"])

    inserted_rules = 0
    # 3. Restore horizontal divider lines (<w:pBdr>) spanning true width without indent clipping
    used_divider_targets: set[int] = set()
    for p_idx, meta in enumerate(pages_meta):
        page_items = [it for it in body_items if it["page"] == p_idx]
        for dv in meta["dividers"]:
            dy = dv["y"]
            sz = max(4, min(36, int(round(dv["thickness"] * 8))))
            bval = "dashed" if dv["dashed"] else "single"
            dv_left = max(0.0, dv["x0"] - sec_left)
            dv_right = max(0.0, (sec_pw - sec_right) - dv["x1"])

            # Check if a table already has a matching horizontal border near this Y (e.g. booktabs or footer row)
            attached_to_tbl = False
            for it in page_items:
                if it["kind"] == "tbl" and it["y0"] is not None and it["y1"] is not None:
                    if it["y0"] - 8.0 <= dy <= it["y1"] + 6.0:
                        tbl = it["obj"]
                        for ri, row in enumerate(tbl.rows):
                            r_txt = _norm_match_text(" ".join(c.text for c in row.cells))
                            if any(_cell_has_visible_top_border(c) for c in row.cells):
                                attached_to_tbl = True
                                break
                            if "página" in r_txt or "pagina" in r_txt or "page" in r_txt:
                                if dy < it["y1"]:
                                    for c in row.cells:
                                        _cell_set_top_border(c, dv["color_hex"], sz, bval)
                                    attached_to_tbl = True
                                    break
                        if attached_to_tbl:
                            break
            if attached_to_tbl:
                continue

            above = None
            below = None
            for idx_it, it in enumerate(page_items):
                if it["y0"] is None or it["y1"] is None:
                    continue
                if it["y1"] <= dy + 4.0:
                    above = (idx_it, it)
                elif it["y0"] >= dy - 4.0 and below is None:
                    below = (idx_it, it)

            # Reuse an unused empty spacer paragraph strictly between above and below (preferred: zero height bloat!)
            reused_spacer = False
            if above and below:
                for mid_idx in range(above[0] + 1, below[0]):
                    mid = page_items[mid_idx]
                    if mid["kind"] == "p" and not mid["obj"].text.strip() and id(mid["obj"]._p) not in used_divider_targets:
                        mp = mid["obj"]
                        mp.paragraph_format.left_indent = Pt(round(dv_left, 1))
                        mp.paragraph_format.right_indent = Pt(round(dv_right, 1))
                        mp.paragraph_format.first_line_indent = Pt(0)
                        mp.paragraph_format.line_spacing = Pt(1)
                        mp.paragraph_format.space_before = Pt(0)
                        mp.paragraph_format.space_after = Pt(0)
                        _set_paragraph_border(mp, side="bottom", color_hex=dv["color_hex"], sz=sz, val=bval, space=0)
                        used_divider_targets.add(id(mp._p))
                        reused_spacer = True
                        break
            if reused_spacer:
                continue

            # Otherwise insert a compact full-width rule paragraph right after `above` (or before `below`)
            # so indented text paragraphs NEVER clip the horizontal divider width!
            if above and (not below or abs(dy - above[1]["y1"]) <= abs(below[1]["y0"] - dy)):
                anchor = above[1]["obj"]._p if above[1]["kind"] == "p" else above[1]["obj"]._tbl
                _make_compact_rule_paragraph(anchor, doc, dv["color_hex"], sz, bval, dv_left, dv_right, after=True)
                inserted_rules += 1
            elif below:
                anchor = below[1]["obj"]._p if below[1]["kind"] == "p" else below[1]["obj"]._tbl
                _make_compact_rule_paragraph(anchor, doc, dv["color_hex"], sz, bval, dv_left, dv_right, after=False)
                inserted_rules += 1

        # 4. Restore centered signature / narrow horizontal rules (preventing bogus full-width table borders)
        for rl in meta["rules"]:
            ry = rl["y"]
            rx0, rx1 = rl["x0"], rl["x1"]
            sz = max(4, min(36, int(round(rl["thickness"] * 8))))
            bval = "dashed" if rl["dashed"] else "single"
            left_in = max(0.0, rx0 - sec_left)
            right_in = max(0.0, (sec_pw - sec_right) - rx1)

            def _insert_rule_before(anchor_el) -> None:
                nonlocal inserted_rules
                _make_compact_rule_paragraph(anchor_el, doc, rl["color_hex"], sz, bval, left_in, right_in, after=False)
                inserted_rules += 1

            handled = False
            for it in page_items:
                if it["kind"] == "p" and it["y0"] is not None:
                    if 0 <= it["y0"] - ry <= 28.0 and it["x0"] <= rx1 and it["x1"] >= rx0:
                        _insert_rule_before(it["obj"]._p)
                        handled = True
                        break
            if not handled:
                for it in page_items:
                    if it["kind"] == "tbl" and it["y0"] is not None:
                        if it["y0"] - 28.0 <= ry <= it["y1"]:
                            tbl = it["obj"]
                            row0 = tbl.rows[0]
                            r0_txt = _norm_match_text(" ".join(c.text for c in row0.cells))
                            if "assinatura" in r0_txt or "signature" in r0_txt or any(_cell_has_visible_top_border(c) for c in row0.cells):
                                for c in row0.cells:
                                    _cell_clear_top_border(c)
                                _insert_rule_before(tbl._tbl)
                                break

    if inserted_rules > 0 and sec.bottom_margin and sec.bottom_margin.pt > 10.0:
        sec.bottom_margin = Pt(max(10.0, sec.bottom_margin.pt - min(8.0, inserted_rules * 2.0)))

    doc.save(str(docx_path))


def pdf_to_word(source: Path, name: str) -> Path:
    from pdf2docx import Converter

    _keep_word_spaces()
    name = with_extension(name, ".docx")
    with tempfile.TemporaryDirectory() as temp:
        converted = Path(temp) / "convertido.docx"
        converter = Converter(str(source))
        try:
            converter.convert(str(converted))
        finally:
            converter.close()
        try:
            _enhance_pdf_docx(source, converted)
        except Exception:
            pass
        with converted.open("rb") as source_file, output_file(name) as (output, target):
            shutil.copyfileobj(source_file, target)
    return output


