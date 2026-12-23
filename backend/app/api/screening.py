"""REST API endpoints for running the 5-agent screening workflow and listing ranked candidates."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import ScreeningResult
from app.schemas.review import CompareRequest, CompareResponse
from app.schemas.screening import (
    BatchScreeningResponse,
    DashboardStatsResponse,
    ScreeningDetailResponse,
    ScreeningListResponse,
)
from app.services import job_service, resume_service, screening_service
from app.services.gemini_client import AIRateLimitError, AIServiceError


router = APIRouter(prefix="/screening", tags=["Screening & Agents"])


@router.get(
    "/dashboard/stats",
    response_model=DashboardStatsResponse,
    summary="Get live summary counts, score chart data, and recent activity",
)
def dashboard_stats(db: Session = Depends(get_db)) -> DashboardStatsResponse:
    """Power the HireWise AI Dashboard cards, chart, and recent activity feed."""
    return screening_service.get_dashboard_stats(db)


@router.post(
    "/run/{job_id}",
    response_model=BatchScreeningResponse,
    summary="Run the 5-agent LangGraph screening workflow for all resumes of a job",
)
def run_job_screening(
    job_id: int,
    demo: bool = Query(default=False, description="Force Demo Mode even if a Gemini key is configured"),
    db: Session = Depends(get_db),
) -> BatchScreeningResponse:
    """Coordinate all 5 agents for every uploaded resume belonging to a job opening."""
    job = job_service.get_job_model(db, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job opening #{job_id} was not found.",
        )

    return screening_service.screen_all_resumes_for_job(db, job, force_demo=demo)


@router.post(
    "/resume/{resume_id}",
    response_model=ScreeningDetailResponse,
    summary="Run the 5-agent workflow on one resume",
)
def run_single_screening(
    resume_id: int,
    demo: bool = Query(default=False, description="Force Demo Mode"),
    db: Session = Depends(get_db),
) -> ScreeningDetailResponse:
    """Screen one uploaded resume against its linked job opening and save the report."""
    resume = resume_service.get_resume_model(db, resume_id)
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Resume #{resume_id} was not found.",
        )
    job = job_service.get_job_model(db, resume.job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The job opening linked to this resume no longer exists.",
        )

    try:
        return screening_service.screen_single_resume(db, resume, job, force_demo=demo)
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
    "",
    response_model=ScreeningListResponse,
    summary="List ranked screening results with filtering and sorting",
)
def list_results(
    job_id: int | None = Query(default=None, description="Filter by job opening ID"),
    screening_status: str | None = Query(
        default=None,
        alias="status",
        description="Pending, Shortlisted, Rejected, or On hold",
    ),
    min_score: float | None = Query(default=None, ge=0, le=100),
    search: str | None = Query(default=None, description="Search candidate name, skill, or job"),
    sort_by: str = Query(
        default="score_desc",
        description="score_desc | score_asc | experience_desc | newest",
    ),
    db: Session = Depends(get_db),
) -> ScreeningListResponse:
    """Return ranked candidate rows for the Candidate Ranking table."""
    items = screening_service.list_screening_results(
        db,
        job_id=job_id,
        status_filter=screening_status,
        min_score=min_score,
        search=search,
        sort_by=sort_by,
    )
    settings = get_settings()
    return ScreeningListResponse(
        total=len(items),
        is_demo_mode=settings.is_demo_mode or any(i.is_demo_mode for i in items),
        items=items,
    )


@router.post(
    "/compare",
    response_model=CompareResponse,
    summary="Compare 2 to 4 screened candidates side by side",
)
def compare_candidates(
    payload: CompareRequest,
    db: Session = Depends(get_db),
) -> CompareResponse:
    """Return full details and shared skills for side-by-side recruiter comparison."""
    unique_ids = list(dict.fromkeys(payload.screening_ids))
    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select at least 2 different candidates to compare.",
        )

    rows: list[ScreeningResult] = []
    for sid in unique_ids:
        row = db.get(ScreeningResult, sid)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Screening result #{sid} was not found.",
            )
        rows.append(row)

    details = [screening_service.to_screening_detail(r) for r in rows]
    skill_sets = [set(s.lower() for s in d.matching_skills) for d in details]
    shared_lower = set.intersection(*skill_sets) if skill_sets else set()
    shared_skills = [
        skill for skill in details[0].matching_skills if skill.lower() in shared_lower
    ]
    job_titles = {d.job_title for d in details}
    job_title = next(iter(job_titles)) if len(job_titles) == 1 else "Multiple Job Openings"

    return CompareResponse(
        total=len(details),
        job_title=job_title,
        candidates=details,
        shared_skills=shared_skills,
    )


@router.get(
    "/{screening_id}",
    response_model=ScreeningDetailResponse,
    summary="Get full explainable screening report and 5-agent trace",
)
def get_screening_detail(
    screening_id: int,
    db: Session = Depends(get_db),
) -> ScreeningDetailResponse:
    """Return complete screening details, evidence quotes, interview questions, and workflow trace."""
    row = db.get(ScreeningResult, screening_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Screening result #{screening_id} was not found.",
        )
    return screening_service.to_screening_detail(row)
