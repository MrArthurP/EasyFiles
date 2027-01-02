"""Extract bibliographic references from PDF, Word, TXT, Markdown and HTML files.

Supports layout-aware reading order (1 column, 2 columns or auto-detected),
reference style detection (ABNT, APA, IEEE, Vancouver, Chicago or auto), and
export to .bib, .txt, .ris, .xml (MODS), .nbib (PubMed/MEDLINE), .rdf (Zotero),
.enw (EndNote) and properly formatted .docx (Word).
"""

from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from downloads import output_file, with_extension

REFERENCE_FORMATS: tuple[str, ...] = ("bib", "txt", "ris", "xml", "nbib", "rdf", "enw", "docx")
REFERENCE_STYLES: tuple[str, ...] = ("Automático", "ABNT", "APA", "IEEE", "Vancouver", "Chicago")
REFERENCE_LAYOUTS: tuple[str, ...] = ("Automático", "1 coluna", "2 colunas")

REFERENCE_STYLE_HELP = (
    "Automático detecta o padrão predominante (ABNT, APA, IEEE, Vancouver ou Chicago).\n"
    "Você também pode forçar o estilo para melhorar a separação e a formatação no Word."
)
REFERENCE_LAYOUT_HELP = (
    "Automático detecta se o PDF está em 1 ou 2 colunas e lê cada coluna na ordem correta.\n"
    "Use 2 colunas para artigos científicos em coluna dupla caso a detecção automática falhe."
)
REFERENCE_FORMAT_HELP = (
    "bib (BibTeX), ris, enw (EndNote), nbib (PubMed), xml (MODS), rdf (Zotero),\n"
    "txt (texto simples) ou docx (Word formatado conforme o estilo)."
)

# Pre-compiled regexes (module-level per project standards).
_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HYPHEN_WRAP_RE = re.compile(r"([A-Za-zÀ-ÿ])-\n([a-zà-ÿ])")
_DOT_LEADER_RE = re.compile(r"\.{3,}\s*\d+\s*$")
_TOC_PAGE_TAIL_RE = re.compile(r"\s{3,}\d+\s*$")
_REF_HEADING_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)*|[IVX]+)[.)\-–—]?\s*)?"
    r"(?:refer[eê]ncias(?:\s+bibliogr[aá]ficas)?|bibliografia|"
    r"references(?:\s+cited)?|bibliography|works\s+cited|literature\s+cited|"
    r"cited\s+literature|referencias(?:\s+bibliogr[aá]ficas)?)\s*:?\s*$",
    re.IGNORECASE,
)
_POST_SECTION_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)*|[IVX]+)[.)\-–—]?\s*)?"
    r"(?:(?:ap[eê]ndices?|anexos?|appendix|appendices)(?:\s+[A-Z0-9]+)?|"
    r"supplementary\s+(?:material|information|data)|"
    r"about\s+the\s+authors?|author\s+biograph(?:y|ies)|sobre\s+os?\s+autor(?:es)?|"
    r"notas?\s+sobre\s+os?\s+autor(?:es)?|[ií]ndice(?:\s+remissivo)?|index|glossary|gloss[aá]rio|"
    r"vita|curriculum\s+vitae)(?:\s*[:\-–—].*)?$",
    re.IGNORECASE,
)
_BARE_PAGE_NUM_RE = re.compile(r"^\s*\d{1,4}\s*$")
_IEEE_START_RE = re.compile(r"^\s*\[(\d{1,4})\]\s*(.+)")
_VANCOUVER_START_RE = re.compile(r"^\s*(\d{1,4})[.)]\s+(.+)")
_REPEATED_AUTHOR_RE = re.compile(r"^\s*(?:_{3,}|—{2,}|-{3,}|–{2,})\s*[.,]?\s*(.+)$")
_ABNT_START_RE = re.compile(
    r"^\s*(?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-ZÁÉÍÓÚÂÊÔÃÕÇ'’\-]{1,}(?:\s+(?:DE|DA|DO|DOS|DAS|VAN|VON|LA|DEL|DI|E|JR\.?|FILHO|NETO))*"
    r"(?:\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-ZÁÉÍÓÚÂÊÔÃÕÇ'’\-]+)?\s*,\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ]"
    r"|[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{3,}(?:\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,})*\.\s+)"
)
_APA_START_RE = re.compile(
    r"^\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÀ-ÿ'’\-]+(?:\s+(?:de|da|do|dos|das|van|von|la|del|di))?"
    r"\s*,\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ]\."
)
_APA_YEAR_RE = re.compile(r"\(\s*((?:19|20)\d{2}[a-z]?|n\.?\s*d\.?|s\.?\s*d\.?)\s*[,)]", re.IGNORECASE)
_CHICAGO_START_RE = re.compile(
    r"^\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÀ-ÿ'’\-]+\s*,\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÀ-ÿ'’\-]+"
)
_YEAR_RE = re.compile(r"\b((?:18|19|20)\d{2})([a-z])?\b")
_DOI_RE = re.compile(r"(?:https?://(?:dx\.)?doi\.org/|doi\s*:?\s*)(10\.\d{4,9}/[^\s,;>\]\)]+)", re.IGNORECASE)
_URL_RE = re.compile(r"(https?://[^\s<>\]]+)", re.IGNORECASE)
_ISBN_RE = re.compile(r"ISBN(?:-1[03])?\s*:?\s*([0-9Xx\- ]{10,19})", re.IGNORECASE)
_ISSN_RE = re.compile(r"ISSN\s*:?\s*(\d{4}-\d{3}[\dXx])", re.IGNORECASE)
_PMID_RE = re.compile(r"PMID\s*:?\s*(\d{5,10})", re.IGNORECASE)
_ACCESSED_RE = re.compile(
    r"(?:Acesso\s+em|Retrieved(?:\s+from)?|Accessed|Consultado\s+em)\s*:?\s*([^.;\n]+)",
    re.IGNORECASE,
)
_ABNT_AVAIL_RE = re.compile(r"Dispon[ií]vel\s+em\s*:?\s*<?([^\s>]+)>?", re.IGNORECASE)
_VOL_ISSUE_PAGES_RE = re.compile(
    r"(?:\b(?:vol?|v)\.?\s*(\d+))(?:\s*,?\s*(?:no?|num|n[º°]?)\.?\s*([0-9A-Za-z\-]+))?"
    r"(?:\s*,?\s*(?:pp?\.?|p[áa]g\.?)\s*(\d+\s*[–\-—]\s*\d+|\d+))?",
    re.IGNORECASE,
)
_PAREN_VOL_ISSUE_RE = re.compile(
    r"\b(\d{1,4})\s*\(\s*([0-9A-Za-z\-]+)\s*\)\s*(?:[:,]\s*(?:pp?\.\s*)?(\d+\s*[–\-—]\s*\d+|\d+))?"
)
_PAGES_RE = re.compile(r"(?:\bpp?\.?\s*)(\d{1,5}\s*[–\-—]\s*\d{1,5}|\d{1,5})\b", re.IGNORECASE)
_QUOTED_TITLE_RE = re.compile(r'[“"]([^”"]{8,})[”"]')
_ITALIC_MARKER_RE = re.compile(r"\*([^*]{3,})\*")
_ET_AL_RE = re.compile(r"\bet\s+al\.?", re.IGNORECASE)
_CITY_PUB_RE = re.compile(r"([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÀ-ÿ\s.\-]{1,35})\s*:\s*([^,.;\n]{2,60})")
_WORD_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_ABNT_SEP_AUTHORS_RE = re.compile(r"\s*;\s*")
_BARE_YEAR_START_RE = re.compile(r"^\d{4}\b")
_INITIAL_START_RE = re.compile(r"^[A-ZÁÉÍÓÚÂÊÔÃÕÇ]\.")
_ABBREV_TAIL_RE = re.compile(r"(?:\b[A-Z]|\bp|\bpp|\bvol|\bno|\bed|\bal|\bv|\bn)\.$", re.IGNORECASE)
_SENT_END_RE = re.compile(r"[.?!>)]$")
_DOT_SPACE_RE = re.compile(r"\.\s+")
_ET_AL_START_RE = re.compile(r"^(?:et\s+al)", re.IGNORECASE)
_INITIAL_END_RE = re.compile(r"(?:\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ]|,\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ])$")
_YEAR_TAIL_RE = re.compile(r",?\s*(?:19|20)\d{2}.*$")
_NON_ALPHA_START_RE = re.compile(r"^[^A-Za-zÀ-ÿ0-9]+")

