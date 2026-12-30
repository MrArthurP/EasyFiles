"""Conversions between file types (images, PDF, Word, PowerPoint, Excel, HTML, Markdown)."""

import base64
import codecs
import csv
import html as html_lib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, time
from pathlib import Path
from urllib.parse import quote, unquote

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "main"))

from downloads import output_directory, output_file, output_name, temporary_output_dir, with_extension
from extraction import _encode as encode_image, extract_pdf_page_tables, save_tables
import portable_libreoffice

BULLETS = ("•", "▪", "●", "◦", "·")


_IMAGE_TARGETS = ("pdf", "png", "jpg", "webp", "tiff", "bmp", "ico")


def convert_image(source: Path, name: str, target_format: str) -> Path:
    """Convert an image file into PDF or another image format (PNG, JPG, WEBP, TIFF, BMP, ICO)."""
    fmt = target_format.strip().lower().lstrip(".")
    fmt = {"jpeg": "jpg", "tif": "tiff"}.get(fmt, fmt)
    if fmt not in _IMAGE_TARGETS:
        raise ValueError(f"formato de imagem inválido: {target_format}")
    if fmt == "pdf":
        return images_to_pdf([source], name)

    out_name = with_extension(name, f".{fmt}")
    with Image.open(source) as image:
        data = encode_image(image, fmt)
    with output_file(out_name) as (output, file):
        file.write(data)
    return output


_IMAGE_TRANSFORMS = (
    "90° horário",
    "90° anti-horário",
    "180°",
    "Espelhar horizontal",
    "Espelhar vertical",
)

_IMAGE_TRANSFORM_MAP: dict[str, tuple[float, bool, bool]] = {
    "90° horário": (90.0, False, False),
    "90° anti-horário": (270.0, False, False),
    "180°": (180.0, False, False),
    "Espelhar horizontal": (0.0, True, False),
    "Espelhar vertical": (0.0, False, True),
}


def _parse_bool_flag(raw) -> bool:
    return str(raw or "").strip().lower() in ("sim", "true", "1", "yes", "on")


def _parse_optional_dim(raw, label: str) -> int:
    s = str(raw or "").strip()
    if not s:
        return 0
    try:
        val = int(round(float(s)))
    except ValueError as exc:
        raise ValueError(f"{label} inválida") from exc
    if val < 1:
        raise ValueError(f"{label} deve ser maior que zero")
    return val


def _parse_crop_box_spec(raw) -> dict[str, float] | None:
    if not raw:
        return None
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict):
        return None
    x = max(0.0, min(0.99, float(data.get("x", 0.0))))
    y = max(0.0, min(0.99, float(data.get("y", 0.0))))
    w = max(0.01, min(1.0 - x, float(data.get("width", 1.0 - x))))
    h = max(0.01, min(1.0 - y, float(data.get("height", 1.0 - y))))
    if x <= 1e-4 and y <= 1e-4 and w >= 0.999 and h >= 0.999:
        return None
    return {"x": x, "y": y, "width": w, "height": h}


def _parse_margins_pct(raw: str) -> tuple[float, float, float, float] | None:
    text = str(raw or "").strip()
    if not text:
        return None
    parts = [p.strip() for p in re.split(r"[,;\s]+", text) if p.strip()]
    if len(parts) == 1:
        nums = [float(parts[0])] * 4
    elif len(parts) == 4:
        nums = [float(p) for p in parts]
    else:
        raise ValueError("informe 1 ou 4 margens de corte em % (ex.: 10 ou 5, 10, 5, 10)")
    for n in nums:
        if not 0.0 <= n < 95.0:
            raise ValueError("cada margem em % deve ficar entre 0 e 94")
    return (nums[0], nums[1], nums[2], nums[3])


def _apply_image_geometry(
    image: Image.Image,
    *,
    rotate_deg: float = 0.0,
    flip_h: bool = False,
    flip_v: bool = False,
    crop_box: dict[str, float] | None = None,
    margins_pct: tuple[float, float, float, float] | None = None,
    target_w: int = 0,
    target_h: int = 0,
    preserve_aspect: bool = True,
) -> Image.Image:
    out = ImageOps.exif_transpose(image)
    if flip_h:
        out = ImageOps.mirror(out)
    if flip_v:
        out = ImageOps.flip(out)

    deg = float(rotate_deg or 0.0) % 360.0
    if abs(deg) > 1e-3:
        rounded = round(deg)
        if abs(deg - rounded) < 1e-3 and rounded % 90 == 0:
            turns = rounded % 360
            if turns == 90:
                out = out.transpose(Image.Transpose.ROTATE_270)
            elif turns == 180:
                out = out.transpose(Image.Transpose.ROTATE_180)
            elif turns == 270:
                out = out.transpose(Image.Transpose.ROTATE_90)
        else:
            src_alpha = out if "A" in out.mode else out.convert("RGBA")
            out = src_alpha.rotate(-deg, resample=Image.BICUBIC, expand=True)

    cur_w, cur_h = max(1, out.width), max(1, out.height)
    if crop_box is not None:
        left = max(0, min(cur_w - 1, round(crop_box["x"] * cur_w)))
        top = max(0, min(cur_h - 1, round(crop_box["y"] * cur_h)))
        right = max(left + 1, min(cur_w, round((crop_box["x"] + crop_box["width"]) * cur_w)))
        bottom = max(top + 1, min(cur_h, round((crop_box["y"] + crop_box["height"]) * cur_h)))
        out = out.crop((left, top, right, bottom))
    elif margins_pct is not None and any(m > 0 for m in margins_pct):
        m_left, m_top, m_right, m_bottom = margins_pct
        left = round(cur_w * (m_left / 100.0))
        top = round(cur_h * (m_top / 100.0))
        right = cur_w - round(cur_w * (m_right / 100.0))
        bottom = cur_h - round(cur_h * (m_bottom / 100.0))
        if right <= left or bottom <= top:
            raise ValueError("as margens de corte são maiores que a imagem")
        out = out.crop((left, top, right, bottom))

    cur_w, cur_h = max(1, out.width), max(1, out.height)
    if target_w and target_h:
        if preserve_aspect:
            scale = min(target_w / cur_w, target_h / cur_h)
            new_w = max(1, round(cur_w * scale))
            new_h = max(1, round(cur_h * scale))
        else:
            new_w, new_h = target_w, target_h
        out = out.resize((new_w, new_h), Image.LANCZOS)
    elif target_w:
        new_h = max(1, round(cur_h * (target_w / cur_w)))
        out = out.resize((target_w, new_h), Image.LANCZOS)
    elif target_h:
        new_w = max(1, round(cur_w * (target_h / cur_h)))
        out = out.resize((new_w, new_h), Image.LANCZOS)
    return out


def _image_output_ext(source: Path) -> str:
    ext = source.suffix.lower().lstrip(".")
    if ext == "jpeg":
        return "jpg"
    if ext == "tif":
        return "tiff"
    return ext if ext in ("png", "jpg", "webp", "tiff", "bmp") else "png"


def _encode_image_quality(image: Image.Image, fmt: str, quality: int = 90) -> bytes:
    fmt = {"jpeg": "jpg", "tif": "tiff"}.get(fmt.lower(), fmt.lower())
    if fmt in ("jpg", "bmp") and image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        image = flat
    elif fmt == "jpg" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif image.mode not in ("RGB", "RGBA", "L", "LA"):
        image = image.convert("RGB")
    buf = io.BytesIO()
    pil_fmt = {"jpg": "JPEG", "tiff": "TIFF"}.get(fmt, fmt.upper())
    kwargs = {"optimize": True}
    if fmt in ("jpg", "webp"):
        kwargs["quality"] = max(10, min(95, int(quality)))
    image.save(buf, format=pil_fmt, **kwargs)
    return buf.getvalue()


def _save_image_batch(sources: list[Path], name: str, transform_fn) -> Path:
    if not sources:
        raise ValueError("selecione pelo menos uma imagem")
    if len(sources) == 1:
        src = sources[0]
        fmt, data = transform_fn(src)
        with output_file(with_extension(name, f".{fmt}")) as (output, file):
            file.write(data)
        return output
    folder = output_directory(output_name(name))
    used: set[str] = set()
    for src in sources:
        fmt, data = transform_fn(src)
        candidate = f"{src.stem}.{fmt}"
        n = 2
        while candidate.lower() in used:
            candidate = f"{src.stem}_{n}.{fmt}"
            n += 1
        used.add(candidate.lower())
        (folder / candidate).write_bytes(data)
    return folder


def image_compress(sources: list[Path], name: str, quality: str = "75", max_width: str = "") -> Path:
    """Compress 1+ images by adjusting quality (10-95) and optional maximum width."""
    try:
        q_val = max(10, min(95, int(str(quality).strip() or "75")))
    except ValueError as exc:
        raise ValueError("qualidade inválida (informe um número de 10 a 95)") from exc
    max_w = 0
    if str(max_width).strip():
        try:
            max_w = int(str(max_width).strip())
        except ValueError as exc:
            raise ValueError("largura máxima inválida") from exc
        if max_w < 16:
            raise ValueError("a largura máxima deve ser pelo menos 16 px")

    def _run(src: Path) -> tuple[str, bytes]:
        ext = _image_output_ext(src)
        out_fmt = "webp" if ext == "bmp" else ext
        with Image.open(src) as raw:
            img = ImageOps.exif_transpose(raw)
            if max_w and img.width > max_w:
                new_h = max(1, round(img.height * (max_w / img.width)))
                img = img.resize((max_w, new_h), Image.LANCZOS)
            return out_fmt, _encode_image_quality(img, out_fmt, quality=q_val)

    return _save_image_batch(sources, name, _run)


def image_crop(
    sources: list[Path],
    name: str,
    margins: str = "",
    crop_box: str = "",
    rotate_deg: str = "0",
    flip_h: str = "Não",
    flip_v: str = "Não",
    width: str = "",
    height: str = "",
    keep_aspect: str = "Sim",
) -> Path:
    """Crop 1+ images (normalized box or % margins) with optional rotation, flip and resize."""
    parsed_box = _parse_crop_box_spec(crop_box)
    parsed_margins = _parse_margins_pct(margins) if parsed_box is None and str(margins or "").strip() else None
    deg = float(str(rotate_deg or "0").strip() or "0")
    fh = _parse_bool_flag(flip_h)
    fv = _parse_bool_flag(flip_v)
    target_w = _parse_optional_dim(width, "largura")
    target_h = _parse_optional_dim(height, "altura")
    preserve = str(keep_aspect).strip().lower() != "não"
    if (
        parsed_box is None
        and (parsed_margins is None or not any(m > 0 for m in parsed_margins))
        and abs(deg % 360.0) <= 1e-3
        and not fh
        and not fv
        and not target_w
        and not target_h
    ):
        raise ValueError("defina uma área de corte, rotação ou novo tamanho")

    def _run(src: Path) -> tuple[str, bytes]:
        fmt = _image_output_ext(src)
        with Image.open(src) as raw:
            out = _apply_image_geometry(
                raw,
                rotate_deg=deg,
                flip_h=fh,
                flip_v=fv,
                crop_box=parsed_box,
                margins_pct=parsed_margins,
                target_w=target_w,
                target_h=target_h,
                preserve_aspect=preserve,
            )
            return fmt, _encode_image_quality(out, fmt, quality=94)

    return _save_image_batch(sources, name, _run)


_IMAGE_ASPECT_RATIOS: tuple[str, ...] = ("Livre", "1:1", "4:3", "16:9", "3:4", "9:16")
_IMAGE_ASPECT_VALUES: dict[str, float | None] = {
    "Livre": None,
    "1:1": 1.0,
    "4:3": 4.0 / 3.0,
    "16:9": 16.0 / 9.0,
    "3:4": 3.0 / 4.0,
    "9:16": 9.0 / 16.0,
}


def _center_crop_box_for_ratio(cur_w: int, cur_h: int, target_ratio: float) -> dict[str, float] | None:
    cur_ratio = cur_w / max(1, cur_h)
    if abs(cur_ratio - target_ratio) < 1e-3:
        return None
    if cur_ratio > target_ratio:
        crop_w_norm = (target_ratio * cur_h) / max(1, cur_w)
        return {"x": (1.0 - crop_w_norm) / 2.0, "y": 0.0, "width": crop_w_norm, "height": 1.0}
    crop_h_norm = (cur_w / target_ratio) / max(1, cur_h)
    return {"x": 0.0, "y": (1.0 - crop_h_norm) / 2.0, "width": 1.0, "height": crop_h_norm}


def image_resize(
    sources: list[Path],
    name: str,
    width: str = "",
    height: str = "",
    keep_aspect: str = "Sim",
    *,
    crop_box: str = "",
    rotate_deg: str = "0",
    flip_h: str = "Não",
    flip_v: str = "Não",
    aspect_ratio: str = "Livre",
) -> Path:
    """Resize 1+ images to the given width/height or preset aspect ratio (with optional crop/rotate)."""
    target_w = _parse_optional_dim(width, "largura")
    target_h = _parse_optional_dim(height, "altura")
    parsed_box = _parse_crop_box_spec(crop_box)
    deg = float(str(rotate_deg or "0").strip() or "0")
    fh = _parse_bool_flag(flip_h)
    fv = _parse_bool_flag(flip_v)
    ratio_key = str(aspect_ratio or "Livre").strip() or "Livre"
    if ratio_key not in _IMAGE_ASPECT_VALUES:
        raise ValueError(f"proporção inválida: {aspect_ratio}")
    ratio_val = _IMAGE_ASPECT_VALUES[ratio_key]
    if (
        not target_w
        and not target_h
        and parsed_box is None
        and ratio_val is None
        and abs(deg % 360.0) <= 1e-3
        and not fh
        and not fv
    ):
        raise ValueError("informe a nova largura, altura, proporção ou ambas")
    preserve = str(keep_aspect).strip().lower() != "não"

    eff_w, eff_h = target_w, target_h
    if ratio_val is not None:
        if eff_w and not eff_h:
            eff_h = max(1, round(eff_w / ratio_val))
        elif eff_h and not eff_w:
            eff_w = max(1, round(eff_h * ratio_val))

    def _run(src: Path) -> tuple[str, bytes]:
        fmt = _image_output_ext(src)
        with Image.open(src) as raw:
            base = _apply_image_geometry(
                raw,
                rotate_deg=deg,
                flip_h=fh,
                flip_v=fv,
                crop_box=parsed_box,
            )
            ratio_box = _center_crop_box_for_ratio(base.width, base.height, ratio_val) if (ratio_val and parsed_box is None and preserve) else None
            resized = _apply_image_geometry(
                base,
                crop_box=ratio_box,
                target_w=eff_w,
                target_h=eff_h,
                preserve_aspect=preserve,
            )
            return fmt, _encode_image_quality(resized, fmt, quality=92)

    return _save_image_batch(sources, name, _run)


