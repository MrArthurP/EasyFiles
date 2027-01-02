"""PDF error classification and safe temporary-file repair helpers."""

from __future__ import annotations

from pathlib import Path

import operations

_NON_REPAIRABLE_ERROR_MARKERS: tuple[str, ...] = (
    "informe a senha",
    "as senhas não coincidem",
    "senha incorreta",
    "senha do pdf",
    "exige senha",
    "protegido por senha",
    "wrong password",
    "password",
    "informe um nome",
    "nome inválido",
    "selecione ao menos",
    "exatamente 2",
    "margens inválidas",
    "posicione ao menos",
    "ajuste a área",
    "não encontrado",
    "não encontrada",
    "modo de ocr inválido",
    "já existe um processo",
    "pasta inválida",
    "não pode ser vazio",
    "remover todas as páginas",
    "extrair todas",
    "página inválida",
    "intervalo inválido",
)


def _is_repairable_pdf_error(operation_id: str | None, paths: list[str], exc: Exception) -> bool:
    """Return True when a PDF-processing error looks worth offering an automatic repair + retry."""
    if operation_id == "repair":
        return False
    if isinstance(exc, (FileNotFoundError, PermissionError)):
        return False
    pdf_exists = False
    for raw in paths or []:
        p = Path(str(raw or "").strip())
        if p.suffix.lower() == ".pdf" and p.is_file():
            pdf_exists = True
            break
    if not pdf_exists:
        return False
    msg = str(exc or "").lower()
    if any(marker in msg for marker in _NON_REPAIRABLE_ERROR_MARKERS):
        return False
    return True


def _repair_pdf_to_temp(source: Path, dest: Path) -> Path:
    """Rebuild a PDF into ``dest`` using MuPDF first, falling back to non-strict pypdf copy."""
    import pymupdf

    dest.parent.mkdir(parents=True, exist_ok=True)
    mupdf_error: Exception | None = None
    try:
        with operations._open_unlocked(source) as document:
            data = document.tobytes(garbage=4, clean=True, deflate=True)
        if data:
            dest.write_bytes(data)
            return dest
    except Exception as exc:
        mupdf_error = exc
        msg = str(exc).lower()
        if "senha" in msg or "password" in msg:
            raise

    try:
        from pypdf import PdfReader, PdfWriter

        reader = PdfReader(str(source), strict=False)
        if getattr(reader, "is_encrypted", False):
            raise ValueError("o PDF está protegido por senha; desbloqueie-o primeiro")
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        with dest.open("wb") as fh:
            writer.write(fh)
        # Validate the rebuilt file opens cleanly in MuPDF
        with pymupdf.open(dest) as check_doc:
            if check_doc.page_count == 0 and len(reader.pages) > 0:
                raise RuntimeError("o arquivo reparado ficou sem páginas")
        return dest
    except Exception as fallback_exc:
        if mupdf_error is not None and "senha" not in str(fallback_exc).lower():
            raise mupdf_error from fallback_exc
        raise
