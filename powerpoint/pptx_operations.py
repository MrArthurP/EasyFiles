"""PowerPoint-only operations (.pptx) shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions to other file types (e.g. PowerPoint -> PDF) live in convert/conversions.py.
"""

import sys
from pathlib import Path
from typing import Iterator

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.shapes.picture import Picture
from pptx.shapes.placeholder import PlaceholderPicture

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_file, with_extension
from extraction import load_images, save_images, save_tables
from text_replace import replace_in_paragraph


def _open(source: Path) -> Presentation:
    if source.suffix.lower() != ".pptx":
        raise ValueError("somente arquivos .pptx são suportados (salve o .ppt como .pptx)")
    return Presentation(source)


def _all_shapes(shapes) -> Iterator:
    """Shapes of a slide, including the ones inside groups."""
    for shape in shapes:
        yield shape
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _all_shapes(shape.shapes)


def _text_frames(shapes) -> Iterator:
    """Text frames of shapes, including grouped shapes and table cells."""
    for shape in _all_shapes(shapes):
        if shape.has_text_frame:
            yield shape.text_frame
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    yield cell.text_frame


def extract_tables(source: Path, output_name: str, fmt: str) -> Path:
    presentation = _open(source)
    tables = []
    for number, slide in enumerate(presentation.slides, start=1):
        slide_tables = [shape.table for shape in _all_shapes(slide.shapes) if shape.has_table]
        for index, table in enumerate(slide_tables, start=1):
            rows = [["" if cell.is_spanned else cell.text for cell in row.cells] for row in table.rows]
            tables.append((f"Slide {number} Tab {index}", rows))
    return save_tables(tables, output_name, fmt)


def extract_images(source: Path, folder_name: str, fmt: str) -> Path:
    presentation = _open(source)
    pictures = {}
    for slide in presentation.slides:
        for shape in _all_shapes(slide.shapes):
            if isinstance(shape, (Picture, PlaceholderPicture)):
                pictures.setdefault(shape.image.sha1, shape.image.blob)  # the same picture can repeat
    return save_images(load_images(pictures.values()), folder_name, fmt)


def replace_text(source: Path, output_name: str, find: str, replace: str) -> Path:
    if not find:
        raise ValueError("informe o texto a procurar")
    presentation = _open(source)
    total = sum(
        replace_in_paragraph(paragraph, find, replace)
        for slide in presentation.slides
        for frame in _text_frames(slide.shapes)
        for paragraph in frame.paragraphs
    )
    if total == 0:
        raise ValueError("o texto não foi encontrado na apresentação")
    return _save(presentation, output_name)


def extract_text(source: Path, output_name: str) -> Path:
    presentation = _open(source)
    blocks: list[str] = []
    for number, slide in enumerate(presentation.slides, start=1):
        lines = [frame.text for frame in _text_frames(slide.shapes) if frame.text.strip()]
        blocks.append("\n".join([f"--- Slide {number} ---", *lines]))
    with output_file(with_extension(output_name, ".txt")) as (output, file):
        file.write("\n\n".join(blocks).encode("utf-8"))
    return output


def remove_notes(source: Path, output_name: str) -> Path:
    presentation = _open(source)
    cleared = 0
    for slide in presentation.slides:
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            slide.notes_slide.notes_text_frame.text = ""
            cleared += 1
    if cleared == 0:
        raise ValueError("a apresentação não tem notas do apresentador")
    return _save(presentation, output_name)


def _save(presentation: Presentation, output_name: str) -> Path:
    with output_file(with_extension(output_name, ".pptx")) as (output, file):
        presentation.save(file)
    return output


def _reorder_slides_xml(presentation: Presentation, zero_based_indices: list[int]) -> None:
    """Reorder and drop slides in-place via ``_sldIdLst`` (lossless for unique indices)."""
    sld_id_lst = presentation.slides._sldIdLst
    entries = list(sld_id_lst)
    keep_set = set(zero_based_indices)
    for idx, elem in enumerate(entries):
        if idx not in keep_set:
            rid = elem.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            if rid:
                presentation.part.drop_rel(rid)
    for elem in list(sld_id_lst):
        sld_id_lst.remove(elem)
    for idx in zero_based_indices:
        sld_id_lst.append(entries[idx])