def image_rotate(
    sources: list[Path],
    name: str,
    transform: str = "90° horário",
    *,
    crop_box: str = "",
    rotate_deg: str = "",
    flip_h: str = "",
    flip_v: str = "",
    width: str = "",
    height: str = "",
    keep_aspect: str = "Sim",
) -> Path:
    """Rotate or mirror 1+ images (plus optional crop/resize from the visual editor)."""
    has_manual_rot = bool(str(rotate_deg or "").strip() or str(flip_h or "").strip() or str(flip_v or "").strip())
    if has_manual_rot:
        deg = float(str(rotate_deg or "0").strip() or "0")
        fh = _parse_bool_flag(flip_h)
        fv = _parse_bool_flag(flip_v)
    else:
        if transform not in _IMAGE_TRANSFORM_MAP:
            raise ValueError(f"transformação inválida: {transform}")
        deg, fh, fv = _IMAGE_TRANSFORM_MAP[transform]

    parsed_box = _parse_crop_box_spec(crop_box)
    target_w = _parse_optional_dim(width, "largura")
    target_h = _parse_optional_dim(height, "altura")
    preserve = str(keep_aspect).strip().lower() != "não"

    def _run(src: Path) -> tuple[str, bytes]:
        fmt = _image_output_ext(src)
        with Image.open(src) as raw:
            out = _apply_image_geometry(
                raw,
                rotate_deg=deg,
                flip_h=fh,
                flip_v=fv,
                crop_box=parsed_box,
                target_w=target_w,
                target_h=target_h,
                preserve_aspect=preserve,
            )
            return fmt, _encode_image_quality(out, fmt, quality=95)

    return _save_image_batch(sources, name, _run)


def image_strip_metadata(sources: list[Path], name: str) -> Path:
    """Remove EXIF, GPS and XMP metadata from 1+ images by re-encoding pixel data."""

    def _run(src: Path) -> tuple[str, bytes]:
        fmt = _image_output_ext(src)
        with Image.open(src) as raw:
            img = ImageOps.exif_transpose(raw)
            if img.mode == "P":
                clean = Image.new("RGBA", img.size)
                clean.paste(img.convert("RGBA"))
            else:
                clean = Image.new(img.mode, img.size)
                clean.paste(img)
            return fmt, _encode_image_quality(clean, fmt, quality=95)

    return _save_image_batch(sources, name, _run)


def images_to_pdf(sources: list[Path], name: str) -> Path:
    pages = []
    try:
        for source in sources:
            with Image.open(source) as image:
                pages.append(image.convert("RGB"))
        first_page, *remaining_pages = pages
        with output_file(with_extension(name, ".pdf")) as (output, file):
            first_page.save(
                file,
                format="PDF",
                save_all=True,
                append_images=remaining_pages,
                resolution=150,
            )
    finally:
        for page in pages:
            page.close()
    return output


def pdf_to_png(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "png")


def pdf_to_jpg(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "jpg")


def pdf_to_webp(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "webp")


def pdf_to_tiff(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "tiff")


def pdf_to_bmp(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "bmp")


def pdf_to_ico(source: Path, folder_name: str) -> Path:
    return _pdf_to_images(source, folder_name, "ico")


def _pdf_to_images(source: Path, folder_name: str, extension: str) -> Path:
    import pymupdf

    fmt = extension.strip().lower().lstrip(".")
    fmt = {"jpeg": "jpg", "tif": "tiff"}.get(fmt, fmt)
    if fmt not in ("png", "jpg", "webp", "tiff", "bmp", "ico"):
        raise ValueError(f"formato de imagem inválido: {extension}")
    output_name(folder_name)
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        with pymupdf.open(source) as document:
            if not document.page_count:
                raise ValueError("o PDF não contém páginas")
            for index, page in enumerate(document, start=1):
                target = temp_dir / f"pagina_{index:03}.{fmt}"
                pixmap = page.get_pixmap(dpi=150, alpha=False)
                if fmt in ("png", "jpg"):
                    pixmap.save(str(target))
                else:
                    with Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples) as img:
                        target.write_bytes(encode_image(img, fmt))
        destination = output_directory(folder_name)
        for image in temp_dir.iterdir():
            shutil.copyfile(image, destination / image.name)
    return destination


PDF_HTML_MODES = ("Layout fiel", "Texto corrido")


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


_HTML_TAG_STRIP_RE = re.compile(r"<[^>]+>")


def pdf_to_html(source: Path, name: str, mode: str = "Layout fiel") -> Path:
    """Convert a PDF file into a standalone HTML5 page (fixed visual layout or reflowable text)."""
    import pymupdf

    if mode not in PDF_HTML_MODES:
        raise ValueError(f"modo inválido: {mode}")

    if mode == "Texto corrido":
        with tempfile.TemporaryDirectory(prefix="easyfiles_pdf_html_") as temp:
            temp_dir = Path(temp)
            with temporary_output_dir(temp_dir):
                md_path = pdf_to_markdown(source, f"{source.stem}.md")
            md_text = _read_text_file(md_path)
            if not md_text.strip():
                raise ValueError("o PDF não contém texto para converter em HTML")
            html_text = _markdown_to_html_string(md_text, title=source.stem)
            html_text = _inline_local_images(html_text, md_path.parent)
    else:
        sections: list[str] = []
        has_content = False
        with pymupdf.open(source) as document:
            if not document.page_count:
                raise ValueError("o PDF não contém páginas")
            for idx, page in enumerate(document, start=1):
                rect = page.rect
                page_html = page.get_text("html") or ""
                vec_svg = _extract_pdf_page_svg(page)
                if not has_content and ("<img" in page_html or vec_svg or _HTML_TAG_STRIP_RE.sub("", page_html).strip()):
                    has_content = True
                w_pt = max(1.0, float(rect.width))
                h_pt = max(1.0, float(rect.height))
                sections.append(
                    f'<section class="ef-pdf-page" data-page="{idx}" '
                    f'style="width:{w_pt:.2f}pt;min-height:{h_pt:.2f}pt;">\n{vec_svg}\n{page_html}\n</section>'
                )
        if not has_content:
            raise ValueError(
                "o PDF não contém texto ou imagens (use PDF > Otimizar > OCR PDF antes, se for digitalizado)"
            )
        safe_title = html_lib.escape(source.stem)
        body = "\n".join(sections)
        html_text = (
            "<!doctype html>\n"
            '<html lang="pt-BR">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{safe_title}</title>\n"
            "<style>\n"
            "  * { box-sizing: border-box; }\n"
            "  body { margin: 0; padding: 24px 12px; background: #1e1f24; display: flex; flex-direction: column; align-items: center; gap: 20px; }\n"
            "  .ef-pdf-page { position: relative; background: #fff; color: #111; box-shadow: 0 8px 28px rgba(0,0,0,0.38); overflow: hidden; max-width: 100%; }\n"
            "  .ef-pdf-vec { position: absolute; left: 0; top: 0; width: 100%; height: 100%; z-index: 0; pointer-events: none; }\n"
            "  .ef-pdf-page > div { position: relative !important; z-index: 1; width: 100% !important; height: 100% !important; background: transparent !important; }\n"
            "  @media print { body { padding: 0; background: #fff; gap: 0; } .ef-pdf-page { box-shadow: none; page-break-after: always; } }\n"
            "</style>\n"
            f"</head>\n<body>\n{body}\n</body>\n</html>\n"
        )

    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(html_text.encode("utf-8"))
    return output


def _pdf_document_to_pptx(document, out_name: str, empty_error: str) -> Path:
    from pptx import Presentation
    from pptx.util import Emu

    if not document.page_count:
        raise ValueError(empty_error)
    presentation = Presentation()
    with tempfile.TemporaryDirectory() as temp:
        first = document[0].rect
        presentation.slide_width = Emu(round(first.width * 12700))
        presentation.slide_height = Emu(round(first.height * 12700))
        blank = presentation.slide_layouts[6]
        for index, page in enumerate(document, start=1):
            image = Path(temp) / f"pagina_{index:03}.png"
            page.get_pixmap(dpi=150, alpha=False).save(str(image))
            slide = presentation.slides.add_slide(blank)
            slide.shapes.add_picture(
                str(image), 0, 0, width=presentation.slide_width, height=presentation.slide_height
            )
    with output_file(with_extension(out_name, ".pptx")) as (output, file):
        presentation.save(file)
    return output


def pdf_to_powerpoint(source: Path, name: str) -> Path:
    """One slide per page, with the page as a picture (the text is not editable)."""
    import pymupdf

    with pymupdf.open(source) as document:
        return _pdf_document_to_pptx(document, name, "o PDF não contém páginas")


def _clean_md_cell(value: object) -> str:
    text = "" if value is None else str(value)
    lines = [" ".join(part.split()) for part in text.strip().splitlines()]
    return "<br>".join(line for line in lines if line).replace("|", r"\|")


def _markdown_table(rows: list[list[object]]) -> str:
    clean_rows = [
        [_clean_md_cell(cell) for cell in row]
        for row in rows
        if any(str(cell or "").strip() for cell in row)
    ]
    if not clean_rows:
        return ""
    col_count = max(len(row) for row in clean_rows)
    normalized = [row + [""] * (col_count - len(row)) for row in clean_rows]
    header = "| " + " | ".join(normalized[0]) + " |"
    separator = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body = ["| " + " | ".join(row) + " |" for row in normalized[1:]]
    return "\n".join([header, separator, *body])


def _write_markdown_document(name: str, items: list[tuple[str, object]]) -> Path:
    name = with_extension(name, ".md")
    has_images = any(kind == "img" for kind, _ in items)
    with output_file(name) as (output, file):
        assets_dir = output_directory(f"{output.stem}_imagens") if has_images else None
        rendered: list[str] = []
        image_index = 0
        for kind, payload in items:
            if kind == "md":
                text = str(payload).strip()
                if text:
                    rendered.append(text)
            elif kind == "img" and assets_dir is not None:
                image_index += 1
                filename = f"imagem_{image_index:03d}.png"
                target = assets_dir / filename
                payload.save(str(target), format="PNG")
                payload.close()
                rel = quote(f"{assets_dir.name}/{filename}")
                rendered.append(f"![Imagem {image_index}]({rel})")
        file.write("\n\n".join(rendered).encode("utf-8"))
    return output


def _inside_any_table(bbox: tuple[float, float, float, float], table_rects: list, pymupdf) -> bool:
    rect = pymupdf.Rect(bbox)
    area = max(rect.get_area(), 1e-6)
    center = pymupdf.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
    for t_rect in table_rects:
        if t_rect.contains(center):
            return True
        inter = rect & t_rect
        if not inter.is_empty and (inter.get_area() / area) >= 0.5:
            return True
    return False


def _extract_pdf_pil_image(document, info: dict, inline_blocks: list[dict], pymupdf) -> Image.Image | None:
    xref = int(info.get("xref") or 0)
    if xref > 0:
        try:
            smask = int(info.get("smask") or 0)
            pixmap = pymupdf.Pixmap(document, xref)
            if pixmap.colorspace is not None and pixmap.colorspace.n > 3:
                pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
            if smask:
                try:
                    pixmap = pymupdf.Pixmap(pixmap, pymupdf.Pixmap(document, smask))
                except (RuntimeError, ValueError):
                    pass
            mode = {1: "L", 2: "LA", 3: "RGB", 4: "RGBA"}.get(pixmap.n)
            if mode:
                return Image.frombytes(mode, (pixmap.width, pixmap.height), pixmap.samples)
        except (RuntimeError, ValueError, KeyError):
            pass

    target = pymupdf.Rect(info["bbox"])
    for block in inline_blocks:
        raw = block.get("image")
        if not raw:
            continue
        b_rect = pymupdf.Rect(block["bbox"])
        if not (b_rect & target).is_empty:
            with Image.open(io.BytesIO(raw)) as img:
                return img.convert("RGBA" if "A" in img.getbands() else "RGB")
    return None


def _line_matches_blank_after(line_bbox, seg: dict) -> bool:
    """Return True when a horizontal vector segment lies immediately after a text line on its baseline."""
    _lx0, ly0, lx1, ly1 = (float(v) for v in line_bbox)
    lh = max(1.0, ly1 - ly0)
    if not (ly0 + 0.35 * lh <= seg["y"] <= ly1 + 5.0):
        return False
    gap = seg["x0"] - lx1
    return -8.0 <= gap <= 36.0


def _inject_md_blanks(line: dict, blanks: list[dict]) -> str:
    text = "".join(span["text"] for span in line["spans"]).strip()
    if not text or not blanks:
        return text
    matches = [b for b in blanks if _line_matches_blank_after(line["bbox"], b)]
    if not matches:
        return text
    best = min(matches, key=lambda b: abs(b["x0"] - float(line["bbox"][2])))
    n_chars = max(6, min(48, int(round(best["width"] / 5.2))))
    return f"{text} {'_' * n_chars}"


def pdf_to_markdown(source: Path, name: str) -> Path:
    """Convert PDF text (headings, bold, bullets), divider lines, blanks, tables and images into Markdown."""
    import pymupdf

    sizes: Counter = Counter()
    pages_entries: list[list[tuple[float, float, str, object]]] = []
    with pymupdf.open(source) as document:
        for page in document:
            page_w = float(page.rect.width)
            entries: list[tuple[float, float, str, object]] = []
            table_rects = []
            for bbox, rows in extract_pdf_page_tables(page, pymupdf):
                table_md = _markdown_table(rows)
                if table_md:
                    table_rects.append(pymupdf.Rect(bbox))
                    entries.append((float(bbox[1]), float(bbox[0]), "md", table_md))

            raw_blocks = page.get_text("dict")["blocks"]
            inline_image_blocks = [block for block in raw_blocks if block["type"] == 1]

            text_lines_bboxes: list[tuple[float, float, float, float]] = []
            for block in raw_blocks:
                if block["type"] != 0 or _inside_any_table(block["bbox"], table_rects, pymupdf):
                    continue
                for line in block["lines"]:
                    if "".join(s["text"] for s in line["spans"]).strip():
                        text_lines_bboxes.append(tuple(float(v) for v in line["bbox"]))

            h_lines = _extract_pdf_horizontal_lines(page)
            blank_lines: list[dict] = []
            for seg in h_lines:
                mid_rect = (seg["x0"], seg["y"] - 1.0, seg["x1"], seg["y"] + 1.0)
                if _inside_any_table(mid_rect, table_rects, pymupdf):
                    continue
                if any(_line_matches_blank_after(lb, seg) for lb in text_lines_bboxes):
                    blank_lines.append(seg)
                elif seg["width"] >= 0.52 * page_w:
                    entries.append((seg["y"], seg["x0"], "md", "---"))

            for block in raw_blocks:
                if block["type"] != 0:
                    continue
                if _inside_any_table(block["bbox"], table_rects, pymupdf):
                    continue
                lines = [line for line in block["lines"] if "".join(s["text"] for s in line["spans"]).strip()]
                if not lines:
                    continue
                for line in lines:
                    for span in line["spans"]:
                        text = span["text"].strip()
                        if text:
                            sizes[round(span["size"])] += len(text)
                entries.append((float(block["bbox"][1]), float(block["bbox"][0]), "text", (lines, blank_lines)))

            for info in page.get_image_info(xrefs=True):
                if info.get("width", 0) < 8 or info.get("height", 0) < 8:
                    continue
                pil_img = _extract_pdf_pil_image(document, info, inline_image_blocks, pymupdf)
                if pil_img is not None:
                    bbox = info["bbox"]
                    entries.append((float(bbox[1]), float(bbox[0]), "img", pil_img))

            entries.sort(key=lambda item: (round(item[0], 1), round(item[1], 1)))
            pages_entries.append(entries)

    flat_entries = [entry for page_list in pages_entries for entry in page_list]
    if not flat_entries:
        raise ValueError(
            "o PDF não contém texto, tabelas ou imagens (use PDF > Otimizar > OCR PDF antes, se for digitalizado)"
        )

    body_size = max(1, sizes.most_common(1)[0][0]) if sizes else 12
    items: list[tuple[str, object]] = []
    # Merge same-row inline fill-in-the-blank fragments (e.g. "CPF: ____" + "Data nasc.: ____")
    merged_entries: list[tuple[float, float, str, object]] = []
    for entry in flat_entries:
        y, _x, kind, payload = entry
        if (
            kind == "text"
            and merged_entries
            and merged_entries[-1][2] == "text"
            and abs(y - merged_entries[-1][0]) <= 3.0
        ):
            prev_y, prev_x, _pk, (prev_lines, prev_blanks) = merged_entries[-1]
            cur_lines, _cur_blanks = payload
            merged_entries[-1] = (prev_y, prev_x, "text", (prev_lines + cur_lines, prev_blanks))
        else:
            merged_entries.append(entry)

    for _y, _x, kind, payload in merged_entries:
        if kind == "text":
            lines, blanks = payload
            md_piece = _markdown_block(lines, body_size, blanks=blanks)
            # Group consecutive bullet blocks into a single Markdown list
            if md_piece.startswith("- ") and items and items[-1][0] == "md" and str(items[-1][1]).startswith("- "):
                items[-1] = ("md", f"{items[-1][1]}\n{md_piece}")
            else:
                items.append(("md", md_piece))
        else:
            items.append((kind, payload))
    return _write_markdown_document(name, items)


