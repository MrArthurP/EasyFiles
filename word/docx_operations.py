"""Word-only operations (.docx) shared by the command-line scripts and the tray app.

Every function writes its result to the Downloads folder and returns the path created.
Conversions to other file types (e.g. Word -> PDF) live in convert/conversions.py.
"""

import re
import sys
from pathlib import Path
from typing import Iterator

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.table import Table
from docx.text.paragraph import Paragraph

_ROOT = Path(__file__).resolve().parent.parent
for _folder in ("main", "pdf"):
    _dir = str(_ROOT / _folder)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)

import anonymizer  # noqa: E402
from downloads import output_file, with_extension  # noqa: E402
from extraction import load_images, save_images, save_tables  # noqa: E402
from text_replace import replace_in_paragraph  # noqa: E402


def _open(source: Path) -> Document:
    if source.suffix.lower() != ".docx":
        raise ValueError("somente arquivos .docx são suportados (salve o .doc como .docx)")
    return Document(source)


def _paragraphs(container, seen: set) -> Iterator[Paragraph]:
    """Paragraphs of a body, header, footer or table cell, including nested tables."""
    for paragraph in container.paragraphs:
        if paragraph._p not in seen:  # keep the elements themselves: an id() could be reused by another proxy
            seen.add(paragraph._p)
            yield paragraph
    for table in container.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from _paragraphs(cell, seen)


def _all_paragraphs(document: Document) -> Iterator[Paragraph]:
    seen: set = set()
    yield from _paragraphs(document, seen)
    for section in document.sections:
        for part in (section.header, section.footer, section.first_page_header, section.first_page_footer):
            # A part linked to the previous section is that section's content (or does not exist).
            if not part.is_linked_to_previous:
                yield from _paragraphs(part, seen)


def replace_text(source: Path, output_name: str, find: str, replace: str) -> Path:
    if not find:
        raise ValueError("informe o texto a procurar")
    document = _open(source)
    total = sum(replace_in_paragraph(paragraph, find, replace) for paragraph in _all_paragraphs(document))
    if total == 0:
        raise ValueError("o texto não foi encontrado no documento")
    return _save(document, output_name)


def extract_text(source: Path, output_name: str) -> Path:
    document = _open(source)
    lines: list[str] = []
    for item in document.iter_inner_content():
        if isinstance(item, Table):
            for row in item.rows:
                cells: list[str] = []
                for cell in row.cells:
                    if cell.text not in cells[-1:]:  # merged cells repeat the same text
                        cells.append(cell.text)
                lines.append("\t".join(cells))
        else:
            lines.append(item.text)
    with output_file(with_extension(output_name, ".txt")) as (output, file):
        file.write("\n".join(lines).encode("utf-8"))
    return output


def extract_tables(source: Path, output_name: str, fmt: str) -> Path:
    document = _open(source)
    tables = []
    for index, table in enumerate(document.tables, start=1):
        rows = []
        for row in table.rows:
            seen: set = set()
            cells = []
            for cell in row.cells:
                cells.append("" if cell._tc in seen else cell.text)  # a merged cell repeats across columns
                seen.add(cell._tc)
            rows.append(cells)
        tables.append((f"Tabela {index}", rows))
    return save_tables(tables, output_name, fmt)


def extract_images(source: Path, folder_name: str, fmt: str) -> Path:
    document = _open(source)
    parts = {rel.target_part.partname: rel.target_part for rel in document.part.rels.values() if rel.reltype == RT.IMAGE}
    ordered = [parts[name] for name in sorted(parts, key=_natural)]  # image2 before image10
    return save_images(load_images(part.blob for part in ordered), folder_name, fmt)


def _natural(name) -> list:
    return [int(piece) if piece.isdigit() else piece for piece in re.split(r"(\d+)", str(name))]


