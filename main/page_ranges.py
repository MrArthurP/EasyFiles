"""Parse page selections such as "1, 2-3, 6" into sorted 1-based page numbers."""

import re

PAGE_PATTERN_HELP = "Use números e intervalos separados por vírgula, ex.: 1, 2-3, 6"


def parse_pages(spec: str, total: int) -> list[int]:
    """Return the selected pages; an empty spec means every page."""
    if not spec.strip():
        return list(range(1, total + 1))
    selected: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        match = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
        if not match:
            raise ValueError(f"trecho inválido: '{part}'. {PAGE_PATTERN_HELP}")
        start = int(match.group(1))
        end = int(match.group(2) or start)
        if start < 1 or end > total or start > end:
            raise ValueError(f"'{part}' está fora do intervalo de páginas 1 a {total}")
        selected.update(range(start, end + 1))
    return sorted(selected)
