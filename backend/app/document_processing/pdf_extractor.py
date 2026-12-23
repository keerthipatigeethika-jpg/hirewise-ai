"""PDF text extraction using PyMuPDF."""

from pathlib import Path
import pymupdf


class PDFExtractionError(Exception):
    """Raised when text cannot be extracted from a PDF file."""


def extract_text_from_pdf(file_path: Path) -> str:
    """Extract clean plain text from every page of a PDF file.

    Handles corrupt files, password-protected PDFs, and empty/scanned PDFs
    with beginner-friendly error messages.
    """
    if not file_path.exists():
        raise PDFExtractionError("The uploaded PDF file could not be found on the server.")

    try:
        with pymupdf.open(file_path) as document:
            if document.is_encrypted:
                raise PDFExtractionError(
                    "This PDF is password-protected. Please unlock it and upload it again."
                )

            if document.page_count == 0:
                raise PDFExtractionError("This PDF contains no pages.")

            pages_text: list[str] = []
            for page in document:
                text = page.get_text("text")
                if text and text.strip():
                    pages_text.append(text.strip())

    except PDFExtractionError:
        raise
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise PDFExtractionError(
            "This PDF appears to be corrupted or unreadable. Please export a fresh copy and try again."
        ) from exc
    except Exception as exc:
        raise PDFExtractionError(
            "Could not read this PDF file. It may be damaged or in an unsupported format."
        ) from exc

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        raise PDFExtractionError(
            "No readable text was found in this PDF. It may be empty or a scanned image without text."
        )

    return full_text