def add_page_numbers(
    source: Path,
    output_name: str,
    position: str = "Inferior centro",
    font_name: str = "Arial",
    font_size: int = 10,
) -> Path:
    alignments = {
        "esquerda": WD_ALIGN_PARAGRAPH.LEFT,
        "centro": WD_ALIGN_PARAGRAPH.CENTER,
        "direita": WD_ALIGN_PARAGRAPH.RIGHT,
    }
    align_key = next((key for key in alignments if position.endswith(key)), None)
    if align_key is None or not (position.startswith("Inferior ") or position.startswith("Superior ")):
        raise ValueError("posição da numeração inválida")
    alignment = alignments[align_key]
    size = max(8, min(24, int(font_size)))

    document = _open(source)
    for index, section in enumerate(document.sections):
        targets = (
            [section.header, section.first_page_header]
            if position.startswith("Superior ") and section.different_first_page_header_footer
            else [section.header]
            if position.startswith("Superior ")
            else [section.footer, section.first_page_footer]
            if section.different_first_page_header_footer
            else [section.footer]
        )
        for target in targets:
            if index > 0 and target.is_linked_to_previous:
                continue  # shares the previous section's header/footer, which already has the number
            target.is_linked_to_previous = False
            _append_page_field(target, alignment, font_name, size)
    return _save(document, output_name)


def _append_page_field(container, alignment, font_name: str, font_size: int) -> None:
    paragraph = container.paragraphs[0] if container.paragraphs and not container.paragraphs[0].text else container.add_paragraph()
    paragraph.alignment = alignment
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        run = paragraph.add_run()
        run.font.name = font_name
        run.font.size = Pt(font_size)
        if kind:
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), kind)
        else:
            element = OxmlElement("w:instrText")
            element.set(qn("xml:space"), "preserve")
            element.text = text
        run._r.append(element)


def strip_metadata(source: Path, output_name: str) -> Path:
    """Clear author, title, comments and other document core properties from a .docx file."""
    document = _open(source)
    props = document.core_properties
    for attr in (
        "author",
        "category",
        "comments",
        "content_status",
        "identifier",
        "keywords",
        "last_modified_by",
        "subject",
        "title",
    ):
        if hasattr(props, attr):
            setattr(props, attr, "")
    return _save(document, output_name)


def _paragraph_text_nodes(paragraph: Paragraph) -> tuple[str, list[tuple[object, int, int]]]:
    nodes: list[tuple[object, int, int]] = []
    parts: list[str] = []
    cursor = 0
    for t_el in paragraph._p.iter(qn("w:t")):
        txt = t_el.text or ""
        if not txt:
            continue
        start = cursor
        cursor += len(txt)
        parts.append(txt)
        nodes.append((t_el, start, cursor))
    return "".join(parts), nodes


def _mask_paragraph_nodes(nodes: list[tuple[object, int, int]], spans: list[tuple[int, int, str]]) -> int:
    count = 0
    for span_s, span_e, _cat in reversed(spans):
        if span_e <= span_s:
            continue
        mask = "█" * max(3, min(8, span_e - span_s))
        placed = False
        for t_el, n_s, n_e in nodes:
            if n_e <= span_s or n_s >= span_e:
                continue
            current = t_el.text or ""
            local_s = max(0, span_s - n_s)
            local_e = min(len(current), span_e - n_s)
            rep = mask if not placed else ""
            placed = True
            t_el.text = current[:local_s] + rep + current[local_e:]
        if placed:
            count += 1
    return count


def _find_manual_term_spans(full_text: str, terms: list[str]) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []
    for term in terms:
        if not term:
            continue
        matched = False
        start = 0
        while True:
            idx = full_text.find(term, start)
            if idx == -1:
                break
            spans.append((idx, idx + len(term), "manual"))
            start = idx + len(term)
            matched = True
        if not matched:
            ws_pattern = r"\s+".join(re.escape(part) for part in term.split() if part)
            if ws_pattern:
                for m in re.finditer(ws_pattern, full_text):
                    spans.append((m.start(), m.end(), "manual"))
    return anonymizer._merge_spans(spans)