def _docx_paragraph_images(container_p, document_part) -> list[Image.Image]:
    from docx.oxml.ns import qn

    images: list[Image.Image] = []
    rids: list[str] = []
    for blip in container_p.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed")) or blip.get(qn("r:link"))
        if rid:
            rids.append(rid)
    for imagedata in container_p.iter("{urn:schemas-microsoft-com:vml}imagedata"):
        rid = imagedata.get(qn("r:id"))
        if rid:
            rids.append(rid)
    for rid in rids:
        part = document_part.related_parts.get(rid)
        if part is None:
            continue
        try:
            with Image.open(io.BytesIO(part.blob)) as img:
                images.append(img.convert("RGBA" if "A" in img.getbands() else "RGB"))
        except OSError:
            continue
    return images


def _format_docx_run(text: str, bold: bool, italic: bool) -> str:
    if not text or not text.strip():
        return text
    lead_len = len(text) - len(text.lstrip())
    trail_len = len(text) - len(text.rstrip())
    core = text[lead_len : len(text) - trail_len if trail_len else None]
    marker = "***" if bold and italic else ("**" if bold else ("*" if italic else ""))
    return f"{text[:lead_len]}{marker}{core}{marker}{text[len(text) - trail_len:] if trail_len else ''}"


def _docx_paragraph_inline_md(paragraph) -> str:
    from docx.oxml.ns import qn
    from docx.text.run import Run

    parts: list[str] = []
    for child in paragraph._p:
        tag = child.tag
        if tag == qn("w:r"):
            run = Run(child, paragraph)
            parts.append(_format_docx_run(run.text, bool(run.bold), bool(run.italic)))
        elif tag == qn("w:hyperlink"):
            link_text = "".join(Run(r_el, paragraph).text for r_el in child.findall(qn("w:r")))
            rid = child.get(qn("r:id"))
            rel = paragraph.part.rels.get(rid) if rid else None
            url = getattr(rel, "target_ref", "") if rel else ""
            if link_text.strip() and url:
                parts.append(f"[{link_text.strip()}]({url})")
            elif link_text:
                parts.append(link_text)
    return "".join(parts).strip()


def _docx_heading_level(style_name: str) -> int:
    lowered = style_name.strip().casefold()
    if lowered == "title" or lowered == "título":
        return 1
    if lowered == "subtitle" or lowered == "subtítulo":
        return 2
    for prefix in ("heading ", "título "):
        if lowered.startswith(prefix):
            suffix = lowered[len(prefix):].strip().split()[0]
            if suffix.isdigit():
                return max(1, min(6, int(suffix)))
    return 0


