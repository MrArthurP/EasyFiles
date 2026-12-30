"""Excel (.xlsx/.xlsm) manipulation operations: merge, split, remove/extract sheets, compare, redact, extract images."""

from __future__ import annotations

import difflib
import io
import json
import re
import sys
from copy import copy
from datetime import date, datetime, time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _folder in ("main", "pdf"):
    _dir = str(_ROOT / _folder)
    if _dir not in sys.path:
        sys.path.insert(0, _dir)

import anonymizer  # noqa: E402
from downloads import output_directory, output_file, output_name, with_extension  # noqa: E402
from extraction import find_manual_term_spans, load_images, save_images  # noqa: E402
from page_ranges import parse_page_order  # noqa: E402

_INVALID_SHEET_CHARS_RE = re.compile(r"[\\/*?:\[\]]+")
_SAFE_FILE_CHARS_RE = re.compile(r'[\\/:*?"<>|]+')
_SPLIT_TOKEN_RE = re.compile(r"[,;]+")
_NON_DIGITS_RE = re.compile(r"\D")

_HEADER_ENTITY_RULES: tuple[tuple[re.Pattern[str], frozenset[str]], ...] = (
    (re.compile(r"(?i)\b(?:cpf|ssn|dni|nie|nif)\b"), frozenset({"cpf"})),
    (re.compile(r"(?i)\b(?:cnpj|ein|cif|tax\s*id)\b"), frozenset({"cnpj"})),
    (re.compile(r"(?i)\b(?:r\.?\s?g\.?|c\.?\s?n\.?\s?h\.?|passaporte|identidade|passport|license)\b"), frozenset({"rg"})),
    (re.compile(r"(?i)\b(?:nome|paciente|cliente|titular|autor|r[eé]u|funcion[aá]rio|colaborador|respons[aá]vel|solicitante|usu[aá]rio|pessoa|name|patient|client|customer|employee|nombre|apellido|empleado)\b"), frozenset({"person"})),
    (re.compile(r"(?i)\b(?:endere[cç]o|logradouro|rua|avenida|bairro|cidade|estado|uf|cep|domic[ií]lio|resid[eê]ncia|address|street|city|zip|direcci[oó]n|calle)\b"), frozenset({"address"})),
    (re.compile(r"(?i)\b(?:data\s*(?:de\s*)?nasc|dt\.?\s*nasc|nascimento|anivers[aá]rio|data|date|birth|dob|fecha|nacimiento)\b"), frozenset({"birth_date"})),
    (re.compile(r"(?i)\b(?:hor[aá]rio|hora|time)\b"), frozenset({"time"})),
    (re.compile(r"(?i)\b(?:e-?mail|correio|correo)\b"), frozenset({"email"})),
    (re.compile(r"(?i)\b(?:tel(?:efone)?|cel(?:ular)?|whatsapp|fone|contato|phone|mobile|tel[eé]fono|m[oó]vil)\b"), frozenset({"phone"})),
    (re.compile(r"(?i)\b(?:prontu[aá]rio|matr[ií]cula|protocolo|registro|c[oó]digo|id|crm|coren|crp|oab|crea|record|expediente)\b"), frozenset({"identifier"})),
    (re.compile(r"(?i)\b(?:empresa|raz[aã]o\s+social|[oó]rg[aã]o|institui[cç][aã]o|cl[ií]nica|hospital|escola|company|organization)\b"), frozenset({"organization"})),
    (re.compile(r"(?i)\b(?:cart[aã]o|conta|ag[eê]ncia|banco|pix|sal[aá]rio|renda|iban|card|account|salary|cuenta|tarjeta)\b"), frozenset({"financial"})),
    (re.compile(r"(?i)\b(?:idade|peso|altura|valor|pre[cç]o|total|medida|n[uú]mero|qtd|quantidade|age|amount|price|edad|importe|precio)\b"), frozenset({"numbers"})),
)
_DIRECT_HEADER_CATEGORIES = frozenset({
    "cpf", "cnpj", "rg", "person", "address", "birth_date",
    "time", "email", "phone", "identifier", "organization", "financial", "numbers",
})

