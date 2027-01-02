"""Automatic sensitive-data detection (regex + open-source multilingual NLP) for document anonymization."""

import re
import sys
import threading
from pathlib import Path

_MAIN_DIR = str(Path(__file__).resolve().parent.parent / "main")
if _MAIN_DIR not in sys.path:
    sys.path.insert(0, _MAIN_DIR)

try:
    import app_settings as _app_settings
except Exception:  # pragma: no cover - standalone fallback
    _app_settings = None

ANONYMIZE_ENTITIES: tuple[tuple[str, str], ...] = (
    ("cpf", "CPF"),
    ("cnpj", "CNPJ"),
    ("rg", "RG / CNH / Passaporte"),
    ("person", "Nomes de pessoas (NLP)"),
    ("address", "Endereços e CEP (Regex + NLP)"),
    ("birth_date", "Data de nascimento / Datas"),
    ("time", "Horários"),
    ("email", "E-mail"),
    ("phone", "Telefone / Celular"),
    ("identifier", "Registros, prontuários e IDs"),
    ("organization", "Empresas / Órgãos (NLP)"),
    ("financial", "Cartões / Dados bancários"),
    ("numbers", "Números, idades e medidas"),
)

ANONYMIZE_ENTITY_KEYS = {key for key, _ in ANONYMIZE_ENTITIES}
DEFAULT_ANONYMIZE_ENTITIES: tuple[str, ...] = (
    "cpf",
    "cnpj",
    "rg",
    "person",
    "address",
    "birth_date",
    "time",
    "email",
    "phone",
    "identifier",
)

_NLP_LOCK = threading.Lock()
_NLP_MODELS: dict[str, object] = {}

NLP_MODELS_BY_LANGUAGE: dict[str, tuple[str, ...]] = {
    "pt-BR": ("pt_core_news_md", "pt_core_news_sm"),
    "en": ("en_core_web_md", "en_core_web_sm"),
    "es": ("es_core_news_md", "es_core_news_sm"),
}

_STOP_ENTITIES = {
    "cpf",
    "cnpj",
    "rg",
    "cnh",
    "cep",
    "pix",
    "email",
    "e-mail",
    "telefone",
    "celular",
    "endereço",
    "endereco",
    "nome",
    "data",
    "nascimento",
    "assinatura",
    "página",
    "pagina",
    "contrato",
    "cláusula",
    "clausula",
    "artigo",
    "parágrafo",
    "paragrafo",
    "seção",
    "secao",
    "anexo",
    "termo",
    "declaração",
    "declaracao",
    "observação",
    "observacao",
    "resumo",
    "relatório",
    "relatorio",
    "item",
    "campo",
    "valor",
    "total",
    "referência",
    "referencia",
    "objeto",
    "vigência",
    "vigencia",
    "documento",
    "identidade",
    "name",
    "address",
    "phone",
    "date",
    "birth",
    "signature",
    "page",
    "contract",
    "clause",
    "section",
    "summary",
    "report",
    "value",
    "nombre",
    "dirección",
    "direccion",
    "teléfono",
    "telefono",
    "fecha",
    "firma",
    "cláusula",
    "informe",
    "dni",
    "nie",
    "ssn",
}
_CONNECTORS = {
    "de", "da", "do", "das", "dos", "e", "em", "na", "no", "para", "por", "a", "o",
    "of", "the", "and", "in", "at", "to", "for", "by",
    "del", "la", "el", "las", "los", "y", "en", "al",
}