def word_to_markdown(source: Path, name: str) -> Path:
    """Convert a Word (.docx) document (headings, lists, formatting, tables and images) to Markdown."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.table import Table

    if source.suffix.lower() != ".docx":
        raise ValueError("somente arquivos .docx são suportados (salve o .doc como .docx)")

    document = Document(source)
    items: list[tuple[str, object]] = []

    for element in document.iter_inner_content():
        if isinstance(element, Table):
            rows: list[list[str]] = []
            table_images: list[Image.Image] = []
            for row in element.rows:
                seen_cells: set = set()
                cells: list[str] = []
                for cell in row.cells:
                    if cell._tc in seen_cells:
                        cells.append("")
                    else:
                        seen_cells.add(cell._tc)
                        cells.append(cell.text)
                        table_images.extend(_docx_paragraph_images(cell._tc, document.part))
                rows.append(cells)
            table_md = _markdown_table(rows)
            if table_md:
                items.append(("md", table_md))
            for img in table_images:
                items.append(("img", img))
        else:
            style_name = element.style.name if element.style else ""
            text_md = _docx_paragraph_inline_md(element)
            if text_md:
                level = _docx_heading_level(style_name)
                is_list = (
                    "list" in style_name.casefold()
                    or "lista" in style_name.casefold()
                    or (element._p.pPr is not None and element._p.pPr.find(qn("w:numPr")) is not None)
                )
                if level:
                    plain = " ".join(element.text.split())
                    items.append(("md", f"{'#' * level} {plain}"))
                elif is_list:
                    prefix = "1. " if "number" in style_name.casefold() or "numer" in style_name.casefold() else "- "
                    items.append(("md", f"{prefix}{text_md}"))
                else:
                    items.append(("md", text_md))
            for img in _docx_paragraph_images(element._p, document.part):
                items.append(("img", img))

    if not items:
        raise ValueError("o documento Word não contém texto, tabelas ou imagens")
    return _write_markdown_document(name, items)


def _markdown_block(lines: list[dict], body_size: int, blanks: list[dict] | None = None) -> str:
    if blanks:
        text = " ".join(_inject_md_blanks(line, blanks) for line in lines)
    else:
        text = " ".join("".join(span["text"] for span in line["spans"]).strip() for line in lines)
    spans = [span for line in lines for span in line["spans"] if span["text"].strip()]
    ratio = max(span["size"] for span in spans) / body_size
    if ratio >= 1.6:
        return f"# {text}"
    if ratio >= 1.3:
        return f"## {text}"
    if ratio >= 1.12:
        return f"### {text}"
    if text.startswith(BULLETS):
        items: list[str] = []
        for line_text in _line_texts(lines):
            if line_text.startswith(BULLETS):
                items.append(line_text[1:].strip())
            elif items:
                items[-1] += " " + line_text  # wrapped line of the previous item
        return "\n".join(f"- {item}" for item in items)
    if all(span["flags"] & 16 for span in spans):  # bold
        return f"**{text}**"
    return text


def _line_texts(lines: list[dict]) -> list[str]:
    return ["".join(span["text"] for span in line["spans"]).strip() for line in lines]


def _read_text_file(source: Path) -> str:
    raw = source.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


_HTML_BASE_STYLE = "<style>body{font-family:sans-serif;font-size:10.5pt;line-height:1.45;color:#111;}</style>"
_HTML_SAFE_USER_CSS = (
    "img, svg { max-width: 100%; height: auto; }\n"
    "table { max-width: 100%; border-collapse: collapse; }\n"
    "th, td { word-wrap: break-word; vertical-align: top; }\n"
    "pre, code { white-space: pre-wrap; word-wrap: break-word; }\n"
)
_DIFF_PRINT_USER_CSS = (
    "body { font-family: sans-serif; font-size: 9pt; color: #111; }\n"
    "table.diff { width: 100%; border-collapse: collapse; font-family: monospace; font-size: 7.4pt; border: 1px solid #bbb; }\n"
    "table.diff th, table.diff td { padding: 2pt 4pt; border: 1px solid #e2e2e2; vertical-align: top; white-space: pre-wrap; word-wrap: break-word; }\n"
    ".diff_header { background-color: #e5e7eb; font-weight: bold; text-align: center; }\n"
    "td.diff_header { text-align: right; color: #555; font-weight: normal; }\n"
    ".diff_add { background-color: #bbf7d0; }\n"
    ".diff_chg { background-color: #fef08a; }\n"
    ".diff_sub { background-color: #fecaca; }\n"
)
_DIFF_LEGEND_HTML = (
    '<table class="diff" style="width:100%;margin-top:10pt;border-collapse:collapse;">'
    '<tr><td style="padding:4pt 6pt;">'
    '<b>Legenda:</b> <span class="diff_add"> Adicionado </span> '
    '<span class="diff_chg"> Alterado </span> '
    '<span class="diff_sub"> Removido </span>'
    "</td></tr></table></body>"
)


_HTML_ROW_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", flags=re.I | re.S)
_HTML_CELL_RE = re.compile(r"<t[dh]\b", flags=re.I)
_SCRIPT_TAG_RE = re.compile(r"<(script|noscript)\b[^>]*>.*?</\1>", flags=re.I | re.S)
_NOWRAP_ATTR_RE = re.compile(r"\snowrap(?:\s*=\s*(['\"]).*?\1|\s*=\s*\S+)?", flags=re.I)
_COLGROUP_TAG_RE = re.compile(r"<colgroup>.*?</colgroup>", flags=re.I | re.S)


def _has_wide_table(html_text: str) -> bool:
    for row in _HTML_ROW_RE.findall(html_text):
        if len(_HTML_CELL_RE.findall(row)) >= 7:
            return True
    return False


_DIFF_NEXT_RE = re.compile(r'<t[hd]\b[^>]*class="diff_next"[^>]*>.*?</t[hd]>', flags=re.I | re.S)
_TBODY_RE = re.compile(r"<tbody>.*?</tbody>", flags=re.S)
_DIFF_HEADER_TH_RE = re.compile(r'<th\b[^>]*colspan="2"[^>]*class="diff_header"', flags=re.I)
_DIFF_HEADER_TD_RE = re.compile(r'<td\b[^>]*class="diff_header"', flags=re.I)
_PLAIN_TD_RE = re.compile(r"<td(?=\s*>)", flags=re.I)
_DIFF_LEGEND_RE = re.compile(r'<table\b[^>]*summary="Legends"[^>]*>.*?</table>\s*</body>', flags=re.I | re.S)
_HEAD_OPEN_RE = re.compile(r"(<head\b[^>]*>)", flags=re.I)
_PAGE_LANDSCAPE_RE = re.compile(r"@page\b[^}]*\blandscape\b", flags=re.I)
_MULTI_BLANK_LINE_RE = re.compile(r"\n{3,}")
_MD_TABLE_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
_IMG_SRC_ATTR_RE = re.compile(r'src="([^"]+)"')


def _prepare_html_for_pdf(html_text: str) -> tuple[str, str, bool]:
    cleaned = _SCRIPT_TAG_RE.sub("", html_text)
    cleaned = _NOWRAP_ATTR_RE.sub("", cleaned)

    is_diff = ('class="diff"' in cleaned or "table.diff" in cleaned) and "diff_header" in cleaned
    if is_diff:
        cleaned = _COLGROUP_TAG_RE.sub("", cleaned)
        cleaned = _DIFF_NEXT_RE.sub("", cleaned)
        cleaned = _TBODY_RE.sub(lambda m: m.group(0).replace("&nbsp;", " "), cleaned)
        cleaned = _DIFF_HEADER_TH_RE.sub('<th colspan="2" class="diff_header" width="50%"', cleaned)
        cleaned = _DIFF_HEADER_TD_RE.sub(lambda m: f'{m.group(0)} width="28"', cleaned)
        cleaned = _PLAIN_TD_RE.sub('<td width="46%"', cleaned)
        cleaned = _DIFF_LEGEND_RE.sub(_DIFF_LEGEND_HTML, cleaned)
        return cleaned, _DIFF_PRINT_USER_CSS, True

    if _HEAD_OPEN_RE.search(cleaned):
        cleaned = _HEAD_OPEN_RE.sub(rf"\1{_HTML_BASE_STYLE}", cleaned, count=1)
    else:
        cleaned = _HTML_BASE_STYLE + cleaned

    landscape = bool(_PAGE_LANDSCAPE_RE.search(cleaned)) or _has_wide_table(cleaned)
    return cleaned, _HTML_SAFE_USER_CSS, landscape


_CHROMIUM_OFFLINE_CSP = (
    "<meta http-equiv=\"Content-Security-Policy\" "
    "content=\"default-src 'none'; img-src data: file:; style-src 'unsafe-inline' data: file:; font-src data: file:;\">"
)


def _find_chromium_executable() -> Path | None:
    """Locate a locally installed Chromium-based browser (Edge or Chrome) for offline print-to-PDF."""
    for name in ("msedge", "chrome", "chromium", "brave"):
        found = shutil.which(name)
        if found:
            return Path(found)

    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pfx86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        Path(pfx86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pfx86) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(pf) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _inject_offline_csp(html_text: str) -> str:
    cleaned = _SCRIPT_TAG_RE.sub("", html_text)
    if re.search(r"http-equiv\s*=\s*['\"]Content-Security-Policy['\"]", cleaned, re.IGNORECASE):
        return cleaned
    if _HEAD_OPEN_RE.search(cleaned):
        return _HEAD_OPEN_RE.sub(rf"\1{_CHROMIUM_OFFLINE_CSP}", cleaned, count=1)
    return f"<!doctype html><html><head><meta charset=\"utf-8\">{_CHROMIUM_OFFLINE_CSP}</head><body>{cleaned}</body></html>"


def _html_to_pdf_via_chromium(html_text: str, *, timeout: int = 30) -> bytes | None:
    """Render HTML to PDF bytes using local headless Edge/Chrome strictly offline.

    Returns ``None`` if no Chromium browser is available or if rendering fails/times out,
    so callers can fall back cleanly to ``_html_string_to_pdf_bytes``.
    """
    exe = _find_chromium_executable()
    if exe is None:
        return None

    safe_html = _inject_offline_csp(html_text)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    with tempfile.TemporaryDirectory(prefix="easyfiles_chromium_pdf_") as temp:
        td = Path(temp)
        html_path = td / "document.html"
        pdf_path = td / "output.pdf"
        profile_dir = td / "profile"
        html_path.write_text(safe_html, encoding="utf-8")

        cmd = [
            str(exe),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-sync",
            "--disable-extensions",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile_dir}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=creationflags,
            )
            if res.returncode == 0 and pdf_path.is_file() and pdf_path.stat().st_size > 0:
                return pdf_path.read_bytes()
        except (OSError, subprocess.SubprocessError):
            return None
    return None


def _html_string_to_pdf_bytes(html_text: str, archive_dir: Path | None = None) -> bytes:
    import pymupdf

    cleaned_html, user_css, landscape = _prepare_html_for_pdf(html_text)
    archive = pymupdf.Archive(str(archive_dir)) if archive_dir is not None else None
    story = pymupdf.Story(html=cleaned_html, archive=archive, user_css=user_css)
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    page = pymupdf.paper_rect("a4-l" if landscape else "a4")
    margin = 28 if landscape else 36
    content = page + (margin, margin, -margin, -margin)
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()


def html_to_pdf(source: Path, name: str) -> Path:
    """Render a local HTML file (simple HTML and CSS; pictures and styles next to it are used)."""
    name = with_extension(name, ".pdf")
    pdf_bytes = _html_string_to_pdf_bytes(_read_text_file(source), archive_dir=source.parent)
    with output_file(name) as (output, file):
        file.write(pdf_bytes)
    return output


_WS_RUN_RE = re.compile(r"\s+")
_HTTP_SCHEME_RE = re.compile(r"^https?://", re.IGNORECASE)
_CSS_TEXT_ALIGN_RE = re.compile(r"text-align\s*:\s*(left|center|right|justify)", re.IGNORECASE)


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


def _apply_docx_table_borders(
    table,
    border_color: str = "CBD5E1",
    header_fill: str | None = "EEF2F6",
) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl_pr = table._tbl.tblPr
    existing = tbl_pr.find(qn("w:tblBorders"))
    if existing is not None:
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), border_color)
        borders.append(el)
    tbl_pr.append(borders)
    if header_fill and table.rows:
        for cell in table.rows[0].cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            old_shd = tc_pr.find(qn("w:shd"))
            if old_shd is not None:
                tc_pr.remove(old_shd)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), header_fill)
            tc_pr.append(shd)


def _html_align_attr(attrs: dict[str, str | None]):
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    raw = ""
    style = attrs.get("style") or ""
    m = _CSS_TEXT_ALIGN_RE.search(style)
    if m:
        raw = m.group(1).lower()
    elif attrs.get("align"):
        raw = str(attrs["align"]).strip().lower()
    return {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
    }.get(raw)


class _HtmlToWordParser:
    """Lightweight HTML -> python-docx converter using the stdlib HTMLParser."""

    _SKIP_TAGS = frozenset({"script", "style", "head", "meta", "title", "noscript", "svg", "link"})
    _BLOCK_TAGS = frozenset({"p", "div", "section", "article", "header", "footer", "main", "blockquote", "pre"})
    _HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})

    def __init__(self, document, base_dir: Path) -> None:
        from html.parser import HTMLParser

        self.document = document
        self.base_dir = base_dir
        self._skip_depth = 0
        self._paragraph = None
        self._pending_align = None
        self._list_stack: list[str] = []
        self._in_pre = False
        self._in_blockquote = False
        self._bold = 0
        self._italic = 0
        self._underline = 0
        self._code = 0
        self._in_table = 0
        self._table_rows: list[list[tuple[bool, list[tuple[str, int, int, int, int]]]]] = []
        self._current_row: list[tuple[bool, list[tuple[str, int, int, int, int]]]] | None = None
        self._cell_is_header = False
        self._cell_runs: list[tuple[str, int, int, int, int]] | None = None

        outer = self

        class _Impl(HTMLParser):
            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                outer._on_start(tag.lower(), dict(attrs))

            def handle_endtag(self, tag: str) -> None:
                outer._on_end(tag.lower())

            def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                t = tag.lower()
                outer._on_start(t, dict(attrs))
                if t not in ("br", "hr", "img"):
                    outer._on_end(t)

            def handle_data(self, data: str) -> None:
                outer._on_data(data)

        self._parser = _Impl(convert_charrefs=True)

    def feed(self, raw_html: str) -> None:
        self._parser.feed(raw_html)
        self._parser.close()
        self._flush_table()

    def _finish_paragraph(self) -> None:
        self._paragraph = None
        self._pending_align = None

    def _ensure_paragraph(self, style: str | None = None):
        if self._paragraph is None:
            self._paragraph = self.document.add_paragraph(style=style) if style else self.document.add_paragraph()
            if self._pending_align is not None:
                self._paragraph.alignment = self._pending_align
            if self._in_blockquote:
                from docx.shared import Inches

                self._paragraph.paragraph_format.left_indent = Inches(0.35)
                _set_paragraph_border(self._paragraph, side="left", color_hex="94A3B8", sz=12, space=6)
        return self._paragraph

    def _flush_table(self) -> None:
        if not self._table_rows:
            return
        rows = self._table_rows
        self._table_rows = []
        cols = max((len(r) for r in rows), default=0)
        if not cols:
            return
        table = self.document.add_table(rows=len(rows), cols=cols)
        for r_idx, row in enumerate(rows):
            for c_idx in range(cols):
                cell = table.cell(r_idx, c_idx)
                is_header, runs = row[c_idx] if c_idx < len(row) else (False, [])
                cell.text = ""
                p = cell.paragraphs[0]
                for seg_idx, (txt, b, it, u, cd) in enumerate(runs):
                    if seg_idx == 0:
                        txt = txt.lstrip()
                    if seg_idx == len(runs) - 1:
                        txt = txt.rstrip()
                    if not txt:
                        continue
                    run = p.add_run(txt)
                    if is_header or b:
                        run.bold = True
                    if it:
                        run.italic = True
                    if u:
                        run.underline = True
                    if cd:
                        run.font.name = "Consolas"
        _apply_docx_table_borders(table)

    def _add_image(self, src: str | None, alt: str | None) -> None:
        from docx.shared import Inches

        self._finish_paragraph()
        src_str = (src or "").strip()
        if src_str.startswith("data:image/"):
            try:
                _meta, b64 = src_str.split(",", 1)
                raw = base64.b64decode(b64)
                with Image.open(io.BytesIO(raw)) as img:
                    buf = io.BytesIO()
                    img.convert("RGBA" if "A" in img.mode else "RGB").save(buf, format="PNG")
                    buf.seek(0)
                    self.document.add_picture(buf, width=Inches(5.5))
                return
            except Exception:
                pass
        elif src_str and not _HTTP_SCHEME_RE.match(src_str):
            rel = unquote(src_str.split("?", 1)[0].split("#", 1)[0])
            img_path = (self.base_dir / rel).resolve()
            if img_path.is_file():
                try:
                    self.document.add_picture(str(img_path), width=Inches(5.5))
                    return
                except Exception:
                    pass
        if alt:
            self.document.add_paragraph(alt.strip())

    def _on_start(self, tag: str, attrs: dict[str, str | None]) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if tag == "table":
            if self._in_table == 0:
                self._finish_paragraph()
                self._table_rows = []
            self._in_table += 1
            return
        if self._in_table > 0:
            if tag == "tr":
                self._current_row = []
            elif tag in ("th", "td"):
                self._cell_is_header = tag == "th"
                self._cell_runs = []
            elif tag == "br" and self._cell_runs is not None:
                self._cell_runs.append(("\n", 0, 0, 0, 0))
            elif tag in ("strong", "b"):
                self._bold += 1
            elif tag in ("em", "i"):
                self._italic += 1
            elif tag == "u":
                self._underline += 1
            elif tag == "code":
                self._code += 1
            return
        if tag in self._HEADING_TAGS:
            self._finish_paragraph()
            level = int(tag[1])
            self._paragraph = self.document.add_heading("", level=max(1, min(6, level)))
            align = _html_align_attr(attrs)
            if align is not None:
                self._paragraph.alignment = align
        elif tag in ("ul", "ol"):
            self._finish_paragraph()
            self._list_stack.append("List Number" if tag == "ol" else "List Bullet")
        elif tag == "li":
            self._finish_paragraph()
            style = self._list_stack[-1] if self._list_stack else "List Bullet"
            self._paragraph = self.document.add_paragraph(style=style)
        elif tag == "pre":
            self._finish_paragraph()
            self._in_pre = True
            self._code += 1
            self._paragraph = self.document.add_paragraph()
        elif tag == "blockquote":
            self._finish_paragraph()
            self._in_blockquote = True
            self._pending_align = _html_align_attr(attrs)
        elif tag in self._BLOCK_TAGS:
            self._finish_paragraph()
            self._pending_align = _html_align_attr(attrs)
        elif tag == "br":
            self._ensure_paragraph().add_run().add_break()
        elif tag == "hr":
            self._finish_paragraph()
            hr_p = self.document.add_paragraph()
            _set_paragraph_border(hr_p, side="bottom", color_hex="9CA3AF", sz=6, space=2)
        elif tag == "img":
            self._add_image(attrs.get("src"), attrs.get("alt"))
        elif tag in ("strong", "b"):
            self._bold += 1
        elif tag in ("em", "i"):
            self._italic += 1
        elif tag == "u":
            self._underline += 1
        elif tag == "code":
            self._code += 1

    def _on_end(self, tag: str) -> None:
        if tag in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if tag == "table" and self._in_table > 0:
            self._in_table -= 1
            if self._in_table == 0:
                self._flush_table()
            return
        if self._in_table > 0:
            if tag in ("th", "td") and self._current_row is not None and self._cell_runs is not None:
                self._current_row.append((self._cell_is_header, self._cell_runs))
                self._cell_runs = None
            elif tag == "tr" and self._current_row is not None:
                if any("".join(t for t, *_ in runs).strip() for _hdr, runs in self._current_row):
                    self._table_rows.append(self._current_row)
                self._current_row = None
            elif tag in ("strong", "b"):
                self._bold = max(0, self._bold - 1)
            elif tag in ("em", "i"):
                self._italic = max(0, self._italic - 1)
            elif tag == "u":
                self._underline = max(0, self._underline - 1)
            elif tag == "code":
                self._code = max(0, self._code - 1)
            return
        if tag in self._HEADING_TAGS or tag == "li":
            self._finish_paragraph()
        elif tag in ("ul", "ol") and self._list_stack:
            self._list_stack.pop()
            self._finish_paragraph()
        elif tag == "pre":
            self._in_pre = False
            self._code = max(0, self._code - 1)
            self._finish_paragraph()
        elif tag == "blockquote":
            self._in_blockquote = False
            self._finish_paragraph()
        elif tag in self._BLOCK_TAGS:
            self._finish_paragraph()
        elif tag in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
        elif tag in ("em", "i"):
            self._italic = max(0, self._italic - 1)
        elif tag == "u":
            self._underline = max(0, self._underline - 1)
        elif tag == "code":
            self._code = max(0, self._code - 1)

    def _on_data(self, data: str) -> None:
        if self._skip_depth > 0 or not data:
            return
        if self._in_table > 0:
            if self._cell_runs is not None:
                collapsed = _WS_RUN_RE.sub(" ", data)
                if collapsed:
                    self._cell_runs.append((collapsed, self._bold, self._italic, self._underline, self._code))
            return
        if self._in_pre:
            text = data
        else:
            text = _WS_RUN_RE.sub(" ", data)
            if not text.strip() and self._paragraph is None:
                return
        p = self._ensure_paragraph()
        if not self._in_pre and not p.text and text.startswith(" "):
            text = text.lstrip(" ")
        if not text:
            return
        run = p.add_run(text)
        if self._bold:
            run.bold = True
        if self._italic:
            run.italic = True
        if self._underline:
            run.underline = True
        if self._code:
            run.font.name = "Consolas"


def html_to_word(source: Path, name: str) -> Path:
    """Convert a local HTML file (headings, formatting, lists, tables, images) to .docx."""
    from docx import Document

    raw_html = _read_text_file(source)
    if not raw_html.strip():
        raise ValueError("o arquivo HTML está vazio")
    document = Document()
    _HtmlToWordParser(document, source.parent).feed(raw_html)
    if not document.paragraphs and not document.tables:
        document.add_paragraph("")
    out_name = with_extension(name, ".docx")
    with output_file(out_name) as (output, file):
        document.save(file)
    return output


def html_to_powerpoint(source: Path, name: str) -> Path:
    """Render a local HTML file into a PowerPoint (.pptx), one slide per rendered page."""
    import pymupdf

    raw_html = _read_text_file(source)
    if not raw_html.strip():
        raise ValueError("o arquivo HTML está vazio")
    pdf_bytes = _html_string_to_pdf_bytes(raw_html, archive_dir=source.parent)
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        return _pdf_document_to_pptx(document, name, "não foi possível renderizar o arquivo HTML")


def txt_to_pdf(source: Path, name: str) -> Path:
    """Render a plain-text (.txt) file as a clean paginated A4 PDF."""
    text = _read_text_file(source)
    if not text.strip():
        raise ValueError("o arquivo de texto está vazio")
    paragraphs = [
        "<p>" + html_lib.escape(block).replace("\n", "<br>") + "</p>"
        for block in re.split(r"\r?\n\s*\r?\n", text.strip())
    ]
    doc_html = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "body{font-family:sans-serif;font-size:11pt;line-height:1.5;color:#111;}"
        "p{margin:0 0 8pt 0;white-space:pre-wrap;}"
        "</style></head><body>" + "".join(paragraphs) + "</body></html>"
    )
    name = with_extension(name, ".pdf")
    pdf_bytes = _html_string_to_pdf_bytes(doc_html)
    with output_file(name) as (output, file):
        file.write(pdf_bytes)
    return output


_TXT_PARAGRAPH_SPLIT_RE = re.compile(r"\r?\n\s*\r?\n")


def txt_to_word(source: Path, name: str) -> Path:
    """Convert a plain-text (.txt) file into a Word (.docx) document."""
    from docx import Document

    text = _read_text_file(source)
    if not text.strip():
        raise ValueError("o arquivo de texto está vazio")
    document = Document()
    for block in _TXT_PARAGRAPH_SPLIT_RE.split(text.strip()):
        document.add_paragraph(block.strip())
    name = with_extension(name, ".docx")
    with output_file(name) as (output, file):
        document.save(file)
    return output


_TXT_BULLET_LINE_RE = re.compile(r"^[•▪●◦·]\s+(.*)$")
_TXT_UNDERLINE_H1_RE = re.compile(r"^={3,}\s*$")
_TXT_UNDERLINE_H2_RE = re.compile(r"^-{3,}\s*$")


def txt_to_markdown(source: Path, name: str) -> Path:
    """Convert a plain-text (.txt) file into Markdown (.md), preserving paragraphs and lists."""
    text = _read_text_file(source)
    if not text.strip():
        raise ValueError("o arquivo de texto está vazio")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out_lines: list[str] = []
    i = 0
    while i < len(lines):
        cur = lines[i]
        stripped = cur.strip()
        if i + 1 < len(lines) and stripped:
            nxt = lines[i + 1].strip()
            if _TXT_UNDERLINE_H1_RE.match(nxt):
                out_lines.append(f"# {stripped}")
                i += 2
                continue
            if _TXT_UNDERLINE_H2_RE.match(nxt):
                out_lines.append(f"## {stripped}")
                i += 2
                continue
        bullet_m = _TXT_BULLET_LINE_RE.match(stripped)
        if bullet_m:
            out_lines.append(f"- {bullet_m.group(1)}")
        else:
            out_lines.append(cur.rstrip())
        i += 1
    md_text = _MULTI_BLANK_LINE_RE.sub("\n\n", "\n".join(out_lines)).strip() + "\n"
    out_name = with_extension(name, ".md")
    with output_file(out_name) as (output, file):
        file.write(md_text.encode("utf-8"))
    return output


_MD_INLINE_TOKEN_RE = re.compile(
    r"(\*\*\*[^*]+?\*\*\*|\*\*[^*]+?\*\*|\*[^*]+?\*|`[^`]+?`|\[[^\]]+?\]\([^)]+?\))"
)
_MD_IMAGE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_MD_BULLET_RE = re.compile(r"^[-*+]\s+(.+)$")
_MD_NUMBER_RE = re.compile(r"^\d+[.)]\s+(.+)$")
_MD_HR_RE = re.compile(r"^(?:-\s*){3,}$|^(?:\*\s*){3,}$|^(?:_\s*){3,}$")
_MD_QUOTE_RE = re.compile(r"^>\s?(.*)$")
_MD_TABLE_SEP_RE = re.compile(r"^\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?$|^\|(?:\s*:?-{3,}:?\s*\|)+$")


def _split_md_table_row(line: str, *, unescape_pipes: bool = True) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    if unescape_pipes:
        return [cell.replace(r"\|", "|").strip() for cell in _MD_TABLE_CELL_SPLIT_RE.split(stripped)]
    return [cell.strip() for cell in _MD_TABLE_CELL_SPLIT_RE.split(stripped)]


def _parse_markdown_blocks(md_text: str) -> list[tuple]:
    lines = md_text.splitlines()
    blocks: list[tuple] = []
    idx = 0
    total = len(lines)

    while idx < total:
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            idx += 1
            continue

        if stripped.startswith("```"):
            code_lines: list[str] = []
            idx += 1
            while idx < total and not lines[idx].strip().startswith("```"):
                code_lines.append(lines[idx])
                idx += 1
            if idx < total:
                idx += 1
            blocks.append(("code", "\n".join(code_lines)))
            continue

        heading_match = _MD_HEADING_RE.match(stripped)
        if heading_match:
            blocks.append(("heading", len(heading_match.group(1)), heading_match.group(2)))
            idx += 1
            continue

        img_match = _MD_IMAGE_RE.match(stripped)
        if img_match:
            blocks.append(("image", img_match.group(1), img_match.group(2).strip("<>")))
            idx += 1
            continue

        if "|" in stripped and idx + 1 < total and _MD_TABLE_SEP_RE.match(lines[idx + 1].strip()):
            rows = [_split_md_table_row(stripped)]
            idx += 2
            while idx < total and "|" in lines[idx] and lines[idx].strip():
                rows.append(_split_md_table_row(lines[idx]))
                idx += 1
            blocks.append(("table", rows))
            continue

        if _MD_BULLET_RE.match(stripped):
            items: list[str] = []
            while idx < total and (bullet_m := _MD_BULLET_RE.match(lines[idx].strip())):
                items.append(bullet_m.group(1))
                idx += 1
            blocks.append(("list", False, items))
            continue

        if _MD_HR_RE.match(stripped):
            blocks.append(("hr",))
            idx += 1
            continue

        if _MD_QUOTE_RE.match(stripped):
            quote_lines: list[str] = []
            while idx < total and (q_m := _MD_QUOTE_RE.match(lines[idx].strip())):
                quote_lines.append(q_m.group(1))
                idx += 1
            blocks.append(("blockquote", " ".join(part for part in quote_lines if part).strip()))
            continue

        if _MD_NUMBER_RE.match(stripped):
            items = []
            while idx < total and (num_m := _MD_NUMBER_RE.match(lines[idx].strip())):
                items.append(num_m.group(1))
                idx += 1
            blocks.append(("list", True, items))
            continue

        para_lines: list[str] = []
        while idx < total:
            cur = lines[idx].strip()
            if (
                not cur
                or cur.startswith("```")
                or _MD_HEADING_RE.match(cur)
                or _MD_IMAGE_RE.match(cur)
                or _MD_HR_RE.match(cur)
                or _MD_QUOTE_RE.match(cur)
                or _MD_BULLET_RE.match(cur)
                or _MD_NUMBER_RE.match(cur)
                or ("|" in cur and idx + 1 < total and _MD_TABLE_SEP_RE.match(lines[idx + 1].strip()))
            ):
                break
            para_lines.append(cur)
            idx += 1
        blocks.append(("paragraph", " ".join(para_lines)))

    return blocks


def _md_inline_to_html(text: str) -> str:
    out: list[str] = []
    pos = 0
    for match in _MD_INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            out.append(html_lib.escape(text[pos:match.start()]))
        tok = match.group(0)
        if tok.startswith("***") and tok.endswith("***"):
            out.append(f"<strong><em>{html_lib.escape(tok[3:-3])}</em></strong>")
        elif tok.startswith("**") and tok.endswith("**"):
            out.append(f"<strong>{html_lib.escape(tok[2:-2])}</strong>")
        elif tok.startswith("*") and tok.endswith("*"):
            out.append(f"<em>{html_lib.escape(tok[1:-1])}</em>")
        elif tok.startswith("`") and tok.endswith("`"):
            out.append(f"<code>{html_lib.escape(tok[1:-1])}</code>")
        else:
            label, url = tok[1:-1].split("](", 1)
            out.append(f'<a href="{html_lib.escape(url)}">{html_lib.escape(label)}</a>')
        pos = match.end()
    if pos < len(text):
        out.append(html_lib.escape(text[pos:]))
    return "".join(out)


def _markdown_to_html_string(md_text: str, title: str = "Documento") -> str:
    parts: list[str] = []
    for block in _parse_markdown_blocks(md_text):
        kind = block[0]
        if kind == "heading":
            _k, level, text = block
            parts.append(f"<h{level}>{_md_inline_to_html(text)}</h{level}>")
        elif kind == "paragraph":
            parts.append(f"<p>{_md_inline_to_html(block[1])}</p>")
        elif kind == "hr":
            parts.append("<hr>")
        elif kind == "blockquote":
            parts.append(f"<blockquote>{_md_inline_to_html(block[1])}</blockquote>")
        elif kind == "code":
            parts.append(f"<pre><code>{html_lib.escape(block[1])}</code></pre>")
        elif kind == "image":
            _k, alt, src = block
            parts.append(f'<p><img src="{html_lib.escape(unquote(src))}" alt="{html_lib.escape(alt)}" style="max-width:100%;"></p>')
        elif kind == "list":
            _k, ordered, items = block
            tag = "ol" if ordered else "ul"
            lis = "".join(f"<li>{_md_inline_to_html(item)}</li>" for item in items)
            parts.append(f"<{tag}>{lis}</{tag}>")
        elif kind == "table":
            rows = block[1]
            if rows:
                ths = "".join(f"<th>{_md_inline_to_html(c)}</th>" for c in rows[0])
                trs = "".join(
                    "<tr>" + "".join(f"<td>{_md_inline_to_html(c)}</td>" for c in row) + "</tr>"
                    for row in rows[1:]
                )
                parts.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")

    return (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>{html_lib.escape(title)}</title><style>"
        "body{font-family:sans-serif;font-size:11pt;line-height:1.5;color:#111;max-width:860px;margin:24px auto;padding:0 16px;}"
        "h1,h2,h3,h4{margin:12pt 0 6pt 0;}"
        "p{margin:0 0 8pt 0;}"
        "hr{border:none;border-top:1px solid #cbd5e1;margin:12pt 0;}"
        "blockquote{margin:8pt 0;padding:4pt 10pt;border-left:3px solid #94a3b8;color:#475569;}"
        "table{border-collapse:collapse;width:100%;margin:10pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f3f5;}"
        "pre{background:#f4f4f6;padding:8px 10px;border-radius:4px;white-space:pre-wrap;font-size:9.5pt;}"
        "code{font-family:monospace;}"
        "</style></head><body>" + "\n".join(parts) + "</body></html>"
    )


def markdown_to_html(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file into a standalone styled HTML page."""
    md_text = _read_text_file(source)
    if not md_text.strip():
        raise ValueError("o arquivo Markdown está vazio")
    html_text = _markdown_to_html_string(md_text, title=source.stem)
    name = with_extension(name, ".html")
    with output_file(name) as (output, file):
        file.write(html_text.encode("utf-8"))
    return output