EXCEL_MERGE_MODES = ("Abas separadas", "Empilhar linhas")
SHEET_SELECTION_HELP = (
    "Use números, intervalos (1-3, f, l, o, e) ou nomes das abas\n"
    "separados por vírgula. Ex.: 1, 3 ou Resumo, Vendas"
)


def _open(source: Path, *, data_only: bool = False):
    from openpyxl import load_workbook

    if source.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("somente arquivos .xlsx/.xlsm são suportados")
    return load_workbook(source, data_only=data_only)


def _unique_sheet_title(existing: set[str], raw_title: str) -> str:
    cleaned = _INVALID_SHEET_CHARS_RE.sub("_", (raw_title or "Planilha")).strip().strip("'") or "Planilha"
    base = cleaned[:31]
    candidate = base
    suffix_num = 2
    while candidate.lower() in existing:
        tag = f" ({suffix_num})"
        candidate = f"{base[: 31 - len(tag)]}{tag}"
        suffix_num += 1
    existing.add(candidate.lower())
    return candidate


def _copy_sheet_contents(src_ws, dst_ws) -> None:
    for r_idx, row in enumerate(src_ws.iter_rows(), start=1):
        for c_idx, src_cell in enumerate(row, start=1):
            dst_cell = dst_ws.cell(row=r_idx, column=c_idx, value=src_cell.value)
            if src_cell.has_style:
                dst_cell.font = copy(src_cell.font)
                dst_cell.fill = copy(src_cell.fill)
                dst_cell.border = copy(src_cell.border)
                dst_cell.alignment = copy(src_cell.alignment)
                dst_cell.number_format = src_cell.number_format
    for merged in src_ws.merged_cells.ranges:
        dst_ws.merge_cells(str(merged))
    for col_key, dim in src_ws.column_dimensions.items():
        if dim.width is not None:
            dst_ws.column_dimensions[col_key].width = dim.width


def _save(workbook: Workbook, name: str) -> Path:
    with output_file(with_extension(name, ".xlsx")) as (output, file):
        workbook.save(file)
    return output


def _format_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0, 0) else value.isoformat(sep=" ")
    if isinstance(value, (date, time)):
        return value.isoformat()
    return str(value)


def _parse_sheet_selection(spec: str, titles: list[str]) -> list[int]:
    """Resolve numbers, ranges (`1-3, f, l, o, e`) or sheet names into unique 0-based sheet indices."""
    if not spec.strip():
        raise ValueError("informe ao menos uma aba por número ou nome")
    by_name = {title.strip().lower(): idx for idx, title in enumerate(titles)}
    indices: list[int] = []
    seen: set[int] = set()
    for part in (p.strip() for p in _SPLIT_TOKEN_RE.split(spec) if p.strip()):
        lowered = part.lower()
        if lowered in by_name:
            idx = by_name[lowered]
            if idx not in seen:
                seen.add(idx)
                indices.append(idx)
            continue
        for one_based in parse_page_order(part, len(titles)):
            idx = one_based - 1
            if idx not in seen:
                seen.add(idx)
                indices.append(idx)
    if not indices:
        raise ValueError("nenhuma aba correspondeu ao filtro informado")
    return indices


def merge_workbooks(sources: list[Path], name: str, mode: str = "Abas separadas") -> Path:
    """Merge 2+ .xlsx files into one workbook (separate tabs or stacked rows)."""
    if len(sources) < 2:
        raise ValueError("selecione pelo menos 2 planilhas para juntar")
    if mode not in EXCEL_MERGE_MODES:
        raise ValueError(f"modo inválido: {mode}")

    from openpyxl import Workbook

    dest = Workbook()
    dest.remove(dest.active)

    if mode == "Abas separadas":
        used_titles: set[str] = set()
        for src_path in sources:
            wb = _open(src_path)
            try:
                for ws in wb.worksheets:
                    title = _unique_sheet_title(used_titles, ws.title)
                    target = dest.create_sheet(title=title)
                    _copy_sheet_contents(ws, target)
            finally:
                wb.close()
        return _save(dest, name)

    # "Empilhar linhas"
    sheet = dest.create_sheet(title="Consolidado")
    header_ref: tuple[str, ...] | None = None
    for src_path in sources:
        wb = _open(src_path, data_only=True)
        try:
            for ws in wb.worksheets:
                rows = []
                for row in ws.iter_rows(values_only=True):
                    vals = list(row)
                    while vals and (vals[-1] is None or vals[-1] == ""):
                        vals.pop()
                    if vals:
                        rows.append(vals)
                if not rows:
                    continue
                first_norm = tuple(_format_cell(c).strip() for c in rows[0])
                start_idx = 0
                if header_ref is None:
                    header_ref = first_norm
                elif first_norm == header_ref and len(rows) > 1:
                    start_idx = 1
                for row in rows[start_idx:]:
                    sheet.append(row)
        finally:
            wb.close()

    if sheet.max_row == 0 or (sheet.max_row == 1 and sheet.cell(1, 1).value is None):
        raise ValueError("as planilhas selecionadas estão vazias")
    return _save(dest, name)


