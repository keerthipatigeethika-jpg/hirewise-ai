"""Pydantic schemas for resume upload, listing, and extracted text inspection."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ResumeResponse(BaseModel):
    """Summary metadata for an uploaded resume (without the full raw text)."""

    id: int
    job_id: int
    candidate_id: int | None = None
    original_filename: str
    file_type: str
    file_size_bytes: int
    processing_status: str
    error_message: str | None = None
    char_count: int = 0
    word_count: int = 0
    text_preview: str = ""
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResumeDetailResponse(ResumeResponse):
    """Full resume details including complete extracted plain text."""

    extracted_text: str = ""


class ResumeListResponse(BaseModel):
    """Wrapper returned by GET /api/resumes."""

    total: int
    items: list[ResumeResponse]


class ResumeUploadItemResult(BaseModel):
    """Per-file outcome returned after a single or batch resume upload."""

    filename: str
    success: bool
    processing_status: str  # extracted | failed
    resume_id: int | None = None
    file_type: str | None = None
    file_size_bytes: int = 0
    char_count: int = 0
    word_count: int = 0
    text_preview: str = ""
    error_message: str | None = None


class BatchResumeUploadResponse(BaseModel):
    """Summary of a multi-file resume upload request."""

    job_id: int
    total: int
    succeeded: int
    failed: int
    results: list[ResumeUploadItemResult]