def redact_docx(
    source: Path,
    output_name: str,
    *,
    mode: str = "Automático",
    entities: str | list[str] | tuple[str, ...] | None = None,
    terms: list[str] | str | None = None,
) -> Path:
    """Anonymize sensitive content in a .docx document automatically (regex + NLP) or manually."""
    norm_mode = (mode or "Automático").strip()
    if norm_mode == "Manual":
        if isinstance(terms, str):
            raw_terms = [part.strip() for part in terms.split(";") if part.strip()]
        elif isinstance(terms, (list, tuple)):
            raw_terms = [str(part).strip() for part in terms if str(part).strip()]
        else:
            raw_terms = []
        unique_terms = sorted(dict.fromkeys(raw_terms), key=len, reverse=True)
        if not unique_terms:
            raise ValueError("selecione ao menos um trecho para anonimizar no documento")
        document = _open(source)
        found = 0
        for paragraph in _all_paragraphs(document):
            full_text, nodes = _paragraph_text_nodes(paragraph)
            if not full_text.strip():
                continue
            spans = _find_manual_term_spans(full_text, unique_terms)
            if spans:
                found += _mask_paragraph_nodes(nodes, spans)
        if not found:
            raise ValueError("nenhum trecho selecionado foi encontrado no documento")
        return _save(document, output_name)

    if norm_mode not in ("Automático", "Automática"):
        raise ValueError("modo de anonimização inválido")

    selected = anonymizer.parse_entity_selection(entities)
    if not selected:
        raise ValueError("selecione ao menos um tipo de dado para anonimizar")

    document = _open(source)
    found = 0
    for paragraph in _all_paragraphs(document):
        full_text, nodes = _paragraph_text_nodes(paragraph)
        if not full_text.strip():
            continue
        spans = anonymizer.detect_sensitive_spans(full_text, selected, use_nlp=True)
        if spans:
            found += _mask_paragraph_nodes(nodes, spans)
    if not found:
        raise ValueError("nenhum dado sensível foi encontrado com os filtros selecionados")
    return _save(document, output_name)


def _save(document: Document, output_name: str) -> Path:
    with output_file(with_extension(output_name, ".docx")) as (output, file):
        document.save(file)
    return output


def _remap_image_rels(target_doc: Document, source_doc: Document, element) -> None:
    """Copy image relationships referenced by ``element`` into ``target_doc`` and rewrite rIds."""
    r_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    id_map: dict[str, str] = {}
    for node in element.iter():
        for attr in (f"{r_ns}embed", f"{r_ns}link"):
            old_rid = node.get(attr)
            if not old_rid or old_rid not in source_doc.part.rels:
                continue
            rel = source_doc.part.rels[old_rid]
            if rel.reltype != RT.IMAGE or rel.is_external:
                continue
            if old_rid not in id_map:
                import io

                new_rid, _ = target_doc.part.get_or_add_image(io.BytesIO(rel.target_part.blob))
                id_map[old_rid] = new_rid
            node.set(attr, id_map[old_rid])


def _body_elements(document: Document) -> list:
    body = document.element.body
    return [child for child in list(body) if child.tag != qn("w:sectPr")]


def _set_body_elements(document: Document, elements: list) -> None:
    body = document.element.body
    sect_pr = body.find(qn("w:sectPr"))
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    for elem in elements:
        if sect_pr is not None:
            body.insert(body.index(sect_pr), elem)
        else:
            body.append(elem)


WORD_SPLIT_MODES: tuple[str, ...] = (
    "Automático",
    "Páginas do Word",
    "Quebra de página",
    "Quebra de seção",
    "Título 1",
    "Título 2",
    "Título 3",
    "Qualquer título (1-3)",
    "Por tabela",
    "Por parágrafo",
    "Linha em branco",
)


def _heading_level(elem, document: Document) -> int:
    if elem.tag != qn("w:p"):
        return 0
    p = Paragraph(elem, document)
    style_name = (p.style.name or "").strip().lower() if p.style else ""
    for lvl in (1, 2, 3):
        if style_name in (f"heading {lvl}", f"título {lvl}", f"titulo {lvl}"):
            return lvl
    return 0


def _has_explicit_page_break(elem) -> bool:
    if elem.tag != qn("w:p"):
        return False
    for br in elem.iter(qn("w:br")):
        if br.get(qn("w:type")) == "page":
            return True
    ppr = elem.find(qn("w:pPr"))
    if ppr is not None:
        if ppr.find(qn("w:pageBreakBefore")) is not None:
            return True
        if ppr.find(qn("w:sectPr")) is not None:
            return True
    return False