_THESIS_KEYWORDS = ("dissertação", "dissertacao", "tese", "thesis", "dissertation", "monografia", "mestrado", "doutorado", "ph.d")
_CONF_KEYWORDS = ("proceedings", "anais", "conference", "symposium", "workshop", "congresso", "simposio", "simpósio", "proc.")
_BOOK_KEYWORDS = ("editora", "edition", "ed.", "press", "publisher", "isbn", "capítulo", "chapter")
_JOURNAL_KEYWORDS = ("journal", "revista", "review", "letters", "transactions", "annals", "bulletin", "boletim", "cadernos")
_REF_AVAIL_STRIP_RE = re.compile(r"Dispon[ií]vel\s+em\s*:?\s*<?\S+>?", flags=re.IGNORECASE)
_REF_ACCESS_TAIL_RE = re.compile(r"(?:Acesso\s+em|Retrieved(?:\s+from)?|Accessed)\s*:?.*$", flags=re.IGNORECASE)
_REF_DOI_URL_RE = re.compile(r"(?:https?://(?:dx\.)?doi\.org/|doi\s*:?\s*)10\.\d{4,9}/\S+", flags=re.IGNORECASE)
_REF_WS_COLLAPSE_RE = re.compile(r"\s+")
_REF_YEAR_HEAD_RE = re.compile(r"^\d{4}")
_IEEE_AUTH_SPLIT_RE = re.compile(r",\s+and\s+|\band\b|,")
_APA_AUTH_SPLIT_RE = re.compile(r",\s*(?:and\s+)?")
_GEN_AUTH_SPLIT_RE = re.compile(
    r";|\band\b|,\s*(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-zà-ÿ]+,\s|[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÀ-ÿ\-]+\s+[A-Z]{1,3}\b)"
)
_APA_CONT_SPLIT_RE = re.compile(r",\s*\d+\s*\(|,\s*vol\.|,\s*pp?\.")
_IEEE_CONT_SPLIT_RE = re.compile(r",\s*(?:vol\.|no\.|pp?\.|(?:19|20)\d{2})")

_MONTH_MAP = {
    "jan": "01", "fev": "02", "feb": "02", "mar": "03", "abr": "04", "apr": "04",
    "mai": "05", "may": "05", "jun": "06", "jul": "07", "ago": "08", "aug": "08",
    "set": "09", "sep": "09", "out": "10", "oct": "10", "nov": "11", "dez": "12", "dec": "12",
}


@dataclass
class ReferenceEntry:
    index: int
    raw: str
    style: str = "ABNT"
    entry_type: str = "misc"
    authors: list[str] = field(default_factory=list)
    year: str = ""
    title: str = ""
    container: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    publisher: str = ""
    address: str = ""
    doi: str = ""
    url: str = ""
    isbn: str = ""
    issn: str = ""
    pmid: str = ""
    accessed: str = ""
    citation_key: str = ""
    italic_span: str = ""


def _clean_xml(value: str) -> str:
    return _XML_CTRL_RE.sub("", value or "")


def _read_text_with_fallback(source: Path) -> str:
    raw = source.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


