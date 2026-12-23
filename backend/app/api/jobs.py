"""REST API endpoints for managing Job Openings."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.job import (
    JobCreate,
    JobListResponse,
    JobResponse,
    JobUpdate,
    SeedJobsResponse,
)
from app.services import job_service


router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=JobListResponse, summary="List all job openings")
def list_jobs(
    search: str | None = Query(default=None, description="Search by title, department, or skill"),
    job_status: str | None = Query(default=None, alias="status", description="Filter by open or closed"),
    db: Session = Depends(get_db),
) -> JobListResponse:
    """Return all job openings with resume and screening counts."""
    items = job_service.list_jobs(db, search=search, status=job_status)
    return JobListResponse(total=len(items), items=items)


@router.post(
    "/seed-samples",
    response_model=SeedJobsResponse,
    summary="Load sample jobs from sample-data/",
)
def seed_sample_jobs(db: Session = Depends(get_db)) -> SeedJobsResponse:
    """Load the 2 sample job descriptions from `sample-data/job-descriptions/`.

    Safe to call more than once: existing matching jobs are skipped.
    """
    try:
        created, skipped, jobs = job_service.seed_sample_jobs(db)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return SeedJobsResponse(created=created, skipped_existing=skipped, jobs=jobs)


@router.get("/{job_id}", response_model=JobResponse, summary="Get a single job opening")
def get_job(job_id: int, db: Session = Depends(get_db)) -> JobResponse:
    """Return details for one job opening by ID."""
    job = job_service.get_job_response(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job opening #{job_id} was not found.",
        )
    return job


@router.post(
    "",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new job opening",
)
def create_job(payload: JobCreate, db: Session = Depends(get_db)) -> JobResponse:
    """Create a new job opening with validated fields and scoring weights totaling 100."""
    return job_service.create_job(db, payload)


@router.put("/{job_id}", response_model=JobResponse, summary="Update a job opening")
def update_job(
    job_id: int,
    payload: JobUpdate,
    db: Session = Depends(get_db),
) -> JobResponse:
    """Update one or more fields of an existing job opening."""
    job = job_service.get_job_model(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job opening #{job_id} was not found.",
        )
    try:
        return job_service.update_job(db, job, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.delete("/{job_id}", status_code=status.HTTP_200_OK, summary="Delete a job opening")
def delete_job(job_id: int, db: Session = Depends(get_db)) -> dict[str, str | int]:
    """Delete a job opening and any resumes/results attached to it."""
    job = job_service.get_job_model(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job opening #{job_id} was not found.",
        )
    job_service.delete_job(db, job)
    return {
        "message": f"Deleted job opening '{job.title}' (#{job_id}).",
        "deleted_id": job_id,
    }