def split_workbook(source: Path, folder_name: str) -> Path:
    """Split each sheet of an .xlsx workbook into individual .xlsx files inside a folder."""
    wb = _open(source)
    try:
        folder = output_directory(output_name(folder_name))
        from openpyxl import Workbook

        for index, ws in enumerate(wb.worksheets, start=1):
            single = Workbook()
            target = single.active
            target.title = ws.title
            _copy_sheet_contents(ws, target)
            safe_title = _SAFE_FILE_CHARS_RE.sub("_", ws.title).strip() or f"aba_{index}"
            out_path = folder / f"{index:02}_{safe_title}.xlsx"
            with out_path.open("wb") as handle:
                single.save(handle)
        return folder
    finally:
        wb.close()


def remove_sheets(source: Path, sheets_spec: str, name: str) -> Path:
    """Remove selected sheets (by 1-based number/range or sheet name) from a workbook."""
    wb = _open(source)
    try:
        titles = [ws.title for ws in wb.worksheets]
        to_remove = set(_parse_sheet_selection(sheets_spec, titles))
        if len(to_remove) >= len(titles):
            raise ValueError("não é possível remover todas as abas da planilha")
        for idx in sorted(to_remove, reverse=True):
            wb.remove(wb.worksheets[idx])
        return _save(wb, name)
    finally:
        wb.close()


def extract_sheets(source: Path, sheets_spec: str, name: str) -> Path:
    """Extract only selected sheets (in the given order) into a new workbook."""
    from openpyxl import Workbook

    wb = _open(source)
    try:
        titles = [ws.title for ws in wb.worksheets]
        to_keep = _parse_sheet_selection(sheets_spec, titles)
        dest = Workbook()
        dest.remove(dest.active)
        used_titles: set[str] = set()
        for idx in to_keep:
            src_ws = wb.worksheets[idx]
            target = dest.create_sheet(title=_unique_sheet_title(used_titles, src_ws.title))
            _copy_sheet_contents(src_ws, target)
        return _save(dest, name)
    finally:
        wb.close()


def _workbook_diff_lines(source: Path) -> list[str]:
    from openpyxl.utils import get_column_letter

    wb = _open(source, data_only=True)
    lines: list[str] = []
    try:
        for ws in wb.worksheets:
            lines.append(f"=== Aba: {ws.title} ===")
            any_row = False
            for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                formatted = [_format_cell(c) for c in row]
                while formatted and formatted[-1] == "":
                    formatted.pop()
                if not formatted:
                    continue
                any_row = True
                cells = " | ".join(
                    f"{get_column_letter(c_idx)}{r_idx}={val}"
                    for c_idx, val in enumerate(formatted, start=1)
                    if val != ""
                )
                lines.append(f"L{r_idx}: {cells}")
            if not any_row:
                lines.append("(aba vazia)")
    finally:
        wb.close()
    return lines


def compare_workbooks(first: Path, second: Path, name: str) -> Path:
    """Generate a side-by-side HTML diff report comparing two .xlsx workbooks."""
    html_diff = difflib.HtmlDiff(wrapcolumn=70).make_file(
        _workbook_diff_lines(first),
        _workbook_diff_lines(second),
        first.name,
        second.name,
        context=True,
        numlines=2,
        charset="utf-8",
    )
    with output_file(with_extension(name, ".html")) as (output, file):
        file.write(html_diff.encode("utf-8"))
    return output