def _inline_local_images(html_text: str, base_dir: Path) -> str:
    root = base_dir.resolve()
    mimes = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".svg": "image/svg+xml",
    }

    def replace_src(match: re.Match[str]) -> str:
        raw_src = html_lib.unescape(match.group(1))
        if raw_src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        candidate = (root / unquote(raw_src)).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return match.group(0)
        if not candidate.is_file():
            return match.group(0)
        mime = mimes.get(candidate.suffix.lower())
        if not mime:
            return match.group(0)
        encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
        return f'src="data:{mime};base64,{encoded}"'

    return _IMG_SRC_ATTR_RE.sub(replace_src, html_text)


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


def markdown_to_pdf(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file (including tables and local images) to PDF."""
    md_text = _read_text_file(source)
    if not md_text.strip():
        raise ValueError("o arquivo Markdown está vazio")
    html_text = _markdown_to_html_string(md_text, title=source.stem)
    name = with_extension(name, ".pdf")
    pdf_bytes = _html_string_to_pdf_bytes(html_text, archive_dir=source.parent)
    with output_file(name) as (output, file):
        file.write(pdf_bytes)
    return output


def _append_md_inline_runs(paragraph, text: str) -> None:
    pos = 0
    for match in _MD_INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos:match.start()])
        tok = match.group(0)
        if tok.startswith("***") and tok.endswith("***"):
            run = paragraph.add_run(tok[3:-3])
            run.bold = True
            run.italic = True
        elif tok.startswith("**") and tok.endswith("**"):
            run = paragraph.add_run(tok[2:-2])
            run.bold = True
        elif tok.startswith("*") and tok.endswith("*"):
            run = paragraph.add_run(tok[1:-1])
            run.italic = True
        elif tok.startswith("`") and tok.endswith("`"):
            run = paragraph.add_run(tok[1:-1])
            run.font.name = "Consolas"
        else:
            label, _url = tok[1:-1].split("](", 1)
            paragraph.add_run(label)
        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def markdown_to_word(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file (headings, formatting, rules, quotes, lists, tables, images) to .docx."""
    from docx import Document
    from docx.shared import Inches

    md_text = _read_text_file(source)
    if not md_text.strip():
        raise ValueError("o arquivo Markdown está vazio")

    document = Document()
    for block in _parse_markdown_blocks(md_text):
        kind = block[0]
        if kind == "heading":
            _k, level, text = block
            document.add_heading(text, level=max(1, min(6, level)))
        elif kind == "paragraph":
            p = document.add_paragraph()
            _append_md_inline_runs(p, block[1])
        elif kind == "hr":
            hr_p = document.add_paragraph()
            _set_paragraph_border(hr_p, side="bottom", color_hex="9CA3AF", sz=6, space=2)
        elif kind == "blockquote":
            qp = document.add_paragraph()
            qp.paragraph_format.left_indent = Inches(0.35)
            _set_paragraph_border(qp, side="left", color_hex="94A3B8", sz=12, space=6)
            _append_md_inline_runs(qp, block[1])
        elif kind == "code":
            p = document.add_paragraph()
            run = p.add_run(block[1])
            run.font.name = "Consolas"
        elif kind == "list":
            _k, ordered, items = block
            style = "List Number" if ordered else "List Bullet"
            for item in items:
                p = document.add_paragraph(style=style)
                _append_md_inline_runs(p, item)
        elif kind == "table":
            rows = block[1]
            if rows:
                cols = max(len(row) for row in rows)
                table = document.add_table(rows=len(rows), cols=cols)
                for r_idx, row in enumerate(rows):
                    for c_idx in range(cols):
                        val = row[c_idx].replace("<br>", "\n") if c_idx < len(row) else ""
                        cell = table.cell(r_idx, c_idx)
                        cell.text = ""
                        cp = cell.paragraphs[0]
                        _append_md_inline_runs(cp, val)
                        if r_idx == 0:
                            for r in cp.runs:
                                r.bold = True
                _apply_docx_table_borders(table)
        elif kind == "image":
            _k, alt, src = block
            img_path = (source.parent / unquote(src)).resolve()
            if img_path.is_file():
                document.add_picture(str(img_path), width=Inches(5.5))
            elif alt:
                document.add_paragraph(alt)

    name = with_extension(name, ".docx")
    with output_file(name) as (output, file):
        document.save(file)
    return output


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


def _read_excel_sheets(source: Path) -> list[tuple[str, list[list[object]]]]:
    from openpyxl import load_workbook

    if source.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("somente arquivos .xlsx são suportados (salve o .xls como .xlsx)")

    workbook = load_workbook(source, data_only=True, read_only=True)
    sheets: list[tuple[str, list[list[object]]]] = []
    try:
        for sheet in workbook.worksheets:
            raw_rows: list[list[object]] = []
            for row in sheet.iter_rows(values_only=True):
                converted = [_excel_cell_value(cell) for cell in row]
                while converted and converted[-1] == "":
                    converted.pop()
                if converted:
                    raw_rows.append(converted)
            if not raw_rows:
                continue
            width = max(len(r) for r in raw_rows)
            normalized = [r + [""] * (width - len(r)) for r in raw_rows]
            sheets.append((sheet.title, normalized))
    finally:
        workbook.close()

    if not sheets:
        raise ValueError("a planilha Excel está vazia")
    return sheets


_CSV_EXT_RE = re.compile(r"\.csv$", flags=re.IGNORECASE)
_SHEET_FILENAME_RE = re.compile(r'[\\/:*?"<>|]+')


def excel_to_csv(source: Path, name: str) -> Path:
    """Convert .xlsx to a .csv file (1 sheet) or a folder of UTF-8 BOM CSV files (multiple sheets)."""
    sheets = _read_excel_sheets(source)
    if len(sheets) == 1:
        _title, rows = sheets[0]
        with output_file(with_extension(name, ".csv")) as (output, file):
            buf = io.StringIO()
            csv.writer(buf).writerows(rows)
            file.write(buf.getvalue().encode("utf-8-sig"))
        return output

    folder_name = _CSV_EXT_RE.sub("", output_name(name)) or output_name(name)
    folder = output_directory(folder_name)
    for index, (title, rows) in enumerate(sheets, start=1):
        safe_title = _SHEET_FILENAME_RE.sub("_", title).strip() or f"planilha_{index}"
        with (folder / f"{index:02}_{safe_title}.csv").open("w", encoding="utf-8-sig", newline="") as file:
            csv.writer(file).writerows(rows)
    return folder


def excel_to_json(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into structured JSON."""
    sheets = _read_excel_sheets(source)
    tables = [(title, rows) for title, rows in sheets]
    return save_tables(tables, output_name(name), "json")


def excel_to_markdown(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into Markdown tables."""
    sheets = _read_excel_sheets(source)
    items: list[tuple[str, object]] = []
    for title, rows in sheets:
        if len(sheets) > 1:
            items.append(("md", f"## {title}"))
        table_md = _markdown_table(rows)
        if table_md:
            items.append(("md", table_md))
    return _write_markdown_document(name, items)


def excel_to_html(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into a styled standalone HTML page."""
    sheets = _read_excel_sheets(source)
    sections: list[str] = []
    for title, rows in sheets:
        heading = f"<h2>{html_lib.escape(title)}</h2>" if len(sheets) > 1 else ""
        ths = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in rows[0])
        trs = "".join(
            "<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in row) + "</tr>"
            for row in rows[1:]
        )
        sections.append(f"{heading}<table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")

    doc_html = (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(source.stem)}</title><style>"
        "body{font-family:sans-serif;font-size:11pt;color:#111;max-width:960px;margin:24px auto;padding:0 16px;}"
        "h2{margin:16pt 0 8pt 0;}"
        "table{border-collapse:collapse;width:100%;margin:8pt 0 16pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f3f5;}"
        "</style></head><body>" + "\n".join(sections) + "</body></html>"
    )
    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(doc_html.encode("utf-8"))
    return output


def excel_to_txt(source: Path, name: str) -> Path:
    """Convert all non-empty sheets of a .xlsx workbook into tab-separated plain text."""
    sheets = _read_excel_sheets(source)
    blocks: list[str] = []
    for title, rows in sheets:
        lines = [f"--- {title} ---"] if len(sheets) > 1 else []
        lines.extend("\t".join(str(cell) for cell in row) for row in rows)
        blocks.append("\n".join(lines))
    out_name = with_extension(name, ".txt")
    with output_file(out_name) as (output, file):
        file.write("\n\n".join(blocks).encode("utf-8"))
    return output


def _read_csv_rows(source: Path) -> list[list[str]]:
    text = _read_text_file(source)
    delimiter = _detect_csv_delimiter(text, source.suffix.lower())
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows:
        raise ValueError("o arquivo CSV está vazio")
    return rows


def _table_rows_to_html(title: str, rows: list[list[object]]) -> str:
    ths = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in rows[0])
    trs = "".join(
        "<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in row) + "</tr>"
        for row in rows[1:]
    )
    return (
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title><style>"
        "body{font-family:sans-serif;font-size:10pt;color:#111;max-width:960px;margin:24px auto;padding:0 16px;}"
        "table{border-collapse:collapse;width:100%;margin:8pt 0 16pt 0;}"
        "th,td{border:1px solid #bbb;padding:5px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f3f5;}"
        f"</style></head><body><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table></body></html>"
    )


def csv_to_excel(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into an .xlsx workbook."""
    rows = _read_csv_rows(source)
    return save_tables([(source.stem or "Planilha", rows)], output_name(name), "xlsx")


def csv_to_json(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into structured JSON."""
    rows = _read_csv_rows(source)
    return save_tables([(source.stem or "Dados", rows)], output_name(name), "json")


def csv_to_markdown(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into a Markdown table."""
    rows = _read_csv_rows(source)
    table_md = _markdown_table(rows)
    return _write_markdown_document(name, [("md", table_md)] if table_md else [])


def csv_to_html(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into a styled standalone HTML table."""
    rows = _read_csv_rows(source)
    doc_html = _table_rows_to_html(source.stem or "Tabela", rows)
    out_name = with_extension(name, ".html")
    with output_file(out_name) as (output, file):
        file.write(doc_html.encode("utf-8"))
    return output


def csv_to_txt(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into tab-separated plain text."""
    rows = _read_csv_rows(source)
    content = "\n".join("\t".join(str(cell) for cell in row) for row in rows)
    out_name = with_extension(name, ".txt")
    with output_file(out_name) as (output, file):
        file.write(content.encode("utf-8"))
    return output


def csv_to_pdf(source: Path, name: str) -> Path:
    """Convert a .csv/.tsv file into a paginated PDF table."""
    rows = _read_csv_rows(source)
    doc_html = _table_rows_to_html(source.stem or "Tabela", rows)
    pdf_bytes = _html_string_to_pdf_bytes(doc_html)
    out_name = with_extension(name, ".pdf")
    with output_file(out_name) as (output, file):
        file.write(pdf_bytes)
    return output


def _json_rows_to_table(title: str, items: list) -> tuple[str, list[list[str]]]:
    if not items:
        return title, [["Valor"]]
    if all(isinstance(x, dict) for x in items):
        headers: list[str] = []
        seen: set[str] = set()
        for row_dict in items:
            for key in row_dict:
                k_str = str(key)
                if k_str not in seen:
                    seen.add(k_str)
                    headers.append(k_str)
        rows = [headers]
        for row_dict in items:
            rows.append([
                json.dumps(row_dict.get(h), ensure_ascii=False)
                if isinstance(row_dict.get(h), (dict, list))
                else ("" if row_dict.get(h) is None else str(row_dict.get(h)))
                for h in headers
            ])
        return title, rows
    if all(isinstance(x, (list, tuple)) for x in items):
        width = max((len(r) for r in items), default=1)
        return title, [
            ["" if i >= len(r) or r[i] is None else str(r[i]) for i in range(width)]
            for r in items
        ]
    return title, [["Valor"], *([[str(x)] for x in items])]


def json_to_excel(source: Path, name: str) -> Path:
    """Convert a .json file (list of objects/rows or dict of lists) into an .xlsx workbook."""
    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc

    tables: list[tuple[str, list[list[str]]]] = []
    if isinstance(data, list):
        tables.append(_json_rows_to_table(source.stem or "Dados", data))
    elif isinstance(data, dict):
        if "tabela" in data and "linhas" in data and isinstance(data["linhas"], list):
            tables.append((str(data["tabela"] or "Dados"), data["linhas"]))
        elif any(isinstance(v, list) for v in data.values()):
            for key, val in data.items():
                if isinstance(val, list):
                    tables.append(_json_rows_to_table(str(key), val))
                else:
                    tables.append((str(key), [["Chave", "Valor"], [str(key), json.dumps(val, ensure_ascii=False) if isinstance(val, dict) else str(val)]]))
        else:
            tables.append(("Dados", [["Chave", "Valor"], *([[str(k), json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else ("" if v is None else str(v))] for k, v in data.items()])]))
    else:
        tables.append(("Dados", [["Valor"], [str(data)]]))

    return save_tables(tables, output_name(name), "xlsx")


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



def _portable_libreoffice_candidates() -> list[Path]:
    """Return local/portable locations where a non-installed LibreOffice soffice.exe can live."""
    candidates: list[Path] = []
    override = os.environ.get("EASYFILES_LIBREOFFICE", "").strip()
    if override:
        custom = Path(override)
        candidates.extend((custom, custom / "program" / "soffice.exe"))

    roots: list[Path] = [Path(__file__).resolve().parent.parent]
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass))
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        roots.append(Path(local_app_data) / "EasyFiles")

    relative_paths = (
        Path("tools") / "libreoffice" / "program" / "soffice.exe",
        Path("tools") / "LibreOfficePortable" / "App" / "libreoffice" / "program" / "soffice.exe",
        Path("libreoffice") / "program" / "soffice.exe",
        Path("LibreOfficePortable") / "App" / "libreoffice" / "program" / "soffice.exe",
    )
    for root in roots:
        for rel in relative_paths:
            candidates.append(root / rel)
    return candidates


def _libreoffice() -> str:
    for candidate in _portable_libreoffice_candidates():
        if candidate.is_file():
            return str(candidate)
    executable = shutil.which("soffice")
    if executable:
        return executable
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        directory = os.environ.get(variable)
        if directory:
            candidate = Path(directory) / "LibreOffice" / "program" / "soffice.exe"
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError(
        "Instale o LibreOffice (ou extraia uma versão portátil em %LOCALAPPDATA%\\EasyFiles\\libreoffice) "
        "para converter documentos do Word, PowerPoint ou Excel em PDF."
    )


def _ms_office_progid(suffix: str) -> str | None:
    ext = suffix.lower()
    if ext in (".doc", ".docx", ".odt", ".rtf"):
        return "Word.Application"
    if ext in (".ppt", ".pptx", ".odp"):
        return "PowerPoint.Application"
    if ext in (".xls", ".xlsx", ".ods"):
        return "Excel.Application"
    return None


_EXTERNAL_WORD_PROGIDS = (
    "Word.Application",
    "KWPS.Application",
    "Wps.Application",
    "ONLYOFFICE.Document",
)
_EXTERNAL_WORD_BINS = (
    "winword",
    "soffice",
    "swriter",
    "DesktopEditors",
    "wps",
    "ksolaunch",
    "TextMaker",
    "abiword",
)
_EXTERNAL_WORD_APP_PATHS = (
    "WINWORD.EXE",
    "soffice.exe",
    "swriter.exe",
    "DesktopEditors.exe",
    "wps.exe",
    "ksolaunch.exe",
    "TextMaker.exe",
    "abiword.exe",
)
_EXTERNAL_WORD_REL_PATHS = (
    "LibreOffice/program/soffice.exe",
    "OpenOffice 4/program/soffice.exe",
    "ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Programs/ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Kingsoft/WPS Office/ksolaunch.exe",
    "SoftMaker FreeOffice 2024/TextMaker.exe",
    "SoftMaker FreeOffice 2021/TextMaker.exe",
    "SoftMaker FreeOffice 2018/TextMaker.exe",
    "SoftMaker Office/TextMaker.exe",
)
_EXTERNAL_PPT_PROGIDS = (
    "PowerPoint.Application",
    "KWPS.Application",
    "Wps.Application",
    "ONLYOFFICE.Document",
)
_EXTERNAL_PPT_BINS = (
    "powerpnt",
    "soffice",
    "simpress",
    "DesktopEditors",
    "wpp",
    "ksolaunch",
    "Presentations",
)
_EXTERNAL_PPT_APP_PATHS = (
    "POWERPNT.EXE",
    "soffice.exe",
    "simpress.exe",
    "DesktopEditors.exe",
    "wpp.exe",
    "ksolaunch.exe",
    "Presentations.exe",
)
_EXTERNAL_PPT_REL_PATHS = (
    "LibreOffice/program/soffice.exe",
    "OpenOffice 4/program/soffice.exe",
    "ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Programs/ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Kingsoft/WPS Office/ksolaunch.exe",
    "SoftMaker FreeOffice 2024/Presentations.exe",
    "SoftMaker FreeOffice 2021/Presentations.exe",
    "SoftMaker FreeOffice 2018/Presentations.exe",
    "SoftMaker Office/Presentations.exe",
)


def _has_app_path(exe_name: str) -> bool:
    if os.name != "nt":
        return False
    import winreg

    subkey = f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\{exe_name}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, subkey):
                return True
        except OSError:
            continue
    return False


_EXTERNAL_MD_BINS = (
    "typora",
    "obsidian",
    "marktext",
    "ghostwriter",
    "zettlr",
    "logseq",
)
_EXTERNAL_MD_APP_PATHS = (
    "Typora.exe",
    "Obsidian.exe",
    "MarkText.exe",
    "ghostwriter.exe",
    "Zettlr.exe",
    "Logseq.exe",
)
_EXTERNAL_MD_REL_PATHS = (
    "Typora/Typora.exe",
    "Obsidian/Obsidian.exe",
    "Programs/Obsidian/Obsidian.exe",
    "MarkText/MarkText.exe",
    "Programs/MarkText/MarkText.exe",
    "Zettlr/Zettlr.exe",
    "Programs/Zettlr/Zettlr.exe",
    "Logseq/Logseq.exe",
    "Programs/Logseq/Logseq.exe",
)
_BROWSER_PROGIDS = ("MSEdgeHTM", "MSEdgePDF", "ChromeHTML", "FirefoxURL", "OperaStable", "BraveHTML", "IE.HTTP")


def _has_desktop_app(
    *,
    progids: tuple[str, ...] = (),
    bins: tuple[str, ...] = (),
    app_paths: tuple[str, ...] = (),
    rel_paths: tuple[str, ...] = (),
) -> bool:
    if any(_has_com_progid(progid) for progid in progids):
        return True
    if any(shutil.which(binary) for binary in bins):
        return True
    if any(_has_app_path(exe) for exe in app_paths):
        return True
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(variable, "").strip()
        if not base:
            continue
        root = Path(base)
        if any((root / rel).is_file() for rel in rel_paths):
            return True
    return False


def _windows_extension_progid(ext: str) -> str:
    if os.name != "nt":
        return ""
    import winreg

    try:
        subkey = rf"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\{ext}\UserChoice"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            value, _ = winreg.QueryValueEx(key, "ProgId")
            if isinstance(value, str) and value.strip():
                return value.strip()
    except OSError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ext) as key:
            value, _ = winreg.QueryValueEx(key, "")
            if isinstance(value, str) and value.strip():
                return value.strip()
    except OSError:
        pass
    return ""


_EXTERNAL_EXCEL_PROGIDS = (
    "Excel.Application",
    "KET.Application",
    "Et.Application",
    "ONLYOFFICE.Document",
)
_EXTERNAL_EXCEL_BINS = (
    "excel",
    "soffice",
    "scalc",
    "DesktopEditors",
    "et",
    "ksolaunch",
    "PlanMaker",
)
_EXTERNAL_EXCEL_APP_PATHS = (
    "EXCEL.EXE",
    "soffice.exe",
    "scalc.exe",
    "DesktopEditors.exe",
    "et.exe",
    "ksolaunch.exe",
    "PlanMaker.exe",
)
_EXTERNAL_EXCEL_REL_PATHS = (
    "LibreOffice/program/soffice.exe",
    "OpenOffice 4/program/soffice.exe",
    "ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Programs/ONLYOFFICE/DesktopEditors/DesktopEditors.exe",
    "Kingsoft/WPS Office/ksolaunch.exe",
    "SoftMaker FreeOffice 2024/PlanMaker.exe",
    "SoftMaker FreeOffice 2021/PlanMaker.exe",
    "SoftMaker FreeOffice 2018/PlanMaker.exe",
    "SoftMaker Office/PlanMaker.exe",
)
_EXTERNAL_TEXT_BINS = ("notepad", "notepad++", "code", "sublime_text")
_EXTERNAL_TEXT_APP_PATHS = ("notepad.exe", "notepad++.exe", "Code.exe", "sublime_text.exe")
_EXTERNAL_TEXT_REL_PATHS = (
    "Notepad++/notepad++.exe",
    "Microsoft VS Code/Code.exe",
    "Programs/Microsoft VS Code/Code.exe",
)


def has_external_word_app() -> bool:
    """Return True when Word, LibreOffice, OnlyOffice, WPS Office, OpenOffice, FreeOffice or AbiWord is installed."""
    return _has_desktop_app(
        progids=_EXTERNAL_WORD_PROGIDS,
        bins=_EXTERNAL_WORD_BINS,
        app_paths=_EXTERNAL_WORD_APP_PATHS,
        rel_paths=_EXTERNAL_WORD_REL_PATHS,
    )


def has_external_powerpoint_app() -> bool:
    """Return True when PowerPoint, LibreOffice Impress, OnlyOffice, WPS Presentation or FreeOffice is installed."""
    return _has_desktop_app(
        progids=_EXTERNAL_PPT_PROGIDS,
        bins=_EXTERNAL_PPT_BINS,
        app_paths=_EXTERNAL_PPT_APP_PATHS,
        rel_paths=_EXTERNAL_PPT_REL_PATHS,
    )


def has_external_markdown_app() -> bool:
    """Return True when a local Markdown app or explicit .md Windows association is present."""
    if _has_desktop_app(
        bins=_EXTERNAL_MD_BINS,
        app_paths=_EXTERNAL_MD_APP_PATHS,
        rel_paths=_EXTERNAL_MD_REL_PATHS,
    ):
        return True
    for ext in (".md", ".markdown"):
        progid = _windows_extension_progid(ext)
        if progid and not progid.startswith(_BROWSER_PROGIDS) and progid.lower() not in ("txtfile", "unknown"):
            return True
    return False


def has_external_pdf_app() -> bool:
    """Return True when the system has a handler registered or installed for PDF files."""
    if _windows_extension_progid(".pdf"):
        return True
    return _has_desktop_app(
        bins=("AcroRd32", "Acrobat", "SumatraPDF", "FoxitPDFReader", "msedge", "chrome"),
        app_paths=("AcroRd32.exe", "Acrobat.exe", "SumatraPDF.exe", "FoxitPDFReader.exe", "msedge.exe", "chrome.exe"),
        rel_paths=(
            "Microsoft/Edge/Application/msedge.exe",
            "Google/Chrome/Application/chrome.exe",
            "SumatraPDF/SumatraPDF.exe",
        ),
    )


def has_external_excel_app() -> bool:
    """Return True when Excel, LibreOffice Calc, OnlyOffice, WPS Spreadsheets, OpenOffice or FreeOffice is installed."""
    return _has_desktop_app(
        progids=_EXTERNAL_EXCEL_PROGIDS,
        bins=_EXTERNAL_EXCEL_BINS,
        app_paths=_EXTERNAL_EXCEL_APP_PATHS,
        rel_paths=_EXTERNAL_EXCEL_REL_PATHS,
    )


def has_external_text_app() -> bool:
    """Return True when a local plain-text editor or .txt Windows association is present."""
    progid = _windows_extension_progid(".txt")
    if progid and not progid.startswith(_BROWSER_PROGIDS) and progid.lower() != "unknown":
        return True
    return _has_desktop_app(
        bins=_EXTERNAL_TEXT_BINS,
        app_paths=_EXTERNAL_TEXT_APP_PATHS,
        rel_paths=_EXTERNAL_TEXT_REL_PATHS,
    )


def _has_com_progid(progid: str) -> bool:
    if os.name != "nt":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid):
            return True
    except OSError:
        return False