_CPF_RE = re.compile(r"(?<!\d)(\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?!\d)")
_SSN_RE = re.compile(r"(?<!\d)((?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4})(?!\d)")
_DNI_NIE_RE = re.compile(r"(?i)\b(\d{8}-?[A-HJ-NP-TV-Z]|[XYZ]-?\d{7}-?[A-HJ-NP-TV-Z])\b")
_CNPJ_RE = re.compile(r"(?<!\d)(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2})(?!\d)")
_RG_FORMATTED_RE = re.compile(r"(?<!\d)(\d{1,2}\.\d{3}\.\d{3}-[\dXx])(?!\d)")
_RG_CONTEXT_RE = re.compile(
    r"(?i)\b(?:R\.?\s?G\.?|Registro\s+Geral|C\.?\s?N\.?\s?H\.?|Passaporte)"
    r"\s*(?:n[º°.]?\s*)?[:\-]?\s*([A-Z0-9][A-Z0-9.\-/]{4,14}[A-Z0-9X])\b"
)
_EMAIL_RE = re.compile(r"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:(?:\+55\s?)?(?:\(0?\d{2}\)|0?\d{2})[\s.\-]?(?:9\d{4}|\d{4})[\s.\-]?\d{4}"
    r"|(?:\+1[\s.\-]?)?\(\d{3}\)[\s.\-]?\d{3}[\s.\-]?\d{4}"
    r"|\+1[\s.\-]\d{3}[\s.\-]\d{3}[\s.\-]\d{4}"
    r"|\+34[\s.\-]?\d{3}[\s.\-]?\d{3}[\s.\-]?\d{3})(?!\d)"
)
_PHONE_CONTEXT_RE = re.compile(
    r"(?i)\b(?:Telefone|Tel\.?|Celular|Cel\.?|WhatsApp|Fone|Phone|Mobile|Tel[eé]fono|M[oó]vil)\s*[:\-]?\s*(\+?[\d\s().\-]{7,18}\d)"
)
_BIRTH_CONTEXT_RE = re.compile(
    r"(?i)\b(?:data\s+de\s+nascimento|dt\.?\s*nasc\.?|nasc(?:imento|ido\s+em)?|d\.n\.|date\s+of\s+birth|d\.?o\.?b\.?|born(?:\s+on)?|fecha\s+de\s+nacimiento|nacido\s+el)"
    r"\s*[:\-]?\s*(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{1,2}\s+de\s+[A-Za-zÀ-ÿ]+\s+de\s+\d{4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})"
)
_DATE_NUMERIC_RE = re.compile(
    r"(?<!\d)(?:(?:0?[1-9]|[12]\d|3[01])[\/\-](?:0?[1-9]|1[0-2])[\/\-](?:19\d{2}|20\d{2})"
    r"|(?:0?[1-9]|1[0-2])[\/\-](?:0?[1-9]|[12]\d|3[01])[\/\-](?:19\d{2}|20\d{2})"
    r"|(?:19\d{2}|20\d{2})[\/\-](?:0?[1-9]|1[0-2])[\/\-](?:0?[1-9]|[12]\d|3[01]))(?!\d)"
)
_DATE_TEXT_RE = re.compile(
    r"(?i)\b(?:(?:0?[1-9]|[12]\d|3[01])\s+de\s+"
    r"(?:janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
    r"|enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
    r"\s+de\s+(?:19\d{2}|20\d{2})"
    r"|(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+(?:0?[1-9]|[12]\d|3[01]),?\s+(?:19\d{2}|20\d{2}))\b"
)
_TIME_RE = re.compile(
    r"(?i)(?<!\d)(?:(?:[01]?\d|2[0-3])h[0-5]\d\b|(?:[01]?\d|2[0-3])h\b|(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?\b)"
)
_CEP_RE = re.compile(
    r"(?i)(?:\bCEP\s*[:\-]?\s*)?(\d{2}\.?\d{3}-\d{3})\b|\bCEP\s*[:\-]?\s*(\d{8})\b"
)
_IDENTIFIER_DASHED_RE = re.compile(r"\b([A-Z]{1,6}(?:-\d{2,8}){2,}|[A-Z]{1,5}-\d{3,10})\b")
_IDENTIFIER_CONTEXT_RE = re.compile(
    r"(?i)\b(?:prontu[áa]rio|matr[íi]cula|protocolo|registro(?:\s+profissional)?|crm|coren|crp|crf|crefito|oab|crea)"
    r"(?:\s+(?:atribu[íi]do\s+ao\s+caso\s+[ée]|n[º°.]?))?\s*[:\-]?\s*([A-Z0-9][A-Z0-9.\-/]{2,24})"
)
_IDENTIFIER_AFTER_RE = re.compile(
    r"(?i)\b(\d{3,12}(?:-[\dA-Za-z]{1,4})?)\s*,\s*registro\s+profissional\b"
)
_NUMBER_MEASURE_RE = re.compile(r"(?<!\d)(\d+(?:[.,/]\d+)*)(?!\d)")
_STREET_RE = re.compile(
    r"(?i)(?:\b(?:Rua|R\.|Avenida|Av\.|Avda\.|Alameda|Al\.|Travessa|Tv\.|Praça|Pç\.|Estrada|Rodovia|Rod\.|Largo|Servidão|Condomínio|Qd\.|Quadra|Calle|C\/|Paseo|Plaza)"
    r"\s+[A-ZÀ-ÿ0-9][^\n,;]{2,70}(?:,\s*(?:n[º°.]?\s*)?\d{1,6}[A-Za-z]?(?:\s*[-–]\s*[^\n,;]{2,40})?)?"
    r"|\b\d{1,6}\s+[A-Z][A-Za-z0-9.\s]{2,45}\s+(?:Street|St\.?|Avenue|Ave\.?|Road|Rd\.?|Boulevard|Blvd\.?|Lane|Ln\.?|Drive|Dr\.?|Court|Ct\.?)\b)"
)
_ADDRESS_CONTEXT_RE = re.compile(
    r"(?i)\b(?:Endere[çc]o|Logradouro|Domic[íi]lio|Resid[êe]ncia|Address|Direcci[oó]n)\s*[:\-]\s*([^\n]{5,110})"
)
_PERSON_CONTEXT_RE = re.compile(
    r"(?im)\b(?:Nome(?:\s+completo)?|Titular|Paciente|Cliente|Autor|Réu|Requerente|Funcionário|Colaborador|Responsável|Assinado\s+por"
    r"|Full\s+Name|Name|Patient|Client|Customer|Employee|Signed\s+by"
    r"|Nombre(?:\s+completo)?|Empleado|Firmado\s+por)"
    r"\s*[:\-]\s*([A-ZÀ-Ÿ][A-Za-zÀ-ÿ]+(?:\s+(?:da|de|do|das|dos|del|la|y|e|[A-ZÀ-Ÿ][A-Za-zÀ-ÿ]+)){1,6})"
)
_CARD_RE = re.compile(r"(?<!\d)(\d{4}(?:[\s\-]?\d{4}){2,3}\d{0,3})(?!\d)")
_BANK_CONTEXT_RE = re.compile(
    r"(?i)\b(?:Ag[êe]ncia|Ag\.?|Conta(?:\s+Corrente|\s+Poupan[çc]a)?|C\/C|Chave\s+PIX|PIX)\s*[:\-]\s*([^\s\n,;]{3,60})"
)