_HEADER_SEP_RE = re.compile(r"[_/\\.\-]+")


def _header_hints(text: str) -> frozenset[str]:
    cleaned = _HEADER_SEP_RE.sub(" ", text.strip())
    if not cleaned or len(cleaned) > 64:
        return frozenset()
    matched: set[str] = set()
    for pattern, categories in _HEADER_ENTITY_RULES:
        if pattern.search(cleaned):
            matched.update(categories)
    return frozenset(matched)


def _detect_sheet_headers(ws) -> tuple[int, dict[int, tuple[str, frozenset[str]]]]:
    best_row = 0
    best_map: dict[int, tuple[str, frozenset[str]]] = {}
    scanned = 0
    for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        non_empty = [(c_idx, val.strip()) for c_idx, val in enumerate(row, start=1) if isinstance(val, str) and val.strip()]
        if not non_empty:
            continue
        scanned += 1
        row_map: dict[int, tuple[str, frozenset[str]]] = {}
        for c_idx, text in non_empty:
            hints = _header_hints(text)
            if hints:
                row_map[c_idx] = (text, hints)
        if len(row_map) > len(best_map):
            best_row = r_idx
            best_map = row_map
        if scanned >= 10:
            break
    return best_row, best_map


def _mask_spans(text: str, spans: list[tuple[int, int, str]]) -> str:
    masked_parts: list[str] = []
    pos = 0
    for start, end, _label in spans:
        if start > pos:
            masked_parts.append(text[pos:start])
        masked_parts.append("█" * max(3, min(8, end - start)))
        pos = end
    if pos < len(text):
        masked_parts.append(text[pos:])
    return "".join(masked_parts)


def _redact_string(
    val: str,
    selected_set: set[str],
    selected_list: list[str],
    *,
    col_header: str,
    hinted_cats: frozenset[str],
    is_header_cell: bool,
    use_nlp: bool,
    cache: dict[tuple[str, str, bool, bool], str | None] | None = None,
) -> str | None:
    if cache is not None:
        cache_key = (val, col_header, is_header_cell, use_nlp)
        if cache_key in cache:
            return cache[cache_key]

    spans = anonymizer.detect_sensitive_spans(val, selected_list, use_nlp=use_nlp and not is_header_cell)
    stripped_len = len(val.strip())
    fully_covered = bool(spans) and spans[0][0] <= len(val) - len(val.lstrip()) and spans[-1][1] >= len(val.rstrip())
    if col_header and not is_header_cell and not fully_covered:
        prefix = f"{col_header}: "
        offset = len(prefix)
        ctx_spans = anonymizer.detect_sensitive_spans(prefix + val, selected_list, use_nlp=use_nlp and not spans)
        for start, end, cat in ctx_spans:
            adj_s = start - offset
            adj_e = end - offset
            if adj_e > 0 and adj_s < len(val):
                spans.append((max(0, adj_s), min(len(val), adj_e), cat))
        if spans:
            spans = anonymizer._merge_spans(spans)

    result: str | None = None
    if spans:
        result = _mask_spans(val, spans)
    elif not is_header_cell and (hinted_cats & selected_set & _DIRECT_HEADER_CATEGORIES):
        if stripped_len and val.strip().casefold() != col_header.strip().casefold():
            if not (hinted_cats == frozenset({"numbers"}) and not any(ch.isdigit() for ch in val)):
                result = "█" * max(3, min(8, stripped_len))
    if cache is not None:
        cache[cache_key] = result
    return result


def _find_manual_term_spans(text: str, terms: list[str]) -> list[tuple[int, int, str]]:
    return find_manual_term_spans(text, terms, merge_fn=anonymizer._merge_spans)