def _split_elements_by_page_break(elements: list, *, include_rendered: bool = False) -> list[list]:
    import copy

    groups: list[list] = []
    current: list = []
    for elem in elements:
        if elem.tag != qn("w:p"):
            current.append(elem)
            continue
        ppr = elem.find(qn("w:pPr"))
        starts_new = ppr is not None and ppr.find(qn("w:pageBreakBefore")) is not None
        if starts_new and current:
            groups.append(current)
            current = []

        if include_rendered and any(True for _ in elem.iter(qn("w:lastRenderedPageBreak"))):
            # Split cleanly at each <w:lastRenderedPageBreak/> so Word's real pagination is preserved.
            pending_children = []
            seen_text = False
            for child in list(elem):
                if child.tag == qn("w:pPr"):
                    continue
                has_lrpb = any(True for _ in child.iter(qn("w:lastRenderedPageBreak")))
                if has_lrpb and (seen_text or current):
                    if pending_children:
                        first_p = copy.deepcopy(elem)
                        for ch in list(first_p):
                            if ch.tag != qn("w:pPr"):
                                first_p.remove(ch)
                        for pc in pending_children:
                            first_p.append(copy.deepcopy(pc))
                        current.append(first_p)
                        pending_children = []
                    if current:
                        groups.append(current)
                        current = []
                    seen_text = False
                pending_children.append(child)
                if "".join(t.text or "" for t in child.iter(qn("w:t"))).strip():
                    seen_text = True
            if pending_children:
                tail_p = copy.deepcopy(elem)
                for ch in list(tail_p):
                    if ch.tag != qn("w:pPr"):
                        tail_p.remove(ch)
                for pc in pending_children:
                    tail_p.append(copy.deepcopy(pc))
                current.append(tail_p)
            has_br = any(br.get(qn("w:type")) == "page" for br in elem.iter(qn("w:br")))
            has_sect = ppr is not None and ppr.find(qn("w:sectPr")) is not None
            if has_br or has_sect:
                if current:
                    groups.append(current)
                    current = []
            continue

        current.append(elem)
        has_br = any(br.get(qn("w:type")) == "page" for br in elem.iter(qn("w:br")))
        has_sect = ppr is not None and ppr.find(qn("w:sectPr")) is not None
        if has_br or has_sect:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return [g for g in groups if g]


def _split_elements_by_section_break(elements: list) -> list[list]:
    groups: list[list] = []
    current: list = []
    for elem in elements:
        current.append(elem)
        ppr = elem.find(qn("w:pPr")) if elem.tag == qn("w:p") else None
        if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return [g for g in groups if g]


def _split_elements_by_heading(elements: list, document: Document, levels: tuple[int, ...] = (1,)) -> list[list]:
    groups: list[list] = []
    current: list = []
    allowed = set(levels)
    for elem in elements:
        if _heading_level(elem, document) in allowed and current:
            groups.append(current)
            current = []
        current.append(elem)
    if current:
        groups.append(current)
    return [g for g in groups if g]


def _split_elements_by_table(elements: list) -> list[list]:
    groups: list[list] = []
    current: list = []
    for elem in elements:
        if elem.tag == qn("w:tbl"):
            if current:
                groups.append(current)
                current = []
            groups.append([elem])
        else:
            current.append(elem)
    if current:
        groups.append(current)
    return [g for g in groups if g]


def _split_elements_by_paragraph(elements: list, document: Document) -> list[list]:
    groups: list[list] = []
    for elem in elements:
        if elem.tag == qn("w:tbl"):
            groups.append([elem])
        elif elem.tag == qn("w:p"):
            text = (Paragraph(elem, document).text or "").strip()
            has_media = any(True for _ in elem.iter(qn("w:drawing")))
            if text or has_media:
                groups.append([elem])
    return groups or ([elements] if elements else [])


def _split_elements_by_blank_line(elements: list, document: Document) -> list[list]:
    groups: list[list] = []
    current: list = []
    for elem in elements:
        if elem.tag == qn("w:p"):
            text = (Paragraph(elem, document).text or "").strip()
            has_media = any(True for _ in elem.iter(qn("w:drawing")))
            if not text and not has_media:
                if current:
                    groups.append(current)
                    current = []
                continue
        current.append(elem)
    if current:
        groups.append(current)
    return [g for g in groups if g]


def _docx_sections(document: Document, split_mode: str = "Automático") -> list[list]:
    elements = _body_elements(document)
    if not elements:
        return []
    mode = (split_mode or "Automático").strip()
    if mode == "Páginas do Word":
        return _split_elements_by_page_break(elements, include_rendered=True) or [elements]
    if mode == "Quebra de página":
        return _split_elements_by_page_break(elements, include_rendered=False) or [elements]
    if mode == "Quebra de seção":
        return _split_elements_by_section_break(elements) or [elements]
    if mode == "Título 1":
        return _split_elements_by_heading(elements, document, (1,)) or [elements]
    if mode == "Título 2":
        return _split_elements_by_heading(elements, document, (2,)) or [elements]
    if mode == "Título 3":
        return _split_elements_by_heading(elements, document, (3,)) or [elements]
    if mode == "Qualquer título (1-3)":
        return _split_elements_by_heading(elements, document, (1, 2, 3)) or [elements]
    if mode == "Por tabela":
        return _split_elements_by_table(elements) or [elements]
    if mode == "Por parágrafo":
        return _split_elements_by_paragraph(elements, document) or [elements]
    if mode == "Linha em branco":
        return _split_elements_by_blank_line(elements, document) or [elements]

    by_rendered = _split_elements_by_page_break(elements, include_rendered=True)
    if len(by_rendered) >= 2:
        return by_rendered
    by_break = _split_elements_by_page_break(elements, include_rendered=False)
    if len(by_break) >= 2:
        return by_break
    by_heading = _split_elements_by_heading(elements, document, (1,))
    if len(by_heading) >= 2:
        return by_heading
    return [elements]


