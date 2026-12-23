"""REST API endpoints for uploading resumes and inspecting extracted text."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.candidate import AnalyzeResumeResponse, BatchAnalyzeResponse
from app.schemas.resume import (
    BatchResumeUploadResponse,
    ResumeDetailResponse,
    ResumeListResponse,
)
from app.services import job_service, resume_analyzer, resume_service
from app.services.gemini_client import AIRateLimitError, AIServiceError


router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.post(
    "/upload",
    response_model=BatchResumeUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload one or more PDF/DOCX resumes and extract text",
)
async def upload_resumes(
    job_id: int = Form(..., description="ID of the job opening these resumes belong to"),
    files: list[UploadFile] = File(..., description="One or more .pdf or .docx resume files"),
    db: Session = Depends(get_db),
) -> BatchResumeUploadResponse:
    """Upload multiple resumes, validate formats, extract text, and return per-file status."""
    job = job_service.get_job_model(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job opening #{job_id} was not found. Please create or select a valid job first.",
        )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please attach at least one PDF or DOCX resume file.",
        )

    return await resume_service.process_uploaded_resumes(db, job, files)


@router.get("", response_model=ResumeListResponse, summary="List uploaded resumes")
def list_resumes(
    job_id: int | None = Query(default=None, description="Filter resumes for one job opening"),
    processing_status: str | None = Query(
        default=None,
        alias="status",
        description="Filter by status (extracted, failed, analyzed, screened)",
    ),
    db: Session = Depends(get_db),
) -> ResumeListResponse:
    """Return uploaded resumes with word/character counts and short text previews."""
    items = resume_service.list_resumes(
        db,
        job_id=job_id,
        processing_status=processing_status,
    )
    return ResumeListResponse(total=len(items), items=items)


@router.post(
    "/analyze-job/{job_id}",
    response_model=BatchAnalyzeResponse,
    summary="Analyze all extracted resumes for a job opening",
)
def analyze_job_resumes(job_id: int, db: Session = Depends(get_db)) -> BatchAnalyzeResponse:
    """Run AI (or Demo Mode) structured analysis on every readable resume for a job."""
    job = job_service.get_job_model(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job opening #{job_id} was not found.",
        )

    from sqlalchemy import select
    from app.db.models import Resume

    resumes = list(
        db.scalars(
            select(Resume).where(Resume.job_id == job_id).order_by(Resume.id.asc())
        ).all()
    )
    if not resumes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No resumes have been uploaded for this job yet.",
        )
    return resume_analyzer.analyze_job_resumes(db, job_id, resumes)


@router.post(
    "/{resume_id}/analyze",
    response_model=AnalyzeResumeResponse,
    summary="Analyze one resume with Gemini AI (or Demo Mode)",
)
def analyze_single_resume(
    resume_id: int,
    db: Session = Depends(get_db),
) -> AnalyzeResumeResponse:
    """Extract structured candidate profile JSON from an uploaded resume."""
    resume = resume_service.get_resume_model(db, resume_id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Resume #{resume_id} was not found.",
        )
    try:
        return resume_analyzer.analyze_and_save_resume(db, resume)
    except AIRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except AIServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.get(
    "/{resume_id}",
    response_model=ResumeDetailResponse,
    summary="Get one resume and its full extracted text",
)
def get_resume(resume_id: int, db: Session = Depends(get_db)) -> ResumeDetailResponse:
    """Return metadata and full extracted plain text for a single resume."""
    resume = resume_service.get_resume_model(db, resume_id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Resume #{resume_id} was not found.",
        )
    return resume_service.to_resume_detail_response(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_200_OK, summary="Delete a resume")
def delete_resume(resume_id: int, db: Session = Depends(get_db)) -> dict[str, str | int]:
    """Delete a resume record and its stored file."""
    resume = resume_service.get_resume_model(db, resume_id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Resume #{resume_id} was not found.",
        )
    filename = resume.original_filename
    resume_service.delete_resume(db, resume)
    return {
        "message": f"Deleted resume '{filename}' (#{resume_id}).",
        "deleted_id": resume_id,
    }
