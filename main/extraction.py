"""Writes extracted tables and images in the format the user chose.

Shared by the PDF, Word and PowerPoint extractors, which only find the content.
"""

import csv
import html as html_lib
import io
import json
import re
from pathlib import Path
from typing import Iterable, Iterator

from PIL import Image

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


def _workbook(tables: list[Table]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.remove(workbook.active)
    for label, rows in tables:
        title = re.sub(r"[\[\]:*?/\\]", " ", label)[:31]
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append(row)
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
