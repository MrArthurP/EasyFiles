"""Parse page selections such as "1, 2-3, 6, f, l, o, e, 1-3o" into 1-based page numbers."""

import re

PAGE_PATTERN_HELP = (
    "Use números, intervalos (1-5), atalhos (f = primeira, l = última) "
    "ou pares/ímpares (e/o, ex.: 1-3o), separados por vírgula"
)

_DASH_TRANSLATION = str.maketrans({"–": "-", "—": "-", "−": "-"})
_TOKEN_RE = re.compile(r"^\s*(?P<start>\d+|[fFlL])(?:\s*-\s*(?P<end>\d+|[fFlL]))?\s*(?P<parity>[oOeE])?\s*$")


def _endpoint(token: str, total: int) -> int:
    lowered = token.lower()
    if lowered == "f":
        return 1
    if lowered == "l":
        return total
    return int(token)


def _expand_token(part: str, total: int, *, allow_descending: bool) -> list[int]:
    if not part:
        raise ValueError(f"trecho inválido: '{part}'. {PAGE_PATTERN_HELP}")
    lowered = part.lower()
    if lowered in ("o", "e"):
        if total < 1:
            raise ValueError(f"'{part}' está fora do intervalo de páginas 1 a {total}")
        want_odd = lowered == "o"
        return [number for number in range(1, total + 1) if (number % 2 == 1) == want_odd]

    match = _TOKEN_RE.fullmatch(part)
    if not match:
        raise ValueError(f"trecho inválido: '{part}'. {PAGE_PATTERN_HELP}")

    start = _endpoint(match.group("start"), total)
    end_raw = match.group("end")
    end = _endpoint(end_raw, total) if end_raw is not None else start
    parity = (match.group("parity") or "").lower()

    if start < 1 or end < 1 or start > total or end > total or (not allow_descending and start > end):
        raise ValueError(f"'{part}' está fora do intervalo de páginas 1 a {total}")

    step = 1 if start <= end else -1
    numbers = list(range(start, end + step, step))
    if parity:
        want_odd = parity == "o"
        numbers = [number for number in numbers if (number % 2 == 1) == want_odd]
    return numbers


_RANGE_SPLIT_RE = re.compile(r"[,;]")


def _split_parts(spec: str) -> list[str]:
    normalized = spec.translate(_DASH_TRANSLATION)
    return [part.strip() for part in _RANGE_SPLIT_RE.split(normalized)]


def parse_pages(spec: str, total: int) -> list[int]:
    """Return the selected pages, sorted; an empty spec means every page."""
    if not spec.strip():
        return list(range(1, total + 1))
    selected: set[int] = set()
    for part in _split_parts(spec):
        selected.update(_expand_token(part, total, allow_descending=False))
    if not selected:
        raise ValueError("nenhuma página correspondeu ao filtro informado")
    return sorted(selected)


def parse_page_order(spec: str, total: int) -> list[int]:
    """Return the pages in the order written. Repeats are kept and "5-3" counts down."""
    if not spec.strip():
        raise ValueError(f"informe as páginas. {PAGE_PATTERN_HELP}")
    pages: list[int] = []
    for part in _split_parts(spec):
        pages.extend(_expand_token(part, total, allow_descending=True))
    if not pages:
        raise ValueError("nenhuma página correspondeu ao filtro informado")
    return pages