class _PlainHtmlTextParser(HTMLParser):
    _BLOCK_TAGS = frozenset({"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"})
    _SKIP_TAGS = frozenset({"script", "style", "head", "noscript", "svg"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip += 1
        elif self._skip == 0 and t in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip > 0:
            self._skip -= 1
        elif self._skip == 0 and t in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip == 0 and data:
            self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def _page_blocks_in_reading_order(page, layout: str) -> list[str]:
    """Return text lines of a PyMuPDF page respecting 1- or 2-column reading order."""
    page_w = float(page.rect.width or 1.0)
    page_h = float(page.rect.height or 1.0)
    data = page.get_text("dict")
    raw_blocks: list[tuple[float, float, float, float, str]] = []

    for blk in data.get("blocks", []):
        if blk.get("type") != 0:
            continue
        x0, y0, x1, y1 = (float(v) for v in blk.get("bbox", (0, 0, 0, 0)))
        lines_out: list[str] = []
        for line in blk.get("lines", []):
            segs: list[str] = []
            for span in line.get("spans", []):
                txt = span.get("text", "")
                if not txt:
                    continue
                flags = int(span.get("flags", 0))
                font_low = str(span.get("font", "")).lower()
                is_italic = bool(flags & 2) or "italic" in font_low or "oblique" in font_low
                if is_italic and len(txt.strip()) >= 3:
                    stripped = txt.strip()
                    lead = txt[: len(txt) - len(txt.lstrip())]
                    trail = txt[len(txt.rstrip()) :]
                    segs.append(f"{lead}*{stripped}*{trail}")
                else:
                    segs.append(txt)
            joined = "".join(segs).strip()
            if joined:
                lines_out.append(joined)
        if not lines_out:
            continue
        block_text = "\n".join(lines_out)
        # Drop bare page numbers in top/bottom 5% margins.
        if (y1 < page_h * 0.06 or y0 > page_h * 0.94) and _BARE_PAGE_NUM_RE.match(block_text):
            continue
        raw_blocks.append((x0, y0, x1, y1, block_text))

    if not raw_blocks:
        return []

    is_two_col = False
    if layout == "2 colunas":
        is_two_col = True
    elif layout == "Automático":
        mid = page_w * 0.5
        narrow = [b for b in raw_blocks if (b[2] - b[0]) < page_w * 0.58]
        left_b = [b for b in narrow if b[2] <= page_w * 0.54 and (b[0] + b[2]) / 2.0 < mid * 0.96]
        right_b = [b for b in narrow if b[0] >= page_w * 0.46 and (b[0] + b[2]) / 2.0 > mid * 1.04]
        if len(left_b) >= 2 and len(right_b) >= 2:
            left_y = (min(b[1] for b in left_b), max(b[3] for b in left_b))
            right_y = (min(b[1] for b in right_b), max(b[3] for b in right_b))
            overlap = min(left_y[1], right_y[1]) - max(left_y[0], right_y[0])
            if overlap > max(24.0, page_h * 0.05):
                is_two_col = True

    if not is_two_col:
        raw_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
        lines: list[str] = []
        for _x0, _y0, _x1, _y1, txt in raw_blocks:
            lines.extend(txt.split("\n"))
            lines.append("")
        return lines

    # Two-column reading order: group full-width headers/dividers, reading left column then right column between them.
    wide_blocks = sorted(
        [b for b in raw_blocks if (b[2] - b[0]) >= page_w * 0.58],
        key=lambda b: b[1],
    )
    narrow_blocks = [b for b in raw_blocks if (b[2] - b[0]) < page_w * 0.58]
    mid = page_w * 0.5

    def _emit_band(band_blocks: list[tuple[float, float, float, float, str]]) -> list[str]:
        left_col = sorted([b for b in band_blocks if (b[0] + b[2]) / 2.0 <= mid], key=lambda b: (b[1], b[0]))
        right_col = sorted([b for b in band_blocks if (b[0] + b[2]) / 2.0 > mid], key=lambda b: (b[1], b[0]))
        out: list[str] = []
        for _x0, _y0, _x1, _y1, txt in left_col + right_col:
            out.extend(txt.split("\n"))
            out.append("")
        return out

    lines = []
    prev_y = -1.0
    for wb in wide_blocks:
        band = [b for b in narrow_blocks if prev_y <= (b[1] + b[3]) / 2.0 < wb[1]]
        lines.extend(_emit_band(band))
        lines.extend(wb[4].split("\n"))
        lines.append("")
        prev_y = wb[3]
    tail = [b for b in narrow_blocks if (b[1] + b[3]) / 2.0 >= prev_y]
    lines.extend(_emit_band(tail))
    return lines


def extract_document_lines(source: Path, layout: str = "Automático") -> list[str]:
    """Read lines from PDF, DOCX, HTML, MD or TXT preserving structure and PDF columns."""
    suffix = source.suffix.lower()
    if suffix == ".pdf":
        import pymupdf

        lines: list[str] = []
        with pymupdf.open(source) as doc:
            for page in doc:
                lines.extend(_page_blocks_in_reading_order(page, layout))
        return lines

    if suffix == ".docx":
        from docx import Document

        doc = Document(source)
        lines = []
        for para in doc.paragraphs:
            parts: list[str] = []
            for run in para.runs:
                txt = run.text
                if not txt:
                    continue
                if run.italic and len(txt.strip()) >= 3:
                    stripped = txt.strip()
                    lead = txt[: len(txt) - len(txt.lstrip())]
                    trail = txt[len(txt.rstrip()) :]
                    parts.append(f"{lead}*{stripped}*{trail}")
                else:
                    parts.append(txt)
            line = "".join(parts).strip()
            lines.append(line)
        return lines

    text = _read_text_with_fallback(source)
    if suffix in (".html", ".htm"):
        parser = _PlainHtmlTextParser()
        parser.feed(text)
        parser.close()
        text = parser.get_text()
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _strip_italic_markers(text: str) -> str:
    return text.replace("*", "")


def _extract_reference_section_lines(lines: list[str]) -> list[str]:
    """Locate the references section (last real heading) and slice up to any post-section."""
    heading_indices: list[int] = []
    for idx, line in enumerate(lines):
        plain = _strip_italic_markers(line).strip()
        if not plain or len(plain) > 65:
            continue
        if _DOT_LEADER_RE.search(plain) or _TOC_PAGE_TAIL_RE.search(plain):
            continue
        if _REF_HEADING_RE.match(plain):
            heading_indices.append(idx)

    if heading_indices:
        start = heading_indices[-1] + 1
        end = len(lines)
        for idx in range(start, len(lines)):
            plain = _strip_italic_markers(lines[idx]).strip()
            if plain and len(plain) <= 70 and _POST_SECTION_RE.match(plain):
                end = idx
                break
        section = lines[start:end]
        if any(_strip_italic_markers(ln).strip() for ln in section):
            return section

    # Fallback: scan the last 40% of the document for consecutive reference-like lines.
    cutoff = int(len(lines) * 0.6)
    tail = lines[cutoff:]
    ref_like = [
        i for i, ln in enumerate(tail)
        if (_IEEE_START_RE.match(_strip_italic_markers(ln)) or _ABNT_START_RE.match(_strip_italic_markers(ln)) or (_APA_START_RE.match(_strip_italic_markers(ln)) and _APA_YEAR_RE.search(_strip_italic_markers(ln))))
    ]
    if len(ref_like) >= 2:
        return tail[ref_like[0] :]

    raise ValueError("nenhuma seção de referências encontrada neste arquivo")


def detect_reference_style(section_lines: list[str]) -> str:
    """Heuristically classify the dominant reference style in the extracted section."""
    non_empty = [_strip_italic_markers(ln).strip() for ln in section_lines if _strip_italic_markers(ln).strip()]
    scores = {"IEEE": 0, "Vancouver": 0, "ABNT": 0, "APA": 0, "Chicago": 0}
    for ln in non_empty:
        if _IEEE_START_RE.match(ln):
            scores["IEEE"] += 3
        elif _VANCOUVER_START_RE.match(ln) and not _BARE_YEAR_START_RE.match(ln):
            scores["Vancouver"] += 2
        if _ABNT_START_RE.match(ln):
            scores["ABNT"] += 3
        if "disponível em:" in ln.lower() or "acesso em:" in ln.lower():
            scores["ABNT"] += 2
        if _APA_START_RE.match(ln) and _APA_YEAR_RE.search(ln):
            scores["APA"] += 3
        elif _APA_START_RE.match(ln):
            scores["APA"] += 1
        if _CHICAGO_START_RE.match(ln) and not _APA_YEAR_RE.search(ln) and _YEAR_RE.search(ln):
            scores["Chicago"] += 2

    best_style = max(scores, key=lambda k: scores[k])
    return best_style if scores[best_style] > 0 else "ABNT"


def _normalize_entry_text(raw_lines: list[str]) -> tuple[str, str]:
    joined = "\n".join(ln.strip() for ln in raw_lines if ln.strip())
    joined = _HYPHEN_WRAP_RE.sub(r"\1\2", joined)
    joined = _REF_WS_COLLAPSE_RE.sub(" ", joined).strip()
    italic_match = _ITALIC_MARKER_RE.search(joined)
    italic_span = italic_match.group(1).strip() if italic_match else ""
    plain = _strip_italic_markers(joined)
    plain = _REF_WS_COLLAPSE_RE.sub(" ", plain).strip()
    return plain, italic_span


def _looks_like_entry_start(line: str, style: str, expected_num: int) -> bool:
    plain = _strip_italic_markers(line).strip()
    if not plain:
        return False
    if style == "IEEE":
        m = _IEEE_START_RE.match(plain)
        return bool(m) and int(m.group(1)) >= 1
    if style == "Vancouver":
        m = _VANCOUVER_START_RE.match(plain)
        if not m:
            return False
        num = int(m.group(1))
        return num == expected_num or (expected_num == 1 and num == 1) or (num == expected_num + 1)
    if _REPEATED_AUTHOR_RE.match(plain):
        return True
    if style == "ABNT":
        return bool(_ABNT_START_RE.match(plain))
    if style == "APA":
        return bool(_APA_START_RE.match(plain))
    if style == "Chicago":
        return bool(_CHICAGO_START_RE.match(plain) or _APA_START_RE.match(plain))
    return bool(_IEEE_START_RE.match(plain) or _ABNT_START_RE.match(plain) or _APA_START_RE.match(plain))


def split_reference_entries(section_lines: list[str], style: str) -> list[tuple[str, str]]:
    """Split raw section lines into individual (plain_text, first_italic_span) entries."""
    # Preserve blank-line paragraph grouping if the document uses blank lines cleanly between references.
    cleaned_lines = [ln.rstrip() for ln in section_lines]
    lo, hi = 0, len(cleaned_lines)
    while lo < hi and not _strip_italic_markers(cleaned_lines[lo]).strip():
        lo += 1
    while hi > lo and not _strip_italic_markers(cleaned_lines[hi - 1]).strip():
        hi -= 1
    cleaned_lines = cleaned_lines[lo:hi]
    if not cleaned_lines:
        return []

    non_empty_count = sum(1 for ln in cleaned_lines if _strip_italic_markers(ln).strip())
    blank_count = sum(1 for ln in cleaned_lines if not _strip_italic_markers(ln).strip())

    entries_raw: list[list[str]] = []
    if style in ("IEEE", "Vancouver"):
        current: list[str] = []
        expected = 1
        for ln in cleaned_lines:
            plain = _strip_italic_markers(ln).strip()
            if not plain:
                continue
            if _looks_like_entry_start(ln, style, expected):
                if current:
                    entries_raw.append(current)
                current = [ln]
                m = _IEEE_START_RE.match(plain) if style == "IEEE" else _VANCOUVER_START_RE.match(plain)
                if m:
                    expected = int(m.group(1)) + 1
            else:
                if current:
                    current.append(ln)
                else:
                    current = [ln]
        if current:
            entries_raw.append(current)
    elif blank_count >= 1 and blank_count < non_empty_count:
        # Check if blank-separated blocks actually hold multiple references inside one block.
        blocks: list[list[str]] = []
        cur_blk: list[str] = []
        for ln in cleaned_lines:
            if not _strip_italic_markers(ln).strip():
                if cur_blk:
                    blocks.append(cur_blk)
                    cur_blk = []
            else:
                cur_blk.append(ln)
        if cur_blk:
            blocks.append(cur_blk)

        for blk in blocks:
            # Split inside a block if subsequent lines clearly start a new entry.
            cur: list[str] = []
            for ln in blk:
                plain = _strip_italic_markers(ln).strip()
                prev_plain = _strip_italic_markers(cur[-1]).strip() if cur else ""
                prev_ended = bool(
                    prev_plain and (
                        _SENT_END_RE.search(prev_plain)
                        or _DOI_RE.search(prev_plain)
                        or _URL_RE.search(prev_plain)
                    )
                )
                if cur and prev_ended and _looks_like_entry_start(ln, style, 1):
                    # Avoid splitting mid-reference after short initials like "J." or "p."
                    if not _ABBREV_TAIL_RE.search(prev_plain):
                        entries_raw.append(cur)
                        cur = [ln]
                        continue
                cur.append(ln)
            if cur:
                entries_raw.append(cur)
    else:
        current = []
        for ln in cleaned_lines:
            if not _strip_italic_markers(ln).strip():
                continue
            prev_plain = _strip_italic_markers(current[-1]).strip() if current else ""
            prev_ended = bool(
                prev_plain and (
                    _SENT_END_RE.search(prev_plain)
                    or _DOI_RE.search(prev_plain)
                    or _URL_RE.search(prev_plain)
                )
            )
            if current and prev_ended and _looks_like_entry_start(ln, style, 1):
                entries_raw.append(current)
                current = [ln]
            else:
                current.append(ln)
        if current:
            entries_raw.append(current)

    normalized: list[tuple[str, str]] = []
    for raw_lines in entries_raw:
        plain, italic_span = _normalize_entry_text(raw_lines)
        if len(plain) >= 15:
            normalized.append((plain, italic_span))
    return normalized


def _parse_authors(chunk: str, style: str) -> list[str]:
    text = chunk.strip().strip(".,;:")
    if not text:
        return []
    text = _ET_AL_RE.sub("", text).strip().strip(".,;:")
    if style == "ABNT" or ";" in text:
        parts = [p.strip().strip(".,") for p in _ABNT_SEP_AUTHORS_RE.split(text) if p.strip().strip(".,")]
        if parts:
            return parts[:20]
    if " & " in text:
        text = text.replace(" & ", ", and ")
    elif " and " in text:
        text = text.replace(" and ", ", and ")
    if style == "IEEE":
        parts = [p.strip().strip(".,") for p in _IEEE_AUTH_SPLIT_RE.split(text) if p.strip().strip(".,")]
        return [p for p in parts if len(p) >= 2][:20]
    if style == "APA":
        # Pairs like "Smith, J. A., Doe, R. B."
        tokens = [t.strip() for t in _APA_AUTH_SPLIT_RE.split(text) if t.strip()]
        authors: list[str] = []
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if i + 1 < len(tokens) and _INITIAL_START_RE.match(tokens[i + 1]):
                authors.append(f"{tok}, {tokens[i + 1]}")
                i += 2
            else:
                authors.append(tok)
                i += 1
        return [a for a in authors if len(a) >= 2][:20]
    # Generic fallback (Vancouver/Chicago)
    parts = [p.strip().strip(".,") for p in _GEN_AUTH_SPLIT_RE.split(text) if p.strip().strip(".,")]
    return [p for p in parts if len(p) >= 2][:20]


def _make_citation_key(authors: list[str], year: str, index: int, used: set[str]) -> str:
    surname = "ref"
    if authors:
        first = authors[0].split(",", 1)[0].strip()
        ascii_s = unicodedata.normalize("NFKD", first).encode("ascii", "ignore").decode("ascii").lower()
        cleaned = _WORD_ALNUM_RE.sub("", ascii_s)
        if cleaned:
            surname = cleaned[:18]
    yr = year[:4] if year else str(index)
    base = f"{surname}{yr}"
    key = base
    suffix_idx = 0
    while key in used:
        key = f"{base}{chr(ord('a') + (suffix_idx % 26))}"
        suffix_idx += 1
    used.add(key)
    return key


def parse_reference_entry(
    index: int,
    raw: str,
    italic_span: str,
    style: str,
    prev_authors: list[str],
    used_keys: set[str],
) -> ReferenceEntry:
    """Parse a raw reference string into structured bibliographic metadata."""
    text = raw.strip()
    body = text

    if style == "IEEE":
        m = _IEEE_START_RE.match(body)
        if m:
            body = m.group(2).strip()
    elif style == "Vancouver":
        m = _VANCOUVER_START_RE.match(body)
        if m:
            body = m.group(2).strip()

    repeated = _REPEATED_AUTHOR_RE.match(body)
    inherited_authors: list[str] = []
    if repeated and prev_authors:
        inherited_authors = list(prev_authors)
        body = repeated.group(1).strip()

    # Extract identifiers & URLs first so they don't confuse title/year heuristics.
    doi = ""
    m_doi = _DOI_RE.search(body)
    if m_doi:
        doi = m_doi.group(1).rstrip(".")

    url = ""
    m_avail = _ABNT_AVAIL_RE.search(body)
    if m_avail:
        url = m_avail.group(1).rstrip(".,;>")
    else:
        for m_url in _URL_RE.finditer(body):
            cand = m_url.group(1).rstrip(".,;>)")
            if "doi.org/" not in cand.lower():
                url = cand
                break

    isbn = ""
    m_isbn = _ISBN_RE.search(body)
    if m_isbn:
        isbn = m_isbn.group(1).strip().rstrip(".,;")

    issn = ""
    m_issn = _ISSN_RE.search(body)
    if m_issn:
        issn = m_issn.group(1).strip()

    pmid = ""
    m_pmid = _PMID_RE.search(body)
    if m_pmid:
        pmid = m_pmid.group(1).strip()

    accessed = ""
    m_acc = _ACCESSED_RE.search(body)
    if m_acc:
        accessed = m_acc.group(1).strip()

    # Remove trailing URL / access / DOI clauses for cleaner core parsing.
    core = body
    core = _REF_AVAIL_STRIP_RE.sub("", core)
    core = _REF_ACCESS_TAIL_RE.sub("", core)
    core = _REF_DOI_URL_RE.sub("", core)
    core = _REF_WS_COLLAPSE_RE.sub(" ", core).strip().rstrip(".")

    # Year
    year = ""
    m_apa_y = _APA_YEAR_RE.search(core)
    if m_apa_y and style in ("APA", "Chicago", "ABNT"):
        y_raw = m_apa_y.group(1).strip()
        if _REF_YEAR_HEAD_RE.match(y_raw):
            year = y_raw[:4]
    if not year:
        years = [m.group(1) for m in _YEAR_RE.finditer(core)]
        if years:
            year = years[-1]

    # Volume / Issue / Pages
    volume = issue = pages = ""
    m_vip = _VOL_ISSUE_PAGES_RE.search(core)
    if m_vip:
        volume = m_vip.group(1) or ""
        issue = m_vip.group(2) or ""
        pages = (m_vip.group(3) or "").replace("–", "-").replace("—", "-").replace(" ", "")
    if not volume:
        m_pvi = _PAREN_VOL_ISSUE_RE.search(core)
        if m_pvi:
            volume = m_pvi.group(1) or ""
            issue = m_pvi.group(2) or ""
            if m_pvi.group(3):
                pages = m_pvi.group(3).replace("–", "-").replace("—", "-").replace(" ", "")
    if not pages:
        m_pg = _PAGES_RE.search(core)
        if m_pg:
            pages = m_pg.group(1).replace("–", "-").replace("—", "-").replace(" ", "")

    # Authors / Title / Container splitting by style
    authors: list[str] = list(inherited_authors)
    title = ""
    container = ""
    publisher = ""
    address = ""

    if style == "APA" and m_apa_y:
        if not authors:
            authors = _parse_authors(core[: m_apa_y.start()], style)
        after = core[m_apa_y.end() :].strip().lstrip(". ")
        parts = [p.strip() for p in _DOT_SPACE_RE.split(after, maxsplit=2) if p.strip()]
        if parts:
            title = parts[0].rstrip(".")
        if len(parts) >= 2:
            cont_seg = _APA_CONT_SPLIT_RE.split(parts[1], maxsplit=1)[0].strip().rstrip(".,")
            container = cont_seg
    elif style == "IEEE":
        m_q = _QUOTED_TITLE_RE.search(core)
        if m_q:
            if not authors:
                authors = _parse_authors(core[: m_q.start()].rstrip(" ,"), style)
            title = m_q.group(1).strip().rstrip(",.")
            rest = core[m_q.end() :].strip().lstrip(", ")
            cont_seg = _IEEE_CONT_SPLIT_RE.split(rest, maxsplit=1)[0].strip().rstrip(",.")
            container = cont_seg
        else:
            parts = [p.strip() for p in _DOT_SPACE_RE.split(core, maxsplit=2) if p.strip()]
            if len(parts) >= 2:
                if not authors:
                    authors = _parse_authors(parts[0], style)
                title = parts[1].rstrip(".")
                if len(parts) >= 3:
                    container = parts[2].split(",", 1)[0].strip()
    else:
        # ABNT / Vancouver / Chicago
        if inherited_authors:
            segments = [s.strip() for s in _DOT_SPACE_RE.split(core) if s.strip()]
            if segments:
                title = segments[0]
            rest_segments = segments[1:]
        else:
            # Find the end of the author list (first ". " followed by a title word, not an initial).
            auth_end = None
            for m_sep in _DOT_SPACE_RE.finditer(core):
                before = core[: m_sep.start()]
                after_chr = core[m_sep.end() : m_sep.end() + 1]
                # Skip single-letter initials like "J. A."
                if _INITIAL_END_RE.search(before) and (
                    m_sep.start() < 25 or _INITIAL_START_RE.match(core[m_sep.end() :])
                ):
                    continue
                if _ET_AL_START_RE.match(core[m_sep.end() :]):
                    continue
                if after_chr.isupper() or after_chr.isdigit() or after_chr in ('"', "“", "'"):
                    auth_end = m_sep
                    break
            if auth_end is not None:
                authors = _parse_authors(core[: auth_end.start()], style)
                rest = core[auth_end.end() :].strip()
                segments = [s.strip() for s in _DOT_SPACE_RE.split(rest) if s.strip()]
            else:
                segments = [s.strip() for s in _DOT_SPACE_RE.split(core) if s.strip()]
                if len(segments) >= 2:
                    authors = _parse_authors(segments[0], style)
                    segments = segments[1:]
            if segments:
                title = segments[0].rstrip(".")
            rest_segments = segments[1:]

        if rest_segments:
            cand = rest_segments[0].strip()
            # In ABNT/Chicago, "City: Publisher, Year" vs journal name
            m_cp = _CITY_PUB_RE.search(cand)
            if m_cp and not volume and not issue:
                address = m_cp.group(1).strip()
                publisher = _YEAR_TAIL_RE.sub("", m_cp.group(2)).strip()
            else:
                container = re.split(r",\s*(?:v\.|vol\.|n\.|no\.|p\.|pp\.|\d+\s*\()", cand, maxsplit=1)[0].strip().rstrip(".,")
            for seg in rest_segments[1:]:
                if not publisher:
                    m_cp2 = _CITY_PUB_RE.search(seg)
                    if m_cp2:
                        address = address or m_cp2.group(1).strip()
                        publisher = _YEAR_TAIL_RE.sub("", m_cp2.group(2)).strip()

    if italic_span and not container and italic_span.lower() not in title.lower():
        container = italic_span.strip().rstrip(".,;:")
    if not title:
        title = _NON_ALPHA_START_RE.sub("", core)[:120].strip()

    low = body.lower()
    if any(k in low for k in _THESIS_KEYWORDS):
        entry_type = "thesis"
    elif any(k in low for k in _CONF_KEYWORDS) or " in: " in low:
        entry_type = "inproceedings"
    elif volume or issue or issn or any(k in container.lower() for k in _JOURNAL_KEYWORDS):
        entry_type = "article"
    elif isbn or (publisher and address) or any(k in low for k in _BOOK_KEYWORDS):
        entry_type = "book"
    elif url and not container and not publisher:
        entry_type = "webpage"
    else:
        entry_type = "article" if container else "misc"

    key = _make_citation_key(authors, year, index, used_keys)
    return ReferenceEntry(
        index=index,
        raw=text,
        style=style,
        entry_type=entry_type,
        authors=authors,
        year=year,
        title=title,
        container=container,
        volume=volume,
        issue=issue,
        pages=pages,
        publisher=publisher,
        address=address,
        doi=doi,
        url=url,
        isbn=isbn,
        issn=issn,
        pmid=pmid,
        accessed=accessed,
        citation_key=key,
        italic_span=italic_span,
    )


def parse_references(source: Path, style: str = "Automático", layout: str = "Automático") -> tuple[str, list[ReferenceEntry]]:
    """Extract and parse all references from a document file."""
    if style not in REFERENCE_STYLES:
        raise ValueError(f"estilo de referência inválido: {style}")
    if layout not in REFERENCE_LAYOUTS:
        raise ValueError(f"estrutura de texto inválida: {layout}")

    lines = extract_document_lines(source, layout=layout)
    section_lines = _extract_reference_section_lines(lines)
    detected_style = detect_reference_style(section_lines) if style == "Automático" else style
    raw_entries = split_reference_entries(section_lines, detected_style)
    if not raw_entries:
        raise ValueError("nenhuma referência foi identificada na seção encontrada")

    parsed: list[ReferenceEntry] = []
    prev_authors: list[str] = []
    used_keys: set[str] = set()
    for idx, (plain, italic_span) in enumerate(raw_entries, start=1):
        entry = parse_reference_entry(idx, plain, italic_span, detected_style, prev_authors, used_keys)
        if entry.authors:
            prev_authors = entry.authors
        parsed.append(entry)
    return detected_style, parsed


# ---------------------------------------------------------------------------
# Exporters (.bib, .txt, .ris, .xml, .nbib, .rdf, .enw, .docx)
# ---------------------------------------------------------------------------

def _bib_escape(value: str) -> str:
    return value.replace("{", "\\{").replace("}", "\\}").strip()


def format_bibtex(entries: list[ReferenceEntry]) -> str:
    bib_type_map = {
        "article": "article",
        "book": "book",
        "inproceedings": "inproceedings",
        "thesis": "mastersthesis",
        "webpage": "misc",
        "misc": "misc",
    }
    blocks: list[str] = []
    for e in entries:
        btype = bib_type_map.get(e.entry_type, "misc")
        if btype == "mastersthesis" and any(k in e.raw.lower() for k in ("tese", "doutorado", "ph.d", "dissertation")):
            btype = "phdthesis"
        lines = [f"@{btype}{{{e.citation_key},"]
        if e.authors:
            lines.append(f"  author = {{{_bib_escape(' and '.join(e.authors))}}},")
        if e.title:
            lines.append(f"  title = {{{_bib_escape(e.title)}}},")
        if e.container:
            cfield = "journal" if btype == "article" else ("booktitle" if btype == "inproceedings" else "publisher")
            lines.append(f"  {cfield} = {{{_bib_escape(e.container)}}},")
        if e.year:
            lines.append(f"  year = {{{e.year}}},")
        if e.volume:
            lines.append(f"  volume = {{{e.volume}}},")
        if e.issue:
            lines.append(f"  number = {{{e.issue}}},")
        if e.pages:
            lines.append(f"  pages = {{{e.pages.replace('-', '--')}}},")
        if e.publisher:
            lines.append(f"  publisher = {{{_bib_escape(e.publisher)}}},")
        if e.address:
            lines.append(f"  address = {{{_bib_escape(e.address)}}},")
        if e.isbn:
            lines.append(f"  isbn = {{{e.isbn}}},")
        if e.issn:
            lines.append(f"  issn = {{{e.issn}}},")
        if e.doi:
            lines.append(f"  doi = {{{e.doi}}},")
        if e.url:
            lines.append(f"  url = {{{e.url}}},")
        if e.accessed:
            lines.append(f"  note = {{Acesso em: {_bib_escape(e.accessed)}}},")
        lines.append("}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def format_txt(entries: list[ReferenceEntry], style: str) -> str:
    header = f"Referências extraídas ({len(entries)} | Estilo: {style})\n" + ("=" * 60)
    body = "\n\n".join(e.raw for e in entries)
    return f"{header}\n\n{body}\n"


def format_ris(entries: list[ReferenceEntry]) -> str:
    ris_type_map = {
        "article": "JOUR",
        "book": "BOOK",
        "inproceedings": "CONF",
        "thesis": "THES",
        "webpage": "ELEC",
        "misc": "GEN",
    }
    blocks: list[str] = []
    for e in entries:
        lines = [f"TY  - {ris_type_map.get(e.entry_type, 'GEN')}"]
        for au in e.authors:
            lines.append(f"AU  - {au}")
        if e.title:
            lines.append(f"TI  - {e.title}")
        if e.container:
            lines.append(f"T2  - {e.container}")
        if e.year:
            lines.append(f"PY  - {e.year}")
        if e.volume:
            lines.append(f"VL  - {e.volume}")
        if e.issue:
            lines.append(f"IS  - {e.issue}")
        if e.pages:
            sp_ep = e.pages.split("-", 1)
            lines.append(f"SP  - {sp_ep[0]}")
            if len(sp_ep) > 1 and sp_ep[1]:
                lines.append(f"EP  - {sp_ep[1]}")
        if e.publisher:
            lines.append(f"PB  - {e.publisher}")
        if e.address:
            lines.append(f"CY  - {e.address}")
        if e.doi:
            lines.append(f"DO  - {e.doi}")
        if e.url:
            lines.append(f"UR  - {e.url}")
        if e.isbn:
            lines.append(f"SN  - {e.isbn}")
        elif e.issn:
            lines.append(f"SN  - {e.issn}")
        if e.accessed:
            lines.append(f"Y2  - {e.accessed}")
        lines.append(f"N1  - {e.raw}")
        lines.append("ER  - ")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def format_xml_mods(entries: list[ReferenceEntry]) -> str:
    """Export references as valid MODS v3.7 bibliographic XML."""
    ns = "http://www.loc.gov/mods/v3"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}modsCollection")
    for e in entries:
        mods = ET.SubElement(root, f"{{{ns}}}mods", {"ID": _clean_xml(e.citation_key)})
        ti = ET.SubElement(mods, f"{{{ns}}}titleInfo")
        ET.SubElement(ti, f"{{{ns}}}title").text = _clean_xml(e.title or e.raw)
        for au in e.authors:
            name_el = ET.SubElement(mods, f"{{{ns}}}name", {"type": "personal"})
            ET.SubElement(name_el, f"{{{ns}}}namePart").text = _clean_xml(au)
            role = ET.SubElement(name_el, f"{{{ns}}}role")
            ET.SubElement(role, f"{{{ns}}}roleTerm", {"type": "text"}).text = "author"
        if e.year or e.publisher or e.address:
            oi = ET.SubElement(mods, f"{{{ns}}}originInfo")
            if e.year:
                ET.SubElement(oi, f"{{{ns}}}dateIssued").text = _clean_xml(e.year)
            if e.publisher:
                ET.SubElement(oi, f"{{{ns}}}publisher").text = _clean_xml(e.publisher)
            if e.address:
                place = ET.SubElement(oi, f"{{{ns}}}place")
                ET.SubElement(place, f"{{{ns}}}placeTerm", {"type": "text"}).text = _clean_xml(e.address)
        ET.SubElement(mods, f"{{{ns}}}genre").text = _clean_xml(e.entry_type)
        if e.container or e.volume or e.issue or e.pages:
            host = ET.SubElement(mods, f"{{{ns}}}relatedItem", {"type": "host"})
            if e.container:
                hti = ET.SubElement(host, f"{{{ns}}}titleInfo")
                ET.SubElement(hti, f"{{{ns}}}title").text = _clean_xml(e.container)
            part = ET.SubElement(host, f"{{{ns}}}part")
            if e.volume:
                dv = ET.SubElement(part, f"{{{ns}}}detail", {"type": "volume"})
                ET.SubElement(dv, f"{{{ns}}}number").text = _clean_xml(e.volume)
            if e.issue:
                di = ET.SubElement(part, f"{{{ns}}}detail", {"type": "issue"})
                ET.SubElement(di, f"{{{ns}}}number").text = _clean_xml(e.issue)
            if e.pages:
                ext = ET.SubElement(part, f"{{{ns}}}extent", {"unit": "page"})
                sp_ep = e.pages.split("-", 1)
                ET.SubElement(ext, f"{{{ns}}}start").text = _clean_xml(sp_ep[0])
                if len(sp_ep) > 1 and sp_ep[1]:
                    ET.SubElement(ext, f"{{{ns}}}end").text = _clean_xml(sp_ep[1])
        for id_type, val in (("doi", e.doi), ("isbn", e.isbn), ("issn", e.issn), ("pmid", e.pmid), ("uri", e.url)):
            if val:
                ET.SubElement(mods, f"{{{ns}}}identifier", {"type": id_type}).text = _clean_xml(val)
        ET.SubElement(mods, f"{{{ns}}}note").text = _clean_xml(e.raw)

    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def format_nbib(entries: list[ReferenceEntry]) -> str:
    """Export references in PubMed/MEDLINE NBIB format."""
    pt_map = {
        "article": "Journal Article",
        "book": "Book",
        "inproceedings": "Conference Proceedings",
        "thesis": "Dissertation",
        "webpage": "Electronic Supplementary Materials",
        "misc": "Journal Article",
    }
    blocks: list[str] = []
    for e in entries:
        lines: list[str] = []
        lines.append(f"PMID- {e.pmid or (90000000 + e.index)}")
        lines.append("OWN - EasyFiles")
        lines.append(f"TI  - {e.title or e.raw}")
        for au in e.authors:
            lines.append(f"AU  - {au}")
        if e.year:
            lines.append(f"DP  - {e.year}")
        if e.container:
            lines.append(f"JT  - {e.container}")
            lines.append(f"TA  - {e.container}")
        if e.volume:
            lines.append(f"VI  - {e.volume}")
        if e.issue:
            lines.append(f"IP  - {e.issue}")
        if e.pages:
            lines.append(f"PG  - {e.pages}")
        if e.doi:
            lines.append(f"LID - {e.doi} [doi]")
        if e.issn:
            lines.append(f"IS  - {e.issn} (Print)")
        if e.isbn:
            lines.append(f"ISBN- {e.isbn}")
        lines.append(f"PT  - {pt_map.get(e.entry_type, 'Journal Article')}")
        if e.url:
            lines.append(f"SO  - {e.url}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def format_rdf(entries: list[ReferenceEntry]) -> str:
    """Export references as Zotero-compatible bibliographic RDF/XML."""
    ns_rdf = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    ns_bib = "http://purl.org/net/biblio#"
    ns_dc = "http://purl.org/dc/elements/1.1/"
    ns_dcterms = "http://purl.org/dc/terms/"
    ns_foaf = "http://xmlns.com/foaf/0.1/"
    ns_prism = "http://prismstandard.org/namespaces/1.2/basic/"

    ET.register_namespace("rdf", ns_rdf)
    ET.register_namespace("bib", ns_bib)
    ET.register_namespace("dc", ns_dc)
    ET.register_namespace("dcterms", ns_dcterms)
    ET.register_namespace("foaf", ns_foaf)
    ET.register_namespace("prism", ns_prism)

    rdf_type_map = {
        "article": "Article",
        "book": "Book",
        "inproceedings": "Article",
        "thesis": "Thesis",
        "webpage": "Document",
        "misc": "Document",
    }
    root = ET.Element(f"{{{ns_rdf}}}RDF")
    for e in entries:
        cls_name = rdf_type_map.get(e.entry_type, "Document")
        about = f"https://doi.org/{e.doi}" if e.doi else (e.url or f"#item_{e.citation_key}")
        node = ET.SubElement(root, f"{{{ns_bib}}}{cls_name}", {f"{{{ns_rdf}}}about": _clean_xml(about)})
        ET.SubElement(node, f"{{{ns_dc}}}title").text = _clean_xml(e.title or e.raw)
        if e.authors:
            au_wrap = ET.SubElement(node, f"{{{ns_bib}}}authors")
            seq = ET.SubElement(au_wrap, f"{{{ns_rdf}}}Seq")
            for au in e.authors:
                li = ET.SubElement(seq, f"{{{ns_rdf}}}li")
                person = ET.SubElement(li, f"{{{ns_foaf}}}Person")
                if "," in au:
                    last, first = [p.strip() for p in au.split(",", 1)]
                    ET.SubElement(person, f"{{{ns_foaf}}}surname").text = _clean_xml(last)
                    if first:
                        ET.SubElement(person, f"{{{ns_foaf}}}givenname").text = _clean_xml(first)
                else:
                    ET.SubElement(person, f"{{{ns_foaf}}}surname").text = _clean_xml(au)
        if e.year:
            ET.SubElement(node, f"{{{ns_dc}}}date").text = _clean_xml(e.year)
        if e.container:
            part_of = ET.SubElement(node, f"{{{ns_dcterms}}}isPartOf")
            journal = ET.SubElement(part_of, f"{{{ns_bib}}}Journal")
            ET.SubElement(journal, f"{{{ns_dc}}}title").text = _clean_xml(e.container)
            if e.volume:
                ET.SubElement(journal, f"{{{ns_prism}}}volume").text = _clean_xml(e.volume)
            if e.issue:
                ET.SubElement(journal, f"{{{ns_prism}}}number").text = _clean_xml(e.issue)
        if e.pages:
            ET.SubElement(node, f"{{{ns_bib}}}pages").text = _clean_xml(e.pages)
        if e.doi:
            ET.SubElement(node, f"{{{ns_dc}}}identifier").text = _clean_xml(f"DOI {e.doi}")
        if e.isbn:
            ET.SubElement(node, f"{{{ns_dc}}}identifier").text = _clean_xml(f"ISBN {e.isbn}")
        if e.issn:
            ET.SubElement(node, f"{{{ns_dc}}}identifier").text = _clean_xml(f"ISSN {e.issn}")
        if e.url:
            ET.SubElement(node, f"{{{ns_dc}}}identifier").text = _clean_xml(f"URI {e.url}")
        ET.SubElement(node, f"{{{ns_dc}}}description").text = _clean_xml(e.raw)

    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def format_enw(entries: list[ReferenceEntry]) -> str:
    """Export references in EndNote Tagged (.enw) format."""
    enw_type_map = {
        "article": "Journal Article",
        "book": "Book",
        "inproceedings": "Conference Paper",
        "thesis": "Thesis",
        "webpage": "Web Page",
        "misc": "Generic",
    }
    blocks: list[str] = []
    for e in entries:
        lines = [f"%0 {enw_type_map.get(e.entry_type, 'Generic')}"]
        for au in e.authors:
            lines.append(f"%A {au}")
        if e.title:
            lines.append(f"%T {e.title}")
        if e.year:
            lines.append(f"%D {e.year}")
        if e.container:
            tag = "%J" if e.entry_type == "article" else "%B"
            lines.append(f"{tag} {e.container}")
        if e.volume:
            lines.append(f"%V {e.volume}")
        if e.issue:
            lines.append(f"%N {e.issue}")
        if e.pages:
            lines.append(f"%P {e.pages}")
        if e.publisher:
            lines.append(f"%I {e.publisher}")
        if e.address:
            lines.append(f"%C {e.address}")
        if e.doi:
            lines.append(f"%R {e.doi}")
        if e.url:
            lines.append(f"%U {e.url}")
        if e.isbn:
            lines.append(f"%@ {e.isbn}")
        elif e.issn:
            lines.append(f"%@ {e.issn}")
        lines.append(f"%Z {e.raw}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def _add_styled_ref_text(paragraph, raw_text: str, emphasize: str, *, bold_emphasis: bool) -> None:
    """Add reference text to a docx paragraph, highlighting the container/book title."""
    from docx.shared import Pt, RGBColor

    font_name = "Times New Roman"
    font_size = Pt(12)
    black = RGBColor(0x00, 0x00, 0x00)

    def _emit(txt: str, *, bold: bool = False, italic: bool = False) -> None:
        if not txt:
            return
        run = paragraph.add_run(_clean_xml(txt))
        run.font.name = font_name
        run.font.size = font_size
        run.font.color.rgb = black
        run.bold = bold
        run.italic = italic

    if emphasize and len(emphasize) >= 3:
        idx = raw_text.find(emphasize)
        if idx >= 0:
            _emit(raw_text[:idx])
            _emit(emphasize, bold=bold_emphasis, italic=not bold_emphasis)
            _emit(raw_text[idx + len(emphasize) :])
            return
    _emit(raw_text)


def write_references_docx(entries: list[ReferenceEntry], style: str, output_target) -> None:
    """Write a properly formatted academic references Word document (.docx)."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Inches, Pt, RGBColor

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = RGBColor(0x00, 0x00, 0x00)

    for section in doc.sections:
        if style == "ABNT":
            section.top_margin = Cm(3.0)
            section.left_margin = Cm(3.0)
            section.bottom_margin = Cm(2.0)
            section.right_margin = Cm(2.0)
        else:
            section.top_margin = Inches(1.0)
            section.left_margin = Inches(1.0)
            section.bottom_margin = Inches(1.0)
            section.right_margin = Inches(1.0)

    title_text = "REFERÊNCIAS" if style == "ABNT" else "References"
    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT if style == "ABNT" else WD_ALIGN_PARAGRAPH.CENTER
    heading.paragraph_format.space_after = Pt(12)
    hrun = heading.add_run(title_text)
    hrun.font.name = "Times New Roman"
    hrun.font.size = Pt(12 if style == "ABNT" else 14)
    hrun.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    hrun.bold = True

    for e in entries:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        if style == "ABNT":
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.line_spacing = 1.0
            pf.space_after = Pt(12)
            pf.left_indent = Cm(0)
            pf.first_line_indent = Cm(0)
            emphasize = e.container or (e.title if e.entry_type in ("book", "thesis") else "")
            _add_styled_ref_text(p, e.raw, emphasize, bold_emphasis=True)
        elif style in ("IEEE", "Vancouver"):
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.line_spacing = 1.15
            pf.space_after = Pt(6)
            pf.left_indent = Inches(0.35)
            pf.first_line_indent = Inches(-0.35)
            _add_styled_ref_text(p, e.raw, e.container or e.italic_span, bold_emphasis=False)
        else:
            # APA / Chicago: hanging indent 0.5 in
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.line_spacing = 1.5
            pf.space_after = Pt(8)
            pf.left_indent = Inches(0.5)
            pf.first_line_indent = Inches(-0.5)
            emphasize = e.container or (e.title if e.entry_type in ("book", "thesis") else "") or e.italic_span
            _add_styled_ref_text(p, e.raw, emphasize, bold_emphasis=False)

    doc.save(output_target)


def extract_references(
    source: Path,
    name: str,
    fmt: str = "bib",
    style: str = "Automático",
    layout: str = "Automático",
) -> Path:
    """Extract bibliographic references from ``source`` and save them to Downloads."""
    target_fmt = fmt.strip().lower().lstrip(".")
    if target_fmt not in REFERENCE_FORMATS:
        raise ValueError(f"formato de referência inválido: {fmt}")

    detected_style, entries = parse_references(source, style=style, layout=layout)
    out_name = with_extension(name, f".{target_fmt}")

    if target_fmt == "docx":
        with output_file(out_name) as (output, file):
            write_references_docx(entries, detected_style, file)
        return output

    if target_fmt == "bib":
        content = format_bibtex(entries)
    elif target_fmt == "txt":
        content = format_txt(entries, detected_style)
    elif target_fmt == "ris":
        content = format_ris(entries)
    elif target_fmt == "xml":
        content = format_xml_mods(entries)
    elif target_fmt == "nbib":
        content = format_nbib(entries)
    elif target_fmt == "rdf":
        content = format_rdf(entries)
    elif target_fmt == "enw":
        content = format_enw(entries)
    else:
        raise ValueError(f"formato de referência inválido: {fmt}")

    with output_file(out_name) as (output, file):
        file.write(content.encode("utf-8"))
    return output
