"""Business logic for uploading, validating, extracting, listing, and deleting resumes."""

from pathlib import Path
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Job, Resume
from app.document_processing.text_extractor import (
    DocumentExtractionError,
    extract_text_from_file,
)
from app.schemas.resume import (
    BatchResumeUploadResponse,
    ResumeDetailResponse,
    ResumeResponse,
    ResumeUploadItemResult,
)
from app.utils.file_utils import (
    FileValidationError,
    build_safe_stored_filename,
    safe_delete_file,
    validate_resume_file,
)


def _text_stats(text: str) -> tuple[int, int, str]:
    """Return (character_count, word_count, short_preview) for extracted text."""
    if not text:
        return 0, 0, ""
    words = text.split()
    preview = text[:280].strip()
    if len(text) > 280:
        preview += "..."
    return len(text), len(words), preview


def to_resume_response(resume: Resume) -> ResumeResponse:
    """Convert a SQLAlchemy Resume row into a summary Pydantic schema."""
    char_count, word_count, preview = _text_stats(resume.extracted_text or "")
    return ResumeResponse(
        id=resume.id,
        job_id=resume.job_id,
        candidate_id=resume.candidate_id,
        original_filename=resume.original_filename,
        file_type=resume.file_type,
        file_size_bytes=resume.file_size_bytes,
        processing_status=resume.processing_status,
        error_message=resume.error_message,
        char_count=char_count,
        word_count=word_count,
        text_preview=preview,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
    )


def to_resume_detail_response(resume: Resume) -> ResumeDetailResponse:
    """Convert a SQLAlchemy Resume row into a full detail schema with extracted text."""
    summary = to_resume_response(resume)
    return ResumeDetailResponse(
        **summary.model_dump(),
        extracted_text=resume.extracted_text or "",
    )


async def process_uploaded_resumes(
    db: Session,
    job: Job,
    files: list[UploadFile],
) -> BatchResumeUploadResponse:
    """Validate, save, and extract text from one or more uploaded resumes.

    A single bad file (wrong format, empty, or corrupted) NEVER stops or crashes
    the other valid files in the same batch.
    """
    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    results: list[ResumeUploadItemResult] = []
    succeeded = 0
    failed = 0

    for upload in files:
        filename = Path(upload.filename or "").name or "unnamed_file"
        try:
            file_bytes = await upload.read()
        except Exception:
            failed += 1
            results.append(
                ResumeUploadItemResult(
                    filename=filename,
                    success=False,
                    processing_status="failed",
                    error_message="Could not read the uploaded file stream. Please try uploading again.",
                )
            )
            continue

        file_size = len(file_bytes)

        # Step 1: Validate extension, filename, and size.
        try:
            file_type = validate_resume_file(
                filename=filename,
                file_size_bytes=file_size,
                max_size_mb=settings.max_upload_size_mb,
            )
        except FileValidationError as exc:
            failed += 1
            results.append(
                ResumeUploadItemResult(
                    filename=filename,
                    success=False,
                    processing_status="failed",
                    file_size_bytes=file_size,
                    error_message=str(exc),
                )
            )
            continue

        # Step 2: Save safely to disk with a unique name.
        stored_filename = build_safe_stored_filename(filename, file_type)
        stored_path = upload_dir / stored_filename
        try:
            stored_path.write_bytes(file_bytes)
        except OSError:
            failed += 1
            results.append(
                ResumeUploadItemResult(
                    filename=filename,
                    success=False,
                    processing_status="failed",
                    file_type=file_type,
                    file_size_bytes=file_size,
                    error_message="Server could not save this file to disk. Please try again.",
                )
            )
            continue

        # Step 3: Extract text using PyMuPDF (PDF) or python-docx (DOCX).
        try:
            extracted_text = extract_text_from_file(stored_path, file_type)
        except DocumentExtractionError as exc:
            # Remove unreadable file from disk so uploads/ stays clean,
            # while logging the failure in the database for visibility.
            safe_delete_file(stored_path)
            resume = Resume(
                job_id=job.id,
                original_filename=filename,
                stored_filename=stored_filename,
                file_type=file_type,
                file_size_bytes=file_size,
                extracted_text="",
                processing_status="failed",
                error_message=str(exc),
            )
            db.add(resume)
            db.commit()
            db.refresh(resume)

            failed += 1
            results.append(
                ResumeUploadItemResult(
                    filename=filename,
                    success=False,
                    processing_status="failed",
                    resume_id=resume.id,
                    file_type=file_type,
                    file_size_bytes=file_size,
                    error_message=str(exc),
                )
            )
            continue

        # Step 4: Save successful extraction to SQLite.
        resume = Resume(
            job_id=job.id,
            original_filename=filename,
            stored_filename=stored_filename,
            file_type=file_type,
            file_size_bytes=file_size,
            extracted_text=extracted_text,
            processing_status="extracted",
            error_message=None,
        )
        db.add(resume)
        db.commit()
        db.refresh(resume)

        char_count, word_count, preview = _text_stats(extracted_text)
        succeeded += 1
        results.append(
            ResumeUploadItemResult(
                filename=filename,
                success=True,
                processing_status="extracted",
                resume_id=resume.id,
                file_type=file_type,
                file_size_bytes=file_size,
                char_count=char_count,
                word_count=word_count,
                text_preview=preview,
            )
        )

    return BatchResumeUploadResponse(
        job_id=job.id,
        total=len(files),
        succeeded=succeeded,
        failed=failed,
        results=results,
    )


def list_resumes(
    db: Session,
    job_id: int | None = None,
    processing_status: str | None = None,
) -> list[ResumeResponse]:
    """List uploaded resumes newest first, optionally filtered by job or status."""
    query = select(Resume).order_by(Resume.created_at.desc(), Resume.id.desc())
    if job_id is not None:
        query = query.where(Resume.job_id == job_id)
    if processing_status:
        query = query.where(Resume.processing_status == processing_status.lower())
    rows = list(db.scalars(query).all())
    return [to_resume_response(row) for row in rows]


def get_resume_model(db: Session, resume_id: int) -> Resume | None:
    """Fetch a raw Resume row by ID."""
    return db.get(Resume, resume_id)


def delete_resume(db: Session, resume: Resume) -> None:
    """Delete a resume record from SQLite and remove its stored file on disk."""
    settings = get_settings()
    stored_path = Path(settings.upload_dir) / resume.stored_filename
    db.delete(resume)
    db.commit()
    safe_delete_file(stored_path)
