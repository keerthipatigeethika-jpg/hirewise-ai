"""REST API endpoints for viewing extracted candidate profiles."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Candidate
from app.schemas.candidate import CandidateListResponse, CandidateResponse


router = APIRouter(prefix="/candidates", tags=["Candidates"])


@router.get("", response_model=CandidateListResponse, summary="List extracted candidate profiles")
def list_candidates(
    search: str | None = Query(default=None, description="Filter by name, skill, or email"),
    db: Session = Depends(get_db),
) -> CandidateListResponse:
    """Return all analyzed candidate profiles ordered newest first."""
    rows = list(
        db.scalars(select(Candidate).order_by(Candidate.created_at.desc(), Candidate.id.desc())).all()
    )
    if search:
        term = search.strip().lower()
        rows = [
            row
            for row in rows
            if term in (row.full_name or "").lower()
            or term in (row.email or "").lower()
            or any(term in skill.lower() for skill in (row.technical_skills or []))
        ]
    items = [CandidateResponse.model_validate(row) for row in rows]
    return CandidateListResponse(total=len(items), items=items)


@router.get("/{candidate_id}", response_model=CandidateResponse, summary="Get one candidate profile")
def get_candidate(candidate_id: int, db: Session = Depends(get_db)) -> CandidateResponse:
    """Return full structured details for a single candidate."""
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate #{candidate_id} was not found.",
        )
    return CandidateResponse.model_validate(candidate)
