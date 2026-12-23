"""Unified dispatcher for extracting clean plain text from PDF and DOCX resumes."""

import re
from pathlib import Path

from app.document_processing.docx_extractor import (
    DOCXExtractionError,
    extract_text_from_docx,
)
from app.document_processing.pdf_extractor import (
    PDFExtractionError,
    extract_text_from_pdf,
)


class DocumentExtractionError(Exception):
    """Unified, user-friendly error raised when any resume cannot be read."""


def normalize_extracted_text(raw_text: str) -> str:
    """Tidy up extra spaces and excessive blank lines while keeping structure readable."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse runs of spaces/tabs inside each line.
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    # Limit consecutive blank lines to at most one.
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def extract_text_from_file(file_path: Path, file_type: str) -> str:
    """Extract and normalize text from a PDF or DOCX resume file."""
    normalized_type = file_type.lower().lstrip(".")

    try:
        if normalized_type == "pdf":
            raw_text = extract_text_from_pdf(file_path)
        elif normalized_type == "docx":
            raw_text = extract_text_from_docx(file_path)
        else:
            raise DocumentExtractionError(
                f"Unsupported file type '.{normalized_type}'. Only PDF and DOCX files are supported."
            )
    except (PDFExtractionError, DOCXExtractionError) as exc:
        raise DocumentExtractionError(str(exc)) from exc

    cleaned = normalize_extracted_text(raw_text)
    if not cleaned:
        raise DocumentExtractionError(
            "No readable text could be extracted from this file. Please check that it is not empty."
        )
    return cleaned
