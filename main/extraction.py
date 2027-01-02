"""Writes extracted tables and images in the format the user chose.

Shared by the PDF, Word and PowerPoint extractors, which only find the content.
"""

import csv
import html as html_lib
import io
import json
import re
import threading
from pathlib import Path
from typing import Iterable, Iterator

from PIL import Image, ImageOps

from downloads import output_directory, output_file, output_name, with_extension

TABLE_FORMATS = ("xlsx", "csv", "json", "md", "html", "txt")
IMAGE_FORMATS = ("png", "jpg", "webp", "bmp", "tiff", "ico")

# A table is (label, rows); rows are lists of cell texts.
Table = tuple[str, list[list[str]]]


def save_tables(tables: list[Table], name: str, fmt: str) -> Path:
    """Save the tables as one .xlsx or .json file, or as one .csv per table in a new folder."""
    if fmt not in TABLE_FORMATS:
        raise ValueError(f"formato inválido: {fmt}")
    if not tables:
        raise ValueError("nenhuma tabela foi encontrada")
    if fmt == "csv":
        folder = output_directory(output_name(name))
        for index, (_, rows) in enumerate(tables, start=1):
            with (folder / f"tabela_{index:03}.csv").open("w", encoding="utf-8-sig", newline="") as file:
                csv.writer(file).writerows(rows)
        return folder
    with output_file(with_extension(name, f".{fmt}")) as (output, file):
        if fmt == "json":
            data = [{"tabela": label, "linhas": rows} for label, rows in tables]
            file.write(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        elif fmt == "md":
            file.write(_tables_markdown(tables).encode("utf-8"))
        elif fmt == "html":
            file.write(_tables_html(tables, name).encode("utf-8"))
        elif fmt == "txt":
            file.write(_tables_txt(tables).encode("utf-8"))
        else:
            file.write(_workbook(tables))
    return output


def _tables_markdown(tables: list[Table]) -> str:
    sections: list[str] = []
    for label, rows in tables:
        clean = [[str(c or "").strip().replace("\n", "<br>").replace("|", r"\|") for c in row] for row in rows]
        clean = [row for row in clean if any(clean_cell for clean_cell in row)]
        if not clean:
            continue
        cols = max(len(r) for r in clean)
        norm = [r + [""] * (cols - len(r)) for r in clean]
        header = "| " + " | ".join(norm[0]) + " |"
        sep = "| " + " | ".join("---" for _ in range(cols)) + " |"
        body = ["| " + " | ".join(r) + " |" for r in norm[1:]]
        sections.append(f"## {label}\n\n" + "\n".join([header, sep, *body]))
    return "\n\n".join(sections)


def _tables_html(tables: list[Table], title: str) -> str:
    sections: list[str] = []
    for label, rows in tables:
        if not rows:
            continue
        ths = "".join(f"<th>{html_lib.escape(str(c or ''))}</th>" for c in rows[0])
        trs = "".join(
            "<tr>" + "".join(f"<td>{html_lib.escape(str(c or ''))}</td>" for c in row) + "</tr>"
            for row in rows[1:]
        )
        sections.append(
            f"<h2>{html_lib.escape(label)}</h2><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>"
        )
    return (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title><style>"
        "body{font-family:sans-serif;font-size:11pt;color:#111;max-width:960px;margin:24px auto;padding:0 16px;}"
        "h2{margin:16pt 0 8pt 0;}table{border-collapse:collapse;width:100%;margin:8pt 0 16pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}th{background:#f2f3f5;}"
        "</style></head><body>" + "\n".join(sections) + "</body></html>"
    )


def _tables_txt(tables: list[Table]) -> str:
    blocks: list[str] = []
    for label, rows in tables:
        lines = [f"--- {label} ---"]
        lines.extend("\t".join(str(c or "") for c in row) for row in rows)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


_SHEET_TITLE_RE = re.compile(r"[\[\]:*?/\\]")
_XLSX_ILLEGAL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _sanitize_xlsx_cell(value: object) -> object:
    if isinstance(value, str):
        return _XLSX_ILLEGAL_CHARS_RE.sub("", value)
    return value


def _workbook(tables: list[Table]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.remove(workbook.active)
    for label, rows in tables:
        title = _XLSX_ILLEGAL_CHARS_RE.sub("", _SHEET_TITLE_RE.sub(" ", label))[:31] or "Tabela"
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append([_sanitize_xlsx_cell(cell) for cell in row])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def load_images(blobs: Iterable[bytes]) -> Iterator[Image.Image]:
    """Open embedded image files, skipping the ones Pillow cannot read (e.g. some vector formats)."""
    for blob in blobs:
        try:
            image = Image.open(io.BytesIO(blob))
            image.load()
        except OSError:
            continue
        yield image


def save_images(images: Iterable[Image.Image], folder_name: str, fmt: str) -> Path:
    """Save the images as imagem_001.<fmt>, ... in a new folder."""
    if fmt not in IMAGE_FORMATS:
        raise ValueError(f"formato inválido: {fmt}")
    output_name(folder_name)
    saved: list[tuple[str, bytes]] = []
    for image in images:
        saved.append((f"imagem_{len(saved) + 1:03}.{fmt}", _encode(image, fmt)))
    if not saved:
        raise ValueError("nenhuma imagem foi encontrada")
    folder = output_directory(folder_name)
    for file_name, data in saved:
        (folder / file_name).write_bytes(data)
    return folder


def _encode(image: Image.Image, fmt: str) -> bytes:
    if fmt == "ico":
        rgba = image.convert("RGBA")
        side = min(256, max(rgba.size))
        rgba.thumbnail((side, side), Image.LANCZOS)
        canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        canvas.paste(rgba, ((side - rgba.width) // 2, (side - rgba.height) // 2))
        ico_sizes = [(s, s) for s in (256, 128, 64, 48, 32, 16) if s <= side] or [(side, side)]
        buffer = io.BytesIO()
        canvas.save(buffer, format="ICO", sizes=ico_sizes)
        return buffer.getvalue()
    if fmt in ("jpg", "bmp") and image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        flat = Image.new("RGB", image.size, "white")  # these formats have no transparency
        flat.paste(image, mask=image.getchannel("A"))
        image = flat
    elif image.mode not in ("RGB", "RGBA", "L", "LA"):
        image = image.convert("RGB")
    if fmt == "jpg" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    buffer = io.BytesIO()
    options = {"quality": 95} if fmt in ("jpg", "webp") else {}
    image.save(buffer, format={"jpg": "JPEG", "tiff": "TIFF"}.get(fmt, fmt.upper()), **options)
    return buffer.getvalue()


def _table_text_direction(page, bbox, pymupdf) -> tuple[float, float]:
    clip = pymupdf.Rect(bbox) + (-2, -2, 2, 2)
    sum_dx = 0.0
    sum_dy = 0.0
    weight = 0
    for block in page.get_text("dict", clip=clip).get("blocks", ()):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", ()):
            chars = sum(len(span["text"].strip()) for span in line.get("spans", ()))
            if not chars:
                continue
            dx, dy = line.get("dir", (1.0, 0.0))
            sum_dx += dx * chars
            sum_dy += dy * chars
            weight += chars
    if not weight:
        return (1.0, 0.0)
    return (sum_dx / weight, sum_dy / weight)


def _orient_table_rows(rows: list[list[str]], direction: tuple[float, float]) -> list[list[str]]:
    if not rows:
        return []
    width = max(len(r) for r in rows)
    grid = [r + [""] * (width - len(r)) for r in rows]
    dx, dy = direction
    if abs(dy) > abs(dx) and dy < -0.5:
        # 90° counterclockwise on page (bottom-to-top columns -> top-to-bottom rows via 90° CW)
        grid = [list(reversed(col)) for col in zip(*grid)]
    elif abs(dy) > abs(dx) and dy > 0.5:
        # 90° clockwise on page (top-to-bottom columns -> restore via 90° CCW)
        grid = [list(col) for col in reversed(list(zip(*grid)))]
    elif dx < -0.5:
        grid = [list(reversed(r)) for r in reversed(grid)]

    grid = [r for r in grid if any(r)]
    if not grid:
        return []
    keep_cols = [c for c in range(len(grid[0])) if any(r[c] for r in grid)]
    return [[r[c] for c in keep_cols] for r in grid] if keep_cols else []


def extract_pdf_page_tables(page, pymupdf) -> list[tuple[tuple[float, float, float, float], list[list[str]]]]:
    """Extract ruled tables from a PDF page, reorienting rotated tables and dropping blank spacer strips."""
    extracted: list[tuple[tuple[float, float, float, float], list[list[str]]]] = []
    for table in page.find_tables().tables:
        cleaned = [
            [
                " ".join(part.strip() for part in ("" if cell is None else str(cell)).splitlines() if part.strip())
                for cell in row
            ]
            for row in table.extract()
        ]
        direction = _table_text_direction(page, table.bbox, pymupdf)
        oriented = _orient_table_rows(cleaned, direction)
        if oriented:
            extracted.append((tuple(float(v) for v in table.bbox), oriented))
    return extracted


_OCR_LOCK = threading.Lock()
_OCR_ENGINE = None


def get_ocr_engine():
    """Return the process-wide RapidOCR engine, initializing it once lazily."""
    global _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_ENGINE is None:
            from rapidocr import RapidOCR

            _OCR_ENGINE = RapidOCR(params={"Global.log_level": "warning"})
        return _OCR_ENGINE


def run_ocr_on_bgr(image_bgr):
    """Run RapidOCR safely on a BGR uint8 numpy array."""
    engine = get_ocr_engine()
    with _OCR_LOCK:
        return engine(image_bgr)


def _load_ocr_bgr(source: Path):
    import numpy as np

    with Image.open(source) as raw:
        image = ImageOps.exif_transpose(raw)
        if image.mode in ("RGBA", "LA") or "transparency" in image.info:
            rgba = image.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, (255, 255, 255))
            canvas.paste(rgba, mask=rgba.getchannel("A"))
            rgb = canvas
        else:
            rgb = image.convert("RGB")
        longest = max(rgb.size)
        if 0 < longest < 700:
            scale = min(2.0, 1000.0 / longest)
            rgb = rgb.resize((round(rgb.width * scale), round(rgb.height * scale)), Image.LANCZOS)
        return np.ascontiguousarray(np.asarray(rgb)[:, :, ::-1])


def _ocr_boxes(source: Path) -> tuple[list[tuple[float, float, float, float, str]], object]:
    bgr = _load_ocr_bgr(source)
    result = run_ocr_on_bgr(bgr)
    if result is None or result.boxes is None or result.txts is None or len(result.boxes) == 0:
        return [], bgr
    items: list[tuple[float, float, float, float, str]] = []
    for box, raw_text in zip(result.boxes, result.txts):
        text = " ".join(str(raw_text or "").split())
        if not text:
            continue
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        items.append((min(xs), min(ys), max(xs), max(ys), text))
    return items, bgr


def _group_ocr_rows(
    items: list[tuple[float, float, float, float, str]],
) -> tuple[list[list[tuple[float, float, float, float, str]]], float]:
    if not items:
        return [], 12.0
    heights = sorted(max(1.0, y1 - y0) for _x0, y0, _x1, y1, _txt in items)
    h_med = max(6.0, heights[len(heights) // 2])
    ordered = sorted(items, key=lambda item: ((item[1] + item[3]) / 2.0, item[0]))

    rows: list[list[tuple[float, float, float, float, str]]] = []
    row_cys: list[float] = []
    row_ys: list[tuple[float, float]] = []
    for item in ordered:
        x0, y0, x1, y1, _txt = item
        cy = (y0 + y1) / 2.0
        if rows:
            ry0, ry1 = row_ys[-1]
            v_overlap = max(0.0, min(y1, ry1) - max(y0, ry0))
            min_h = max(1.0, min(y1 - y0, ry1 - ry0))
            if abs(cy - row_cys[-1]) <= max(6.0, 0.55 * h_med) or v_overlap >= 0.35 * min_h:
                rows[-1].append(item)
                n = len(rows[-1])
                row_cys[-1] = (row_cys[-1] * (n - 1) + cy) / n
                row_ys[-1] = (min(ry0, y0), max(ry1, y1))
                continue
        rows.append([item])
        row_cys.append(cy)
        row_ys.append((y0, y1))

    for row in rows:
        row.sort(key=lambda item: item[0])
    return rows, h_med


def _has_vertical_separator(dark_mask, x0: int, x1: int, y0: int, y1: int) -> bool:
    """Check if a vertical dark line spans [y0, y1) inside [x0, x1) touching only gap pixels."""
    if x1 - x0 < 2 or y1 - y0 < 6:
        return False
    band = dark_mask[max(0, y0) : max(0, y1), max(0, x0) : max(0, x1)]
    if band.size == 0:
        return False
    return bool(band.mean(axis=0).max() >= 0.65)


def _ocr_rows_to_table(
    rows: list[list[tuple[float, float, float, float, str]]],
    h_med: float,
    bgr,
) -> list[list[str]]:
    from bisect import bisect_left

    if not rows:
        return []
    gray = bgr.mean(axis=2)
    dark_mask = gray < 185

    merged_rows: list[list[tuple[float, float, float, float, str]]] = []
    merge_gap = max(8.0, 0.75 * h_med)
    for row in rows:
        merged: list[tuple[float, float, float, float, str]] = [row[0]]
        for x0, y0, x1, y1, txt in row[1:]:
            px0, py0, px1, py1, ptxt = merged[-1]
            if (x0 - px1) <= merge_gap and not _has_vertical_separator(
                dark_mask, int(px1), int(x0), int(min(py0, y0)), int(max(py1, y1)),
            ):
                merged[-1] = (px0, min(py0, y0), max(px1, x1), max(py1, y1), f"{ptxt} {txt}")
            else:
                merged.append((x0, y0, x1, y1, txt))
        merged_rows.append(merged)

    multi_indices = [idx for idx, row in enumerate(merged_rows) if len(row) >= 2]
    if len(multi_indices) < 2:
        return []

    max_cells = max(len(merged_rows[idx]) for idx in multi_indices)
    seed_rows = [merged_rows[idx] for idx in multi_indices if len(merged_rows[idx]) >= max(2, max_cells - 1)]
    # Sweep-Line interval merge in O(S log S): sorted by x0, only the rightmost active column can overlap
    seed_spans = sorted((x0, x1) for row in seed_rows for x0, _y0, x1, _y1, _txt in row)
    columns: list[list[float]] = []
    for sx0, sx1 in seed_spans:
        if columns and (columns[-1][1] - sx0) > 2.0:
            if sx1 > columns[-1][1]:
                columns[-1][1] = sx1
        else:
            columns.append([sx0, sx1])
    if len(columns) < 2:
        return []

    col_starts = [c[0] for c in columns]
    col_centers = [(c[0] + c[1]) / 2.0 for c in columns]
    n_cols = len(columns)
    start_row, end_row = multi_indices[0], multi_indices[-1]
    grid: list[list[str]] = []
    for row in merged_rows[start_row : end_row + 1]:
        cells = [""] * n_cols
        for x0, _y0, x1, _y1, txt in row:
            # Binary search first column starting past x0; only neighbors can overlap [x0, x1]
            pos = bisect_left(col_starts, x1)
            best_overlap = 0.0
            col_idx = -1
            check = pos - 1
            while check >= 0 and columns[check][1] > x0:
                ov = min(x1, columns[check][1]) - max(x0, columns[check][0])
                if ov > best_overlap:
                    best_overlap = ov
                    col_idx = check
                check -= 1
            if col_idx == -1:
                cx = (x0 + x1) / 2.0
                cpos = bisect_left(col_centers, cx)
                if cpos == 0:
                    col_idx = 0
                elif cpos >= n_cols:
                    col_idx = n_cols - 1
                else:
                    col_idx = cpos - 1 if abs(col_centers[cpos - 1] - cx) <= abs(col_centers[cpos] - cx) else cpos
            cells[col_idx] = f"{cells[col_idx]} {txt}".strip() if cells[col_idx] else txt
        if any(cells):
            grid.append(cells)

    if len(grid) < 2:
        return []
    keep_cols = [c for c in range(len(columns)) if any(row[c] for row in grid)]
    if len(keep_cols) < 2:
        return []
    return [[row[c] for c in keep_cols] for row in grid]


def extract_image_text(source: Path, output_name: str) -> Path:
    """Extract text from an image file using RapidOCR and save it as UTF-8 .txt."""
    items, _bgr = _ocr_boxes(source)
    if not items:
        raise ValueError("nenhum texto foi encontrado na imagem")
    rows, h_med = _group_ocr_rows(items)
    lines: list[str] = []
    for row in rows:
        parts = [row[0][4]]
        px1 = row[0][2]
        for x0, _y0, x1, _y1, txt in row[1:]:
            sep = "  " if (x0 - px1) > max(12.0, 1.5 * h_med) else " "
            parts.append(f"{sep}{txt}")
            px1 = x1
        lines.append("".join(parts))
    with output_file(with_extension(output_name, ".txt")) as (output, file):
        file.write("\n".join(lines).encode("utf-8"))
    return output


def find_manual_term_spans(text: str, terms: list[str], *, merge_fn=None) -> list[tuple[int, int, str]]:
    """Locate exact (or whitespace-flexible) occurrences of manual redaction terms in ``text``."""
    import re

    spans: list[tuple[int, int, str]] = []
    seen_terms: set[str] = set()
    for term in terms:
        if not term or term in seen_terms:
            continue
        seen_terms.add(term)
        matched = False
        idx = 0
        t_len = len(term)
        while (found_at := text.find(term, idx)) != -1:
            spans.append((found_at, found_at + t_len, "manual"))
            idx = found_at + t_len
            matched = True
        if not matched:
            parts = term.split()
            if parts:
                ws_pattern = r"\s+".join(re.escape(part) for part in parts)
                for m in re.finditer(ws_pattern, text):
                    spans.append((m.start(), m.end(), "manual"))
    if merge_fn is not None:
        return merge_fn(spans)
    return spans


def extract_image_tables(source: Path, output_name: str, fmt: str) -> Path:
    """Extract a structured table from an image via OCR spatial clustering."""
    if fmt not in TABLE_FORMATS:
        raise ValueError(f"formato inválido: {fmt}")
    items, bgr = _ocr_boxes(source)
    rows, h_med = _group_ocr_rows(items)
    grid = _ocr_rows_to_table(rows, h_med, bgr)
    tables: list[Table] = [("Tabela 1", grid)] if grid else []
    return save_tables(tables, output_name, fmt)