def _try_ms_office_to_pdf(source: Path, dest_pdf: Path) -> bool:
    """Convert via Microsoft Office COM invisibly in the background when LibreOffice is absent."""
    progid = _ms_office_progid(source.suffix)
    if not progid or not _has_com_progid(progid):
        return False

    scripts = {
        "Word.Application": (
            "$app = $null; $doc = $null; "
            "try { "
            "$app = New-Object -ComObject Word.Application; "
            "$app.Visible = $false; $app.DisplayAlerts = 0; "
            "$doc = $app.Documents.Open($env:EASYFILES_SRC, $false, $true); "
            "$doc.ExportAsFixedFormat($env:EASYFILES_DST, 17) "
            "} finally { "
            "if ($doc) { $doc.Close($false) | Out-Null }; "
            "if ($app) { $app.Quit() | Out-Null } "
            "}"
        ),
        "PowerPoint.Application": (
            "$app = $null; $pres = $null; "
            "try { "
            "$app = New-Object -ComObject PowerPoint.Application; "
            "$pres = $app.Presentations.Open($env:EASYFILES_SRC, $true, $false, $false); "
            "$pres.SaveAs($env:EASYFILES_DST, 32) "
            "} finally { "
            "if ($pres) { $pres.Close() | Out-Null }; "
            "if ($app) { $app.Quit() | Out-Null } "
            "}"
        ),
        "Excel.Application": (
            "$app = $null; $wb = $null; "
            "try { "
            "$app = New-Object -ComObject Excel.Application; "
            "$app.Visible = $false; $app.DisplayAlerts = $false; "
            "$wb = $app.Workbooks.Open($env:EASYFILES_SRC, 0, $true); "
            "$wb.ExportAsFixedFormat(0, $env:EASYFILES_DST) "
            "} finally { "
            "if ($wb) { $wb.Close($false) | Out-Null }; "
            "if ($app) { $app.Quit() | Out-Null } "
            "}"
        ),
    }
    env = {**os.environ, "EASYFILES_SRC": str(source.resolve()), "EASYFILES_DST": str(dest_pdf.resolve())}
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", scripts[progid]],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    return result.returncode == 0 and dest_pdf.is_file()


