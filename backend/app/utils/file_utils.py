"""Helper utilities for validating and safely saving uploaded resume files."""

import re
import uuid
from pathlib import Path


ALLOWED_EXTENSIONS = {".pdf", ".docx"}


class FileValidationError(Exception):
    """Raised when an uploaded file fails format, name, or size checks."""


def get_file_extension(filename: str) -> str:
    """Return the lowercase file extension (e.g. '.pdf')."""
    return Path(filename or "").suffix.lower()


def validate_resume_file(
    filename: str,
    file_size_bytes: int,
    max_size_mb: int = 10,
) -> str:
    """Validate uploaded resume filename, format, and size.

    Returns the normalized file type ('pdf' or 'docx').
    Raises FileValidationError with a plain-English message if invalid.
    """
    if not filename or not filename.strip():
        raise FileValidationError("This file has no filename. Please choose a valid PDF or DOCX resume.")

    ext = get_file_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        shown_ext = ext if ext else "no extension"
        raise FileValidationError(
            f"Unsupported file format ({shown_ext}). Please upload only PDF (.pdf) or Word (.docx) files."
        )

    if file_size_bytes <= 0:
        raise FileValidationError(
            "This file is completely empty (0 bytes). Please upload a readable resume."
        )

    max_bytes = max_size_mb * 1024 * 1024
    if file_size_bytes > max_bytes:
        size_mb = file_size_bytes / (1024 * 1024)
        raise FileValidationError(
            f"File is too large ({size_mb:.1f} MB). Maximum allowed size is {max_size_mb} MB."
        )

    return ext.lstrip(".")  # "pdf" or "docx"


def build_safe_stored_filename(original_filename: str, file_type: str) -> str:
    """Build a collision-free, path-safe filename for storing on disk.

    Example: 'Aarav Mehta CV.pdf' -> 'a1b2c3d4_aarav_mehta_cv.pdf'
    """
    stem = Path(original_filename).stem
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", stem).strip("_").lower()[:50]
    if not safe_stem:
        safe_stem = "resume"
    short_id = uuid.uuid4().hex[:10]
    return f"{short_id}_{safe_stem}.{file_type}"


def safe_delete_file(file_path: Path) -> None:
    """Delete a stored upload file if it exists without crashing on missing files."""
    try:
        if file_path.exists() and file_path.is_file():
            file_path.unlink()
    except OSError:
        # Leave cleanup issues non-fatal so API responses stay reliable.
        pass
