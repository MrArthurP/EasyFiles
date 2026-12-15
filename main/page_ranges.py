"""Parse page selections such as "1, 2-3, 6" into 1-based page numbers."""

import re

PAGE_PATTERN_HELP = "Use números e intervalos separados por vírgula, ex.: 1, 2-3, 6"


def _bounds(part: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
    if not match:
        raise ValueError(f"trecho inválido: '{part}'. {PAGE_PATTERN_HELP}")
    start = int(match.group(1))
    return start, int(match.group(2) or start)


def parse_pages(spec: str, total: int) -> list[int]:
    """Return the selected pages, sorted; an empty spec means every page."""
    if not spec.strip():
        return list(range(1, total + 1))
    selected: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        start, end = _bounds(part)
        if start < 1 or end > total or start > end:
            raise ValueError(f"'{part}' está fora do intervalo de páginas 1 a {total}")
        selected.update(range(start, end + 1))
    return sorted(selected)


def parse_page_order(spec: str, total: int) -> list[int]:
    """Return the pages in the order written. Repeats are kept and "5-3" counts down."""
    if not spec.strip():
        raise ValueError(f"informe as páginas. {PAGE_PATTERN_HELP}")
    pages: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        start, end = _bounds(part)
        if not 1 <= start <= total or not 1 <= end <= total:
            raise ValueError(f"'{part}' está fora do intervalo de páginas 1 a {total}")
        step = 1 if start <= end else -1
        pages.extend(range(start, end + step, step))
    return pages