_PROGRESS_LOCAL = threading.local()


@contextmanager
def office_progress_hook(callback):
    """Attach a per-thread ``callback(message, percent)`` while converting Office documents."""
    previous = getattr(_PROGRESS_LOCAL, "callback", None)
    _PROGRESS_LOCAL.callback = callback
    try:
        yield
    finally:
        _PROGRESS_LOCAL.callback = previous


def _report_progress(message: str, percent: int | None = None) -> None:
    callback = getattr(_PROGRESS_LOCAL, "callback", None)
    if callback is not None:
        callback(message, percent)


def office_to_pdf(source: Path, name: str) -> Path:
    name = with_extension(name, ".pdf")
    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        converted = temp_dir / f"{source.stem}.pdf"
        try:
            executable = _libreoffice()
        except RuntimeError:
            if not source.is_file():
                raise
            if _try_ms_office_to_pdf(source, converted):
                with converted.open("rb") as source_file, output_file(name) as (output, target):
                    shutil.copyfileobj(source_file, target)
                return output
            try:
                executable = portable_libreoffice.ensure_libreoffice_portable(progress=_report_progress)
            except Exception as exc:
                raise RuntimeError(
                    f"Não foi possível preparar o LibreOffice portátil automaticamente ({exc}). "
                    "Verifique sua conexão com a internet ou instale o LibreOffice manualmente."
                ) from exc

        _report_progress("Convertendo documento para PDF…", None)
        staged_source = temp_dir / source.name
        shutil.copyfile(source, staged_source)
        isolated_home = temp_dir / "home"
        isolated_roaming = isolated_home / "AppData" / "Roaming"
        isolated_local = isolated_home / "AppData" / "Local"
        isolated_roaming.mkdir(parents=True, exist_ok=True)
        isolated_local.mkdir(parents=True, exist_ok=True)
        isolated_env = {
            **os.environ,
            "HOME": str(isolated_home),
            "USERPROFILE": str(isolated_home),
            "APPDATA": str(isolated_roaming),
            "LOCALAPPDATA": str(isolated_local),
            "TMP": str(temp_dir),
            "TEMP": str(temp_dir),
        }
        result = subprocess.run(
            [
                executable,
                f"-env:UserInstallation={(temp_dir / 'profile').as_uri()}",
                "--headless",
                "--norestore",
                "--nolockcheck",
                "--nodefault",
                "--convert-to",
                "pdf",
                "--outdir",
                str(temp_dir),
                str(staged_source),
            ],
            cwd=str(temp_dir),
            env=isolated_env,
            capture_output=True, text=True, timeout=180, check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode != 0 or not converted.is_file():
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Falha ao converter o documento com o LibreOffice. {detail}")
        with converted.open("rb") as source_file, output_file(name) as (output, target):
            shutil.copyfileobj(source_file, target)
    return output


# ----- expanded local conversions (Word, PowerPoint, JSON, XML, TXT, Markdown, HTML) -----

_CONV_XML_TAG_BAD_RE = re.compile(r"[^A-Za-z0-9_.-]+")
_CONV_MD_STRIP_IMG_RE = re.compile(r"!\[([^\]]*)\]\([^)]+\)")
_CONV_MD_STRIP_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_CONV_MD_STRIP_HEAD_RE = re.compile(r"^#{1,6}\s+", re.M)
_CONV_MD_STRIP_QUOTE_RE = re.compile(r"^>\s?", re.M)
_CONV_MD_STRIP_EMPH_RE = re.compile(r"(\*\*\*|\*\*|\*|___|__|_|~~|`)(.+?)\1")
_CONV_MD_STRIP_HR_RE = re.compile(r"^\s*(?:[-*_]\s*){3,}$", re.M)
_CONV_HTML_WS_RE = re.compile(r"[ \t\r\n]+")
_CONV_MULTI_NL_RE = re.compile(r"\n{3,}")


def _write_utf8(name: str, ext: str, content: str) -> Path:
    with output_file(with_extension(name, ext)) as (output, file):
        file.write(content.encode("utf-8"))
    return output


def _rows_to_html_table_doc(title: str, rows: list[list[str]]) -> str:
    if not rows:
        body = "<p><em>(Sem dados)</em></p>"
    else:
        col_count = max(len(r) for r in rows)
        hdr = rows[0] + [""] * (col_count - len(rows[0]))
        ths = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in hdr)
        trs = []
        for r in rows[1:]:
            padded = r + [""] * (col_count - len(r))
            trs.append("<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in padded) + "</tr>")
        body = f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>"
    return (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title><style>"
        "body{margin:24px;font:13px/1.5 'Segoe UI',Arial,sans-serif;color:#111827;background:#FFFFFF;}"
        "h1{margin:0 0 14px;font-size:18px;}"
        "table{border-collapse:collapse;width:100%;font-size:12px;}"
        "th,td{border:1px solid #CBD5E1;padding:6px 9px;text-align:left;vertical-align:top;word-wrap:break-word;}"
        "thead th{background:#F1F5F9;font-weight:700;}"
        "tbody tr:nth-child(even) td{background:#F8FAFC;}"
        f"</style></head><body><h1>{html_lib.escape(title)}</h1>{body}</body></html>\n"
    )


def _rows_to_markdown_table(title: str, rows: list[list[str]]) -> str:
    if not rows:
        return f"# {title}\n"
    col_count = max(len(r) for r in rows)

    def _esc(val: object) -> str:
        return str(val).replace("\r", " ").replace("\n", " ").replace("|", "\\|")

    hdr = [_esc(c) for c in (rows[0] + [""] * (col_count - len(rows[0])))]
    lines = [
        f"# {title}",
        "",
        "| " + " | ".join(hdr) + " |",
        "| " + " | ".join("---" for _ in range(col_count)) + " |",
    ]
    for r in rows[1:]:
        padded = [_esc(c) for c in (r + [""] * (col_count - len(r)))]
        lines.append("| " + " | ".join(padded) + " |")
    return "\n".join(lines) + "\n"


def _rows_to_csv_text(rows: list[list[str]], delimiter: str = ";") -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, lineterminator="\r\n")
    writer.writerows(rows)
    return buf.getvalue()


def _parse_json_tables(source: Path) -> tuple[object, list[tuple[str, list[list[str]]]]]:
    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    tables: list[tuple[str, list[list[str]]]] = []
    if isinstance(data, list):
        tables.append(_json_rows_to_table(source.stem or "Dados", data))
    elif isinstance(data, dict):
        if "tabela" in data and "linhas" in data and isinstance(data["linhas"], list):
            tables.append((str(data["tabela"] or "Dados"), data["linhas"]))
        elif any(isinstance(v, list) for v in data.values()):
            for key, val in data.items():
                if isinstance(val, list):
                    tables.append(_json_rows_to_table(str(key), val))
                else:
                    tables.append((str(key), [["Chave", "Valor"], [str(key), json.dumps(val, ensure_ascii=False) if isinstance(val, dict) else ("" if val is None else str(val))]]))
        else:
            tables.append((
                source.stem or "Dados",
                [["Chave", "Valor"], *([[str(k), json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else ("" if v is None else str(v))] for k, v in data.items()])],
            ))
    else:
        tables.append((source.stem or "Dados", [["Valor"], [str(data)]]))
    return data, tables


def _safe_xml_tag(raw: str) -> str:
    tag = _CONV_XML_TAG_BAD_RE.sub("_", str(raw or "item")).strip("._-") or "item"
    if tag[0].isdigit():
        tag = f"n_{tag}"
    return tag


def _build_xml_node(ET, parent, key: str, value: object) -> None:
    if isinstance(value, list):
        for item in value:
            _build_xml_node(ET, parent, key, item)
    elif isinstance(value, dict):
        elem = ET.SubElement(parent, _safe_xml_tag(key))
        for k, v in value.items():
            _build_xml_node(ET, elem, str(k), v)
    else:
        elem = ET.SubElement(parent, _safe_xml_tag(key))
        elem.text = "" if value is None else (json.dumps(value) if isinstance(value, bool) else str(value))


def _parse_xml_root(source: Path):
    import xml.etree.ElementTree as ET

    text = _read_text_file(source)
    if _XML_ENTITY_DECL_RE.search(text):
        raise ValueError("XML não suportado: declarações <!ENTITY> não são permitidas por segurança")
    try:
        return ET, ET.fromstring(text), text
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from exc


def _xml_elem_to_obj(elem) -> object:
    children = list(elem)
    attrs = {f"@{k}": v for k, v in elem.attrib.items()}
    text = (elem.text or "").strip()
    if not children and not attrs:
        return text
    obj: dict[str, object] = dict(attrs)
    if text:
        obj["#text"] = text
    for child in children:
        tag = child.tag.split("}", 1)[-1] if "}" in child.tag else child.tag
        val = _xml_elem_to_obj(child)
        if tag in obj:
            if not isinstance(obj[tag], list):
                obj[tag] = [obj[tag]]
            obj[tag].append(val)
        else:
            obj[tag] = val
    return obj


def _xml_root_to_rows(root) -> list[list[str]]:
    def _strip_ns(tag: str) -> str:
        return tag.split("}", 1)[-1] if "}" in tag else tag

    def _flatten(elem, prefix: str = "") -> dict[str, str]:
        out: dict[str, str] = {}
        for k, v in elem.attrib.items():
            out[f"{prefix}@{k}"] = str(v)
        children = list(elem)
        if not children:
            val = (elem.text or "").strip()
            if prefix:
                out[prefix] = val
            elif val:
                out[_strip_ns(elem.tag)] = val
        else:
            for ch in children:
                name = _strip_ns(ch.tag)
                sub_key = f"{prefix}.{name}" if prefix else name
                sub = _flatten(ch, sub_key)
                for sk, sv in sub.items():
                    if sk in out and out[sk] and sv:
                        out[sk] = f"{out[sk]}; {sv}"
                    else:
                        out[sk] = sv
        return out

    children = list(root)
    if not children:
        flat = _flatten(root)
        return [["Campo", "Valor"], *([[k, v] for k, v in flat.items()] or [[_strip_ns(root.tag), ""]])]

    records = [_flatten(ch) for ch in children]
    headers: list[str] = []
    seen: set[str] = set()
    for rec in records:
        for k in rec:
            if k not in seen:
                seen.add(k)
                headers.append(k)
    if not headers:
        return [[_strip_ns(ch.tag)] for ch in children]
    return [headers, *([[rec.get(h, "") for h in headers] for rec in records])]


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
            _apply_docx_table_borders(t)
        if s["notes"]:
            p = doc.add_paragraph()
            run = p.add_run(f"Notas: {s['notes']}")
            run.italic = True
    with output_file(with_extension(name, ".docx")) as (output, file):
        doc.save(file)
    return output


# --- JSON (.json) ---

def json_to_csv(source: Path, name: str) -> Path:
    """Convert a .json file into a UTF-8 CSV file."""
    _data, tables = _parse_json_tables(source)
    _title, rows = tables[0]
    return _write_utf8(name, ".csv", _rows_to_csv_text(rows, delimiter=";"))


