"""Image geometry, compression, metadata stripping, format conversion, and images-to-PDF."""

import io
import json
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

_MAIN_DIR = str(Path(__file__).resolve().parent.parent / "main")
if _MAIN_DIR not in sys.path:
    sys.path.insert(0, _MAIN_DIR)

from downloads import output_directory, output_file, output_name, with_extension  # noqa: E402
from extraction import _encode as encode_image  # noqa: E402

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

