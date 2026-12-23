"""DOCX (Word document) text extraction using python-docx."""

from pathlib import Path
from zipfile import BadZipFile
from docx import Document
from docx.opc.exceptions import PackageNotFoundError


class DOCXExtractionError(Exception):
    """Raised when text cannot be extracted from a DOCX file."""


def _collect_table_text(document: Document) -> list[str]:
    """Extract text from tables (many resumes use tables for skills or two-column layouts)."""
    rows_text: list[str] = []
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            # Remove consecutive duplicates caused by merged cells.
            deduped: list[str] = []
            for cell_text in cells:
                if not deduped or deduped[-1] != cell_text:
                    deduped.append(cell_text)
            if deduped:
                rows_text.append(" | ".join(deduped))
    return rows_text


def extract_text_from_docx(file_path: Path) -> str:
    """Extract clean plain text from paragraphs, tables, and headers of a DOCX file."""
    if not file_path.exists():
        raise DOCXExtractionError("The uploaded DOCX file could not be found on the server.")

    try:
        document = Document(str(file_path))
    except (PackageNotFoundError, BadZipFile, ValueError, KeyError) as exc:
        raise DOCXExtractionError(
            "This Word (.docx) file appears to be corrupted or unreadable. Please save a fresh copy and try again."
        ) from exc
    except Exception as exc:
        raise DOCXExtractionError(
            "Could not open this Word (.docx) file. Please make sure it is a valid .docx document."
        ) from exc

    sections: list[str] = []

    # Check document headers (some candidates put their name/email in the header).
    header_lines: list[str] = []
    for section in document.sections:
        for para in section.header.paragraphs:
            text = para.text.strip()
            if text and text not in header_lines:
                header_lines.append(text)
    if header_lines:
        sections.append("\n".join(header_lines))

    # Main body paragraphs
    para_lines = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    if para_lines:
        sections.append("\n".join(para_lines))

    # Tables (skills grids, contact columns, education tables)
    table_lines = _collect_table_text(document)
    if table_lines:
        sections.append("\n".join(table_lines))

    full_text = "\n\n".join(sections).strip()
    if not full_text:
        raise DOCXExtractionError(
            "No readable text was found in this Word document. Please check that the file is not blank."
        )

    return full_text