def parse_entity_selection(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """Normalize entity keys from comma-separated string or sequence; empty falls back to none."""
    if raw is None:
        return list(DEFAULT_ANONYMIZE_ENTITIES)
    items = [part.strip() for part in raw.split(",")] if isinstance(raw, str) else [str(part).strip() for part in raw]
    selected: list[str] = []
    for item in items:
        if not item:
            continue
        if item not in ANONYMIZE_ENTITY_KEYS:
            raise ValueError(f"tipo de dado inválido para anonimização: {item}")
        if item not in selected:
            selected.append(item)
    return selected


def current_nlp_language(language: str | None = None) -> str:
    if isinstance(language, str) and language in NLP_MODELS_BY_LANGUAGE:
        return language
    if _app_settings is not None:
        try:
            configured = _app_settings.load().get("language", "pt-BR")
            if isinstance(configured, str) and configured in NLP_MODELS_BY_LANGUAGE:
                return configured
        except Exception:
            pass
    return "pt-BR"


def load_nlp(language: str | None = None):
    """Load and cache the spaCy NER pipeline matching the active app language."""
    lang = current_nlp_language(language)
    with _NLP_LOCK:
        if lang not in _NLP_MODELS:
            import spacy

            disabled = ["morphologizer", "parser", "lemmatizer", "attribute_ruler"]
            preferred = list(NLP_MODELS_BY_LANGUAGE.get(lang, NLP_MODELS_BY_LANGUAGE["pt-BR"]))
            for fallback_group in NLP_MODELS_BY_LANGUAGE.values():
                for candidate in fallback_group:
                    if candidate not in preferred:
                        preferred.append(candidate)
            loaded = None
            for model_name in preferred:
                try:
                    loaded = spacy.load(model_name, disable=disabled)
                    break
                except OSError:
                    continue
            if loaded is None:
                raise RuntimeError(
                    f"Modelo NLP ({preferred[0]}) não encontrado no ambiente."
                )
            _NLP_MODELS[lang] = loaded
        return _NLP_MODELS[lang]


def _valid_cpf(digits: str) -> bool:
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    nums = [int(ch) for ch in digits]
    d1 = (sum(nums[i] * (10 - i) for i in range(9)) * 10) % 11
    d1 = 0 if d1 == 10 else d1
    d2 = (sum(nums[i] * (11 - i) for i in range(10)) * 10) % 11
    d2 = 0 if d2 == 10 else d2
    return nums[9] == d1 and nums[10] == d2


def _valid_cnpj(digits: str) -> bool:
    if len(digits) != 14 or len(set(digits)) == 1:
        return False
    nums = [int(ch) for ch in digits]
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    r1 = sum(nums[i] * w1[i] for i in range(12)) % 11
    d1 = 0 if r1 < 2 else 11 - r1
    r2 = sum(nums[i] * w2[i] for i in range(13)) % 11
    d2 = 0 if r2 < 2 else 11 - r2
    return nums[12] == d1 and nums[13] == d2


def _valid_luhn(digits: str) -> bool:
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        val = int(ch)
        if idx % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


def _clean_entity_candidate(text: str) -> bool:
    stripped = text.strip(" \t\r\n.,;:-()[]{}\"'")
    if len(stripped) < 2:
        return False
    tokens = [tok.strip(".,;:-()[]{}\"'").casefold() for tok in stripped.split() if tok.strip(".,;:-()[]{}\"'")]
    lo, hi = 0, len(tokens)
    while lo < hi and tokens[lo] in _CONNECTORS:
        lo += 1
    while hi > lo and tokens[hi - 1] in _CONNECTORS:
        hi -= 1
    tokens = tokens[lo:hi]
    if not tokens:
        return False
    if all(tok in _STOP_ENTITIES or tok in _CONNECTORS for tok in tokens):
        return False
    return any(ch.isalpha() for ch in " ".join(tokens))


def _merge_spans(spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    if not spans:
        return []
    ordered = sorted(spans, key=lambda item: (item[0], -(item[1] - item[0])))
    merged: list[tuple[int, int, str]] = []
    for start, end, category in ordered:
        if start >= end:
            continue
        if merged and start < merged[-1][1]:
            prev_s, prev_e, prev_cat = merged[-1]
            merged[-1] = (prev_s, max(prev_e, end), prev_cat)
        else:
            merged.append((start, end, category))
    return merged


_NON_DIGIT_RE = re.compile(r"\D")


def detect_sensitive_spans(
    text: str,
    entities: list[str] | set[str],
    use_nlp: bool = True,
    language: str | None = None,
) -> list[tuple[int, int, str]]:
    """Return merged `(start_char, end_char, category)` spans detected via regex + spaCy NLP."""
    selected = set(entities)
    if not text.strip() or not selected:
        return []

    spans: list[tuple[int, int, str]] = []

    if "cpf" in selected:
        for match in _CPF_RE.finditer(text):
            raw = match.group(1)
            digits = _NON_DIGIT_RE.sub("", raw)
            prefix = text[max(0, match.start() - 48):match.start()].casefold()
            has_label = "cpf" in prefix
            has_mask = "." in raw and "-" in raw
            if (has_label and has_mask) or (_valid_cpf(digits) and ("." in raw or "-" in raw or has_label)):
                spans.append((match.start(1), match.end(1), "cpf"))
        for match in _SSN_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "cpf"))
        for match in _DNI_NIE_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "cpf"))

    if "cnpj" in selected:
        for match in _CNPJ_RE.finditer(text):
            raw = match.group(1)
            digits = _NON_DIGIT_RE.sub("", raw)
            if not _valid_cnpj(digits):
                continue
            prefix = text[max(0, match.start() - 32):match.start()].casefold()
            if "." in raw or "/" in raw or "-" in raw or "cnpj" in prefix:
                spans.append((match.start(1), match.end(1), "cnpj"))

    if "rg" in selected:
        for match in _RG_FORMATTED_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "rg"))
        for match in _RG_CONTEXT_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "rg"))

    if "email" in selected:
        for match in _EMAIL_RE.finditer(text):
            spans.append((match.start(), match.end(), "email"))

    if "phone" in selected:
        for match in _PHONE_RE.finditer(text):
            spans.append((match.start(), match.end(), "phone"))
        for match in _PHONE_CONTEXT_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "phone"))

    if "birth_date" in selected:
        for match in _BIRTH_CONTEXT_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "birth_date"))
        for match in _DATE_NUMERIC_RE.finditer(text):
            spans.append((match.start(), match.end(), "birth_date"))
        for match in _DATE_TEXT_RE.finditer(text):
            spans.append((match.start(), match.end(), "birth_date"))

    if "time" in selected:
        for match in _TIME_RE.finditer(text):
            spans.append((match.start(), match.end(), "time"))

    if "address" in selected:
        for match in _CEP_RE.finditer(text):
            group = 1 if match.group(1) is not None else 2
            spans.append((match.start(group), match.end(group), "address"))
        for match in _STREET_RE.finditer(text):
            spans.append((match.start(), match.end(), "address"))
        for match in _ADDRESS_CONTEXT_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "address"))

    if "financial" in selected:
        for match in _CARD_RE.finditer(text):
            digits = _NON_DIGIT_RE.sub("", match.group(1))
            if _valid_luhn(digits):
                spans.append((match.start(1), match.end(1), "financial"))
        for match in _BANK_CONTEXT_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "financial"))

    if "identifier" in selected:
        for match in _IDENTIFIER_DASHED_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "identifier"))
        for match in _IDENTIFIER_CONTEXT_RE.finditer(text):
            candidate = match.group(1).strip(".,;:")
            if any(ch.isdigit() for ch in candidate):
                spans.append((match.start(1), match.start(1) + len(candidate), "identifier"))
        for match in _IDENTIFIER_AFTER_RE.finditer(text):
            spans.append((match.start(1), match.end(1), "identifier"))

    if "numbers" in selected:
        for match in _NUMBER_MEASURE_RE.finditer(text):
            # Keep numbered section headings like "1. Identificação" readable.
            line_start = text.rfind("\n", 0, match.start()) + 1
            after = text[match.end():match.end() + 2]
            if match.start() == line_start and after.startswith(". "):
                continue
            spans.append((match.start(1), match.end(1), "numbers"))

    if "person" in selected:
        for match in _PERSON_CONTEXT_RE.finditer(text):
            if _clean_entity_candidate(match.group(1)):
                spans.append((match.start(1), match.end(1), "person"))

    nlp_targets = {
        "PER": "person",
        "PERSON": "person",
        "LOC": "address",
        "GPE": "address",
        "FAC": "address",
        "ORG": "organization",
    }
    needed_labels = {label for label, category in nlp_targets.items() if category in selected}
    if use_nlp and needed_labels:
        nlp = load_nlp(language)
        doc = nlp(text)
        for ent in doc.ents:
            if ent.label_ not in needed_labels:
                continue
            if not _clean_entity_candidate(ent.text):
                continue
            spans.append((ent.start_char, ent.end_char, nlp_targets[ent.label_]))

    return _merge_spans(spans)