def _parse_manual_excel_selections(terms: list | str | None) -> tuple[set[tuple[str, str]], list[str]]:
    raw_items: list = []
    if isinstance(terms, str):
        text = terms.strip()
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    raw_items = parsed
            except ValueError:
                raw_items = [p.strip() for p in text.split(";") if p.strip()]
        else:
            raw_items = [p.strip() for p in text.split(";") if p.strip()]
    elif isinstance(terms, (list, tuple)):
        raw_items = list(terms)

    cell_targets: set[tuple[str, str]] = set()
    text_terms: list[str] = []
    for item in raw_items:
        if isinstance(item, dict):
            kind = str(item.get("kind") or ("cell" if item.get("cell") else "text")).lower()
            if kind == "cell":
                sheet_name = str(item.get("sheet") or "").strip()
                coord = str(item.get("cell") or "").strip().upper()
                if sheet_name and coord:
                    cell_targets.add((sheet_name, coord))
            else:
                val = str(item.get("text") or "").strip()
                if val:
                    text_terms.append(val)
        elif isinstance(item, str):
            val = item.strip()
            if val:
                text_terms.append(val)
    unique_terms = sorted(dict.fromkeys(text_terms), key=len, reverse=True)
    return cell_targets, unique_terms


def redact_workbook(
    source: Path,
    entities: str,
    name: str,
    *,
    mode: str = "Automático",
    terms: list | str | None = None,
) -> Path:
    """Mask sensitive content in .xlsx automatically (regex + NLP + headers) or manually (cells/text)."""
    norm_mode = (mode or "Automático").strip()
    if norm_mode == "Manual":
        cell_targets, unique_terms = _parse_manual_excel_selections(terms)
        if not cell_targets and not unique_terms:
            raise ValueError("selecione ao menos uma célula ou trecho para anonimizar na planilha")

        wb = _open(source)
        redacted_count = 0
        try:
            for ws in wb.worksheets:
                sheet_title = ws.title
                for row in ws.iter_rows():
                    for cell in row:
                        val = cell.value
                        if (sheet_title, cell.coordinate.upper()) in cell_targets:
                            if val is not None:
                                txt_len = len(str(val))
                                cell.value = "█" * max(3, min(8, txt_len))
                                cell.number_format = "@"
                                cell.hyperlink = None
                                redacted_count += 1
                            if cell.comment and cell.comment.text:
                                cell.comment.text = "█" * max(3, min(8, len(cell.comment.text)))
                            continue
                        if unique_terms:
                            if isinstance(val, str) and val.strip() and not val.startswith("="):
                                spans = _find_manual_term_spans(val, unique_terms)
                                if spans:
                                    cell.value = _mask_spans(val, spans)
                                    cell.hyperlink = None
                                    redacted_count += 1
                            if cell.comment and cell.comment.text:
                                c_spans = _find_manual_term_spans(cell.comment.text, unique_terms)
                                if c_spans:
                                    cell.comment.text = _mask_spans(cell.comment.text, c_spans)
                                    redacted_count += 1

            if redacted_count == 0:
                raise ValueError("nenhuma célula ou trecho selecionado foi encontrado na planilha")
            return _save(wb, name)
        finally:
            wb.close()

    if norm_mode not in ("Automático", "Automática"):
        raise ValueError("modo de anonimização inválido")

    selected = anonymizer.parse_entity_selection(entities)
    if not selected:
        raise ValueError("selecione ao menos um tipo de dado para anonimizar")
    selected_set = set(selected)
    use_nlp = bool(selected_set & {"person", "address", "organization"})

    wb = _open(source)
    redacted_count = 0
    redact_cache: dict[tuple[str, str, bool, bool], str | None] = {}
    num_ctx_cache: dict[tuple[str, str], bool] = {}
    try:
        for ws in wb.worksheets:
            header_row_idx, col_hints = _detect_sheet_headers(ws)
            for r_idx, row in enumerate(ws.iter_rows(), start=1):
                for c_idx, cell in enumerate(row, start=1):
                    val = cell.value
                    if val is None or isinstance(val, bool):
                        continue
                    if isinstance(val, str) and val.startswith("="):
                        continue

                    col_header, hinted_cats = col_hints.get(c_idx, ("", frozenset()))
                    is_header_cell = r_idx == header_row_idx and c_idx in col_hints

                    if isinstance(val, (datetime, date, time)):
                        if isinstance(val, time):
                            if "time" in selected_set:
                                cell.value = "██:██"
                                cell.number_format = "@"
                                cell.hyperlink = None
                                redacted_count += 1
                        elif isinstance(val, datetime) and val.time() != time(0, 0) and "time" in selected_set and "birth_date" not in selected_set:
                            cell.value = f"{val.date().isoformat()} ██:██"
                            cell.number_format = "@"
                            cell.hyperlink = None
                            redacted_count += 1
                        elif "birth_date" in selected_set or ("time" in selected_set and isinstance(val, datetime) and val.time() != time(0, 0)):
                            cell.value = "██/██/████"
                            cell.number_format = "@"
                            cell.hyperlink = None
                            redacted_count += 1
                    elif isinstance(val, (int, float)):
                        if is_header_cell:
                            continue
                        num_str = str(int(val)) if isinstance(val, int) or float(val).is_integer() else str(val)
                        digits = _NON_DIGITS_RE.sub("", num_str)
                        matched_num: str | None = None
                        if "cpf" in selected_set and (("cpf" in hinted_cats and 8 <= len(digits) <= 11) or (len(digits) == 11 and anonymizer._valid_cpf(digits))):
                            matched_num = "███.███.███-██"
                        elif "cnpj" in selected_set and (("cnpj" in hinted_cats and 11 <= len(digits) <= 14) or (len(digits) == 14 and anonymizer._valid_cnpj(digits))):
                            matched_num = "██.███.███/████-██"
                        elif "phone" in selected_set and "phone" in hinted_cats and len(digits) >= 8:
                            matched_num = "(██) █████-████"
                        elif "address" in selected_set and "address" in hinted_cats and len(digits) in (7, 8):
                            matched_num = "█████-███"
                        elif "rg" in selected_set and "rg" in hinted_cats and len(digits) >= 5:
                            matched_num = "████████"
                        elif "identifier" in selected_set and "identifier" in hinted_cats:
                            matched_num = "██████"
                        elif "financial" in selected_set and "financial" in hinted_cats:
                            matched_num = "██████"
                        elif "numbers" in selected_set:
                            matched_num = "████"
                        elif col_header:
                            num_key = (col_header, num_str)
                            hit_ctx = num_ctx_cache.get(num_key)
                            if hit_ctx is None:
                                hit_ctx = bool(anonymizer.detect_sensitive_spans(f"{col_header}: {num_str}", selected, use_nlp=False))
                                num_ctx_cache[num_key] = hit_ctx
                            if hit_ctx:
                                matched_num = "██████"
                        if matched_num is not None:
                            cell.value = matched_num
                            cell.number_format = "@"
                            cell.hyperlink = None
                            redacted_count += 1
                    elif isinstance(val, str) and val.strip():
                        masked = _redact_string(
                            val,
                            selected_set,
                            selected,
                            col_header=col_header,
                            hinted_cats=hinted_cats,
                            is_header_cell=is_header_cell,
                            use_nlp=use_nlp,
                            cache=redact_cache,
                        )
                        if masked is not None and masked != val:
                            cell.value = masked
                            cell.hyperlink = None
                            redacted_count += 1

                    if cell.comment and cell.comment.text:
                        c_spans = anonymizer.detect_sensitive_spans(cell.comment.text, selected, use_nlp=use_nlp)
                        if c_spans:
                            cell.comment.text = _mask_spans(cell.comment.text, c_spans)
                            redacted_count += 1

        if redacted_count == 0:
            raise ValueError("nenhum dado sensível foi encontrado com os filtros selecionados")
        return _save(wb, name)
    finally:
        wb.close()


def extract_images(source: Path, folder_name: str, fmt: str = "png") -> Path:
    """Extract all embedded images from an .xlsx/.xlsm workbook into a folder."""
    wb = _open(source)
    try:
        blobs: list[bytes] = []
        for ws in wb.worksheets:
            for img in getattr(ws, "_images", ()):
                try:
                    data = img._data()
                except Exception:
                    continue
                if isinstance(data, (bytes, bytearray)) and data:
                    blobs.append(bytes(data))
        if not blobs:
            raise ValueError("a planilha não possui imagens incorporadas")
        return save_images(load_images(blobs), folder_name, fmt)
    finally:
        wb.close()