def _append_page_break_elem(target_doc: Document) -> None:
    p = target_doc.add_paragraph()
    run = p.add_run()
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    run._r.append(br)


def merge_documents(sources: list[Path], output_name: str) -> Path:
    """Merge two or more .docx documents in order, preserving styles, tables and images."""
    import copy

    if len(sources) < 2:
        raise ValueError("selecione pelo menos 2 documentos Word (.docx) para juntar")
    base = _open(sources[0])
    for src in sources[1:]:
        other = _open(src)
        _append_page_break_elem(base)
        body = base.element.body
        sect_pr = body.find(qn("w:sectPr"))
        for elem in _body_elements(other):
            cloned = copy.deepcopy(elem)
            _remap_image_rels(base, other, cloned)
            if sect_pr is not None:
                body.insert(body.index(sect_pr), cloned)
            else:
                body.append(cloned)
    return _save(base, output_name)


def split_document(source: Path, folder_name: str, split_mode: str = "Automático") -> Path:
    """Split a .docx document into one file per section (page breaks or Heading 1)."""
    import copy
    from downloads import output_directory

    document = _open(source)
    sections = _docx_sections(document, split_mode)
    if not sections:
        raise ValueError("o documento está vazio")
    folder = output_directory(folder_name)
    width = max(2, len(str(len(sections))))
    for idx, elems in enumerate(sections, start=1):
        part_doc = _open(source)
        _set_body_elements(part_doc, [copy.deepcopy(el) for el in elems])
        dest = folder / f"{source.stem}_parte_{idx:0{width}d}.docx"
        part_doc.save(dest)
    return folder


def remove_sections(source: Path, output_name: str, sections_spec: str, split_mode: str = "Automático") -> Path:
    """Remove selected sections from a .docx document."""
    import copy
    from page_ranges import parse_pages

    document = _open(source)
    sections = _docx_sections(document, split_mode)
    if not sections:
        raise ValueError("o documento está vazio")
    if not sections_spec.strip():
        raise ValueError("informe as seções a remover (ex.: 1, 3-4)")
    to_remove = set(parse_pages(sections_spec, len(sections)))
    kept = [elems for idx, elems in enumerate(sections, start=1) if idx not in to_remove]
    if not kept:
        raise ValueError("não é possível remover todas as seções do documento")
    flat = [copy.deepcopy(el) for group in kept for el in group]
    _set_body_elements(document, flat)
    return _save(document, output_name)


def extract_sections(source: Path, output_name: str, sections_spec: str, split_mode: str = "Automático") -> Path:
    """Extract selected sections from a .docx document into a new .docx."""
    import copy
    from page_ranges import parse_pages

    document = _open(source)
    sections = _docx_sections(document, split_mode)
    if not sections:
        raise ValueError("o documento está vazio")
    if not sections_spec.strip():
        raise ValueError("informe as seções a extrair (ex.: 1-2, 4)")
    selected = parse_pages(sections_spec, len(sections))
    flat = [copy.deepcopy(el) for idx in selected for el in sections[idx - 1]]
    _set_body_elements(document, flat)
    return _save(document, output_name)


def organize_sections(source: Path, output_name: str, order_spec: str, split_mode: str = "Automático") -> Path:
    """Reorder, filter or duplicate sections of a .docx document."""
    import copy
    from page_ranges import parse_page_order

    document = _open(source)
    sections = _docx_sections(document, split_mode)
    if not sections:
        raise ValueError("o documento está vazio")
    order = parse_page_order(order_spec, len(sections))
    flat = [copy.deepcopy(el) for idx in order for el in sections[idx - 1]]
    _set_body_elements(document, flat)
    return _save(document, output_name)