def extract_word_index(page, pymupdf) -> tuple[str, list[dict]]:
    """Build reading-order page text and per-word character offsets + bounding rectangles."""
    raw_words = page.get_text("words", sort=True)
    parts: list[str] = []
    words: list[dict] = []
    cursor = 0
    prev_block = None
    prev_line = None

    for x0, y0, x1, y1, word_text, block_no, line_no, _word_no in raw_words:
        if prev_block is not None:
            sep = "\n\n" if block_no != prev_block else ("\n" if line_no != prev_line else " ")
            parts.append(sep)
            cursor += len(sep)
        start = cursor
        parts.append(word_text)
        cursor += len(word_text)
        words.append({
            "start": start,
            "end": cursor,
            "text": word_text,
            "rect": pymupdf.Rect(x0, y0, x1, y1),
        })
        prev_block = block_no
        prev_line = line_no

    return "".join(parts), words


def rects_for_spans(page, text: str, words: list[dict], spans: list[tuple[int, int, str]], pymupdf) -> list:
    """Resolve character spans back to tight page rectangles."""
    rects = []
    for span_start, span_end, _category in spans:
        for word in words:
            if word["end"] <= span_start or word["start"] >= span_end:
                continue
            w_rect = word["rect"]
            overlap_s = max(span_start, word["start"])
            overlap_e = min(span_end, word["end"])
            if overlap_s > word["start"] or overlap_e < word["end"]:
                substr = text[overlap_s:overlap_e].strip()
                if substr:
                    clip = pymupdf.Rect(w_rect.x0 - 2, w_rect.y0 - 2, w_rect.x1 + 2, w_rect.y1 + 2)
                    narrow = page.search_for(substr, clip=clip)
                    if narrow:
                        rects.extend(narrow)
                        continue
                    total_len = max(1, word["end"] - word["start"])
                    rel_s = (overlap_s - word["start"]) / total_len
                    rel_e = (overlap_e - word["start"]) / total_len
                    rects.append(pymupdf.Rect(
                        w_rect.x0 + rel_s * w_rect.width,
                        w_rect.y0,
                        w_rect.x0 + rel_e * w_rect.width,
                        w_rect.y1,
                    ))
                    continue
            rects.append(w_rect)
    return rects