def json_to_xml(source: Path, name: str) -> Path:
    """Convert a .json file into well-formed, indented UTF-8 XML."""
    import xml.etree.ElementTree as ET

    text = _read_text_file(source)
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    root = ET.Element(_safe_xml_tag(source.stem or "dados"))
    if isinstance(data, dict):
        for k, v in data.items():
            _build_xml_node(ET, root, str(k), v)
    elif isinstance(data, list):
        _build_xml_node(ET, root, "item", data)
    else:
        root.text = "" if data is None else str(data)
    ET.indent(root, space="  ", level=0)
    rendered = ET.tostring(root, encoding="unicode", xml_declaration=True)
    return _write_utf8(name, ".xml", rendered + "\n")


def json_to_html(source: Path, name: str) -> Path:
    """Convert a .json file into a styled HTML table document."""
    _data, tables = _parse_json_tables(source)
    title, rows = tables[0]
    return _write_utf8(name, ".html", _rows_to_html_table_doc(title, rows))


def json_to_markdown(source: Path, name: str) -> Path:
    """Convert a .json file into a Markdown table document."""
    _data, tables = _parse_json_tables(source)
    title, rows = tables[0]
    return _write_utf8(name, ".md", _rows_to_markdown_table(title, rows))


def json_to_pdf(source: Path, name: str) -> Path:
    """Convert a .json file into a clean A4 PDF report."""
    _data, tables = _parse_json_tables(source)
    title, rows = tables[0]
    html_doc = _rows_to_html_table_doc(title, rows)
    pdf_bytes = _html_string_to_pdf_bytes(html_doc)
    with output_file(with_extension(name, ".pdf")) as (output, file):
        file.write(pdf_bytes)
    return output


# --- XML (.xml) ---

def xml_to_json(source: Path, name: str) -> Path:
    """Convert an .xml file into structured UTF-8 JSON (preserving attributes and repeated tags)."""
    _ET, root, _raw = _parse_xml_root(source)
    tag = root.tag.split("}", 1)[-1] if "}" in root.tag else root.tag
    payload = {tag: _xml_elem_to_obj(root)}
    return _write_utf8(name, ".json", json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def xml_to_csv(source: Path, name: str) -> Path:
    """Convert an .xml file into a flattened UTF-8 CSV table."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    return _write_utf8(name, ".csv", _rows_to_csv_text(rows, delimiter=";"))


def xml_to_excel(source: Path, name: str) -> Path:
    """Convert an .xml file into an .xlsx workbook."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    return save_tables([(source.stem or "Dados", rows)], output_name(name), "xlsx")


def xml_to_html(source: Path, name: str) -> Path:
    """Convert an .xml file into a styled HTML table document."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    return _write_utf8(name, ".html", _rows_to_html_table_doc(source.stem or "XML", rows))


def xml_to_txt(source: Path, name: str) -> Path:
    """Convert an .xml file into readable indented plain text."""
    ET, root, _raw = _parse_xml_root(source)
    _strip_xml_ws(root)
    ET.indent(root, space="  ", level=0)
    rendered = ET.tostring(root, encoding="unicode", xml_declaration=True)
    return _write_utf8(name, ".txt", rendered + "\n")


def xml_to_pdf(source: Path, name: str) -> Path:
    """Convert an .xml file into a clean A4 PDF report."""
    _ET, root, _raw = _parse_xml_root(source)
    rows = _xml_root_to_rows(root)
    html_doc = _rows_to_html_table_doc(source.stem or "XML", rows)
    pdf_bytes = _html_string_to_pdf_bytes(html_doc)
    with output_file(with_extension(name, ".pdf")) as (output, file):
        file.write(pdf_bytes)
    return output


# --- TXT (.txt) ---

def txt_to_html(source: Path, name: str) -> Path:
    """Convert a .txt file into a clean standalone HTML5 document."""
    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    inner = "\n".join(
        "<p>" + html_lib.escape(p).replace("\n", "<br>\n") + "</p>"
        for p in paragraphs
    ) or "<p></p>"
    html_doc = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(source.stem)}</title><style>"
        "body{max-width:780px;margin:32px auto;padding:0 20px;font:14px/1.65 'Segoe UI',Arial,sans-serif;color:#111827;background:#FFFFFF;}"
        "p{margin:0 0 12px;word-wrap:break-word;}"
        f"</style></head><body>{inner}</body></html>\n"
    )
    return _write_utf8(name, ".html", html_doc)


# --- Markdown (.md) ---

def markdown_to_txt(source: Path, name: str) -> Path:
    """Strip Markdown syntax cleanly and save as UTF-8 plain text."""
    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    out_lines: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if _FMT_MD_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            out_lines.append(line)
            continue
        cleaned = _CONV_MD_STRIP_IMG_RE.sub(r"\1", line)
        cleaned = _CONV_MD_STRIP_LINK_RE.sub(r"\1", cleaned)
        cleaned = _CONV_MD_STRIP_HEAD_RE.sub("", cleaned)
        cleaned = _CONV_MD_STRIP_QUOTE_RE.sub("", cleaned)
        cleaned = _CONV_MD_STRIP_EMPH_RE.sub(r"\2", cleaned)
        out_lines.append(cleaned)
    rendered = _CONV_MD_STRIP_HR_RE.sub("", "\n".join(out_lines))
    rendered = _CONV_MULTI_NL_RE.sub("\n\n", rendered).strip() + "\n"
    return _write_utf8(name, ".txt", rendered)


def markdown_to_powerpoint(source: Path, name: str) -> Path:
    """Convert a Markdown (.md) file into a .pptx deck (each #/## heading starts a slide, keeping tables)."""
    from pptx import Presentation
    from pptx.util import Inches, Pt

    text = _read_text_file(source).replace("\r\n", "\n").replace("\r", "\n")
    slides_data: list[dict] = []
    cur_slide: dict = {"title": source.stem, "bullets": [], "tables": [], "quotes": [], "code": []}

    def _strip_inline(s: str) -> str:
        s = _CONV_MD_STRIP_LINK_RE.sub(r"\1", s)
        s = _CONV_MD_STRIP_EMPH_RE.sub(r"\2", s)
        return s.strip()

    for block in _parse_markdown_blocks(text):
        kind = block[0]
        if kind == "heading" and block[1] <= 2:
            if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["quotes"] or cur_slide["code"] or slides_data or cur_slide["title"] != source.stem:
                slides_data.append(cur_slide)
                cur_slide = {"title": _strip_inline(block[2]), "bullets": [], "tables": [], "quotes": [], "code": []}
            else:
                cur_slide["title"] = _strip_inline(block[2])
        elif kind == "heading":
            cur_slide["bullets"].append(_strip_inline(block[2]))
        elif kind == "hr":
            continue
        elif kind == "paragraph":
            cur_slide["bullets"].append(_strip_inline(block[1]))
        elif kind == "blockquote":
            if block[1].strip():
                cur_slide["quotes"].append(_strip_inline(block[1]))
        elif kind == "list":
            for item in block[2]:
                cur_slide["bullets"].append(_strip_inline(item))
        elif kind == "table" and block[1]:
            cur_slide["tables"].append([[_strip_inline(c) for c in r] for r in block[1]])
        elif kind == "code" and block[1].strip():
            cur_slide["code"].append(block[1])
    if cur_slide["bullets"] or cur_slide["tables"] or cur_slide["quotes"] or cur_slide["code"] or not slides_data:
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
            b_h = 2.4 if (sdata["tables"] or sdata["code"]) else 4.2
            bbox = slide.shapes.add_textbox(Inches(0.8), Inches(y_cursor), Inches(11.7), Inches(b_h))
            tf = bbox.text_frame
            tf.word_wrap = True
            for idx, item in enumerate(bullets[:18]):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.text = f"• {item}" if len(bullets) > 1 else item
                p.font.size = Pt(16)
                p.space_after = Pt(6)
            y_cursor += min(b_h, 0.40 * min(len(bullets), 18) + 0.3)
        for q_text in sdata["quotes"][:2]:
            qb = slide.shapes.add_textbox(Inches(1.1), Inches(min(y_cursor, 5.6)), Inches(11.0), Inches(0.75))
            qp = qb.text_frame.paragraphs[0]
            qb.text_frame.word_wrap = True
            qp.text = f'“{q_text}”'
            qp.font.italic = True
            qp.font.size = Pt(15)
            y_cursor += 0.65
        for tbl in sdata["tables"][:1]:
            cols = max(len(r) for r in tbl)
            rows_n = min(len(tbl), 10)
            shape_h = min(2.8, max(0.9, 0.40 * rows_n))
            tshape = slide.shapes.add_table(rows_n, cols, Inches(0.8), Inches(min(y_cursor, 4.3)), Inches(11.7), Inches(shape_h))
            for ri in range(rows_n):
                for ci in range(cols):
                    cell = tshape.table.cell(ri, ci)
                    cell.text = tbl[ri][ci] if ci < len(tbl[ri]) else ""
                    for cp in cell.text_frame.paragraphs:
                        for cr in cp.runs:
                            cr.font.size = Pt(12)
                            if ri == 0:
                                cr.font.bold = True
            y_cursor += shape_h + 0.2
        for code_blk in sdata["code"][:1]:
            cb = slide.shapes.add_textbox(Inches(0.8), Inches(min(y_cursor, 5.5)), Inches(11.7), Inches(1.4))
            cb.text_frame.word_wrap = True
            cp = cb.text_frame.paragraphs[0]
            cp.text = code_blk
            cp.font.name = "Consolas"
            cp.font.size = Pt(12)

    with output_file(with_extension(name, ".pptx")) as (output, file):
        prs.save(file)
    return output


# --- HTML (.html / .htm) ---

def html_to_markdown(source: Path, name: str) -> Path:
    """Convert an HTML document into clean Markdown using the stdlib HTMLParser."""
    from html.parser import HTMLParser

    raw = _read_text_file(source)
    parts: list[str] = []
    skip_tags = {"script", "style", "head", "noscript", "svg"}
    state: dict = {
        "skip": 0,
        "href": None,
        "in_pre": False,
        "in_table": False,
        "rows": [],
        "row": None,
        "cell": None,
    }

    class _MdParser(HTMLParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            t = tag.lower()
            ad = dict(attrs)
            if t in skip_tags:
                state["skip"] += 1
                return
            if state["skip"]:
                return
            if t == "table":
                state["in_table"] = True
                state["rows"] = []
                return
            if state["in_table"]:
                if t == "tr":
                    state["row"] = []
                elif t in ("td", "th"):
                    state["cell"] = []
                elif t == "br" and state["cell"] is not None:
                    state["cell"].append(" ")
                elif t in ("strong", "b") and state["cell"] is not None:
                    state["cell"].append("**")
                elif t in ("em", "i") and state["cell"] is not None:
                    state["cell"].append("*")
                return
            if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
                parts.append(f"\n\n{'#' * int(t[1])} ")
            elif t in ("p", "div", "section", "article"):
                parts.append("\n\n")
            elif t == "br":
                parts.append("\n")
            elif t == "hr":
                parts.append("\n\n---\n\n")
            elif t in ("ul", "ol"):
                parts.append("\n\n")
            elif t == "li":
                parts.append("\n- ")
            elif t == "blockquote":
                parts.append("\n\n> ")
            elif t == "pre":
                state["in_pre"] = True
                parts.append("\n\n```\n")
            elif t == "code" and not state["in_pre"]:
                parts.append("`")
            elif t in ("strong", "b"):
                parts.append("**")
            elif t in ("em", "i"):
                parts.append("*")
            elif t == "a":
                state["href"] = ad.get("href")
                parts.append("[")
            elif t == "img":
                alt = ad.get("alt") or ""
                src = ad.get("src") or ""
                if src:
                    parts.append(f"![{alt}]({src})")

        def handle_endtag(self, tag: str) -> None:
            t = tag.lower()
            if t in skip_tags and state["skip"] > 0:
                state["skip"] -= 1
                return
            if state["skip"]:
                return
            if t == "table" and state["in_table"]:
                table_md = _markdown_table(state["rows"])
                if table_md:
                    parts.append(f"\n\n{table_md}\n\n")
                state["in_table"] = False
                state["rows"] = []
                state["row"] = None
                state["cell"] = None
                return
            if state["in_table"]:
                if t in ("strong", "b") and state["cell"] is not None:
                    state["cell"].append("**")
                elif t in ("em", "i") and state["cell"] is not None:
                    state["cell"].append("*")
                elif t in ("td", "th") and state["row"] is not None and state["cell"] is not None:
                    state["row"].append("".join(state["cell"]).strip())
                    state["cell"] = None
                elif t == "tr" and state["row"] is not None:
                    if any(c.strip() for c in state["row"]):
                        state["rows"].append(state["row"])
                    state["row"] = None
                return
            if t in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "ul", "ol", "blockquote"):
                parts.append("\n\n")
            elif t == "pre":
                state["in_pre"] = False
                parts.append("\n```\n\n")
            elif t == "code" and not state["in_pre"]:
                parts.append("`")
            elif t in ("strong", "b"):
                parts.append("**")
            elif t in ("em", "i"):
                parts.append("*")
            elif t == "a":
                href = state["href"] or ""
                state["href"] = None
                parts.append(f"]({href})" if href else "]")

        def handle_data(self, data: str) -> None:
            if state["skip"]:
                return
            if state["in_table"]:
                if state["cell"] is not None:
                    text = _CONV_HTML_WS_RE.sub(" ", data)
                    if text:
                        state["cell"].append(text)
                return
            if state["in_pre"]:
                parts.append(data)
            else:
                text = _CONV_HTML_WS_RE.sub(" ", data)
                if not text:
                    return
                if not text.strip():
                    if parts and not parts[-1].endswith(("\n", " ")):
                        parts.append(" ")
                    return
                if parts and parts[-1].endswith(("\n", " ")):
                    text = text.lstrip(" ")
                parts.append(text)

    parser = _MdParser(convert_charrefs=True)
    parser.feed(raw)
    parser.close()
    rendered = _CONV_MULTI_NL_RE.sub("\n\n", "".join(parts)).strip() + "\n"
    return _write_utf8(name, ".md", rendered)


def html_to_txt(source: Path, name: str) -> Path:
    """Convert an HTML document into clean UTF-8 plain text."""
    from html.parser import HTMLParser

    raw = _read_text_file(source)
    parts: list[str] = []
    skip_tags = {"script", "style", "head", "noscript", "svg"}
    block_tags = {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "br", "hr"}
    skip_depth = 0

    class _TxtParser(HTMLParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            nonlocal skip_depth
            t = tag.lower()
            if t in skip_tags:
                skip_depth += 1
            elif not skip_depth and t in block_tags:
                parts.append("\n")

        def handle_endtag(self, tag: str) -> None:
            nonlocal skip_depth
            t = tag.lower()
            if t in skip_tags and skip_depth > 0:
                skip_depth -= 1
            elif not skip_depth and t in block_tags:
                parts.append("\n")

        def handle_data(self, data: str) -> None:
            if not skip_depth:
                text = _CONV_HTML_WS_RE.sub(" ", data).strip()
                if text:
                    parts.append(text + " ")

    parser = _TxtParser(convert_charrefs=True)
    parser.feed(raw)
    parser.close()
    lines = [ln.strip() for ln in "".join(parts).splitlines()]
    rendered = _CONV_MULTI_NL_RE.sub("\n\n", "\n".join(lines)).strip() + "\n"
    return _write_utf8(name, ".txt", rendered)
