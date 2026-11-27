"""Turn an uploaded file into plain text. Failures raise ExtractionError with a safe message."""

import logging

from django.conf import settings
from pypdf import PdfReader

from .models import Document

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """The file was accepted but its text could not be extracted."""


def extract_text(file_type: str, fileobj) -> str:
    if file_type == Document.FileType.PDF:
        text = _extract_pdf(fileobj)
    else:
        text = _extract_text_file(fileobj)

    text = text.replace("\x00", "")  # PostgreSQL text columns cannot store NUL characters
    if not text.strip():
        raise ExtractionError("No text could be extracted. A scanned PDF needs OCR, which is not supported.")
    if len(text) > settings.MAX_EXTRACTED_CHARS:
        raise ExtractionError("The document contains too much text to process.")
    return text


def _extract_pdf(fileobj) -> str:
    try:
        reader = PdfReader(fileobj)
        if reader.is_encrypted:
            raise ExtractionError("The PDF is password protected.")
        if len(reader.pages) > settings.MAX_PDF_PAGES:
            raise ExtractionError(f"The PDF has more than {settings.MAX_PDF_PAGES} pages.")
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    except ExtractionError:
        raise
    except Exception as exc:  # pypdf raises many different error types on damaged files
        logger.warning("PDF parsing failed: %s", type(exc).__name__)
        raise ExtractionError("The PDF is corrupted or could not be read.") from exc


def _extract_text_file(fileobj) -> str:
    raw = fileobj.read()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ExtractionError("The file is not valid UTF-8 text.") from exc