def _copy_slide_content(target_prs: Presentation, src_slide) -> None:
    """Clone shapes (text boxes with run styling, tables, pictures) and notes onto a new slide."""
    import io
    from copy import deepcopy
    from pptx.dml.color import RGBColor

    blank = target_prs.slide_layouts[6] if len(target_prs.slide_layouts) > 6 else target_prs.slide_layouts[0]
    dst = target_prs.slides.add_slide(blank)

    # Copy solid background color when set
    try:
        src_bg = src_slide.background.fill
        if src_bg.type is not None and src_bg.fore_color and src_bg.fore_color.rgb:
            dst.background.fill.solid()
            dst.background.fill.fore_color.rgb = RGBColor.from_string(str(src_bg.fore_color.rgb))
    except Exception:
        pass

    for shape in src_slide.shapes:
        try:
            if isinstance(shape, (Picture, PlaceholderPicture)):
                dst.shapes.add_picture(
                    io.BytesIO(shape.image.blob),
                    shape.left,
                    shape.top,
                    shape.width,
                    shape.height,
                )
            elif shape.has_table:
                src_tbl = shape.table
                rows_n = len(src_tbl.rows)
                cols_n = len(src_tbl.columns)
                dst_shape = dst.shapes.add_table(rows_n, cols_n, shape.left, shape.top, shape.width, shape.height)
                dst_tbl = dst_shape.table
                for ri in range(rows_n):
                    for ci in range(cols_n):
                        sc = src_tbl.cell(ri, ci)
                        dc = dst_tbl.cell(ri, ci)
                        dc.text = ""
                        for pi, sp in enumerate(sc.text_frame.paragraphs):
                            dp = dc.text_frame.paragraphs[0] if pi == 0 else dc.text_frame.add_paragraph()
                            dp.alignment = sp.alignment
                            for sr in sp.runs:
                                dr = dp.add_run()
                                dr.text = sr.text
                                if sr.font.size:
                                    dr.font.size = sr.font.size
                                if sr.font.name:
                                    dr.font.name = sr.font.name
                                dr.font.bold = sr.font.bold
                                dr.font.italic = sr.font.italic
            elif shape.has_text_frame:
                tb = dst.shapes.add_textbox(shape.left, shape.top, shape.width, shape.height)
                tf = tb.text_frame
                tf.word_wrap = shape.text_frame.word_wrap
                for pi, sp in enumerate(shape.text_frame.paragraphs):
                    dp = tf.paragraphs[0] if pi == 0 else tf.add_paragraph()
                    dp.alignment = sp.alignment
                    for sr in sp.runs:
                        dr = dp.add_run()
                        dr.text = sr.text
                        if sr.font.size:
                            dr.font.size = sr.font.size
                        if sr.font.name:
                            dr.font.name = sr.font.name
                        dr.font.bold = sr.font.bold
                        dr.font.italic = sr.font.italic
                        try:
                            if sr.font.color and sr.font.color.rgb:
                                dr.font.color.rgb = RGBColor.from_string(str(sr.font.color.rgb))
                        except Exception:
                            pass
            else:
                dst.shapes._spTree.append(deepcopy(shape._element))
        except Exception:
            continue

    if src_slide.has_notes_slide and src_slide.notes_slide.notes_text_frame:
        note = src_slide.notes_slide.notes_text_frame.text
        if note.strip():
            dst.notes_slide.notes_text_frame.text = note


def merge_presentations(sources: list[Path], output_name: str) -> Path:
    """Merge two or more .pptx presentations in order into a single presentation."""
    if len(sources) < 2:
        raise ValueError("selecione pelo menos 2 apresentações PowerPoint (.pptx) para juntar")
    base = _open(sources[0])
    for src in sources[1:]:
        other = _open(src)
        for slide in other.slides:
            _copy_slide_content(base, slide)
    return _save(base, output_name)


def split_slides(source: Path, folder_name: str, chunk_size: str = "1") -> Path:
    """Split a .pptx presentation into multiple .pptx files preserving original slide formatting."""
    from downloads import output_directory

    presentation = _open(source)
    total = len(presentation.slides)
    if total == 0:
        raise ValueError("a apresentação não tem slides")
    try:
        step = max(1, int(str(chunk_size or "1").strip()))
    except ValueError as exc:
        raise ValueError("informe um número inteiro válido de slides por arquivo") from exc

    folder = output_directory(folder_name)
    chunks = [list(range(i, min(i + step, total))) for i in range(0, total, step)]
    width = max(2, len(str(len(chunks))))
    for idx, indices in enumerate(chunks, start=1):
        part_prs = _open(source)
        _reorder_slides_xml(part_prs, indices)
        suffix = f"slide_{idx:0{width}d}" if step == 1 else f"parte_{idx:0{width}d}"
        part_prs.save(folder / f"{source.stem}_{suffix}.pptx")
    return folder


def remove_slides(source: Path, output_name: str, slides_spec: str) -> Path:
    """Remove selected slides from a .pptx presentation."""
    from page_ranges import parse_pages

    presentation = _open(source)
    total = len(presentation.slides)
    if total == 0:
        raise ValueError("a apresentação não tem slides")
    if not slides_spec.strip():
        raise ValueError("informe os slides a remover (ex.: 1, 3-4)")
    to_remove = set(parse_pages(slides_spec, total))
    kept = [i - 1 for i in range(1, total + 1) if i not in to_remove]
    if not kept:
        raise ValueError("não é possível remover todos os slides da apresentação")
    _reorder_slides_xml(presentation, kept)
    return _save(presentation, output_name)


def extract_slides(source: Path, output_name: str, slides_spec: str) -> Path:
    """Extract selected slides from a .pptx presentation into a new .pptx."""
    from page_ranges import parse_pages

    presentation = _open(source)
    total = len(presentation.slides)
    if total == 0:
        raise ValueError("a apresentação não tem slides")
    if not slides_spec.strip():
        raise ValueError("informe os slides a extrair (ex.: 1-2, 4)")
    selected = [i - 1 for i in parse_pages(slides_spec, total)]
    _reorder_slides_xml(presentation, selected)
    return _save(presentation, output_name)


def organize_slides(source: Path, output_name: str, order_spec: str) -> Path:
    """Reorder, filter or duplicate slides of a .pptx presentation."""
    from page_ranges import parse_page_order

    presentation = _open(source)
    total = len(presentation.slides)
    if total == 0:
        raise ValueError("a apresentação não tem slides")
    order = [i - 1 for i in parse_page_order(order_spec, total)]
    if len(order) == len(set(order)):
        _reorder_slides_xml(presentation, order)
        return _save(presentation, output_name)

    rebuilt = Presentation()
    rebuilt.slide_width = presentation.slide_width
    rebuilt.slide_height = presentation.slide_height
    all_slides = list(presentation.slides)
    for idx in order:
        _copy_slide_content(rebuilt, all_slides[idx])
    return _save(rebuilt, output_name)
