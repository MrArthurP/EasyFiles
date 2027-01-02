"""Word (.docx) and PowerPoint (.pptx) cross-format converters."""

import io
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _d in (_ROOT / "main", _ROOT / "convert"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from downloads import output_file, with_extension  # noqa: E402


def _write_utf8(name: str, ext: str, content: str) -> Path:
    with output_file(with_extension(name, ext)) as (output, file):
        file.write(content.encode("utf-8"))
    return output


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
            from conversions import _apply_docx_table_borders

            _apply_docx_table_borders(t)
        if s["notes"]:
            p = doc.add_paragraph()
            run = p.add_run(f"Notas: {s['notes']}")
            run.italic = True
    with output_file(with_extension(name, ".docx")) as (output, file):
        doc.save(file)
    return output



