"""REST API endpoints for human review decisions, overrides, and audit history."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ReviewDecision, ScreeningResult
from app.schemas.review import (
    ReviewDecisionCreate,
    ReviewDecisionResponse,
    ReviewUpdateResponse,
)
from app.services import screening_service


router = APIRouter(prefix="/reviews", tags=["Human Review & Oversight"])


def _looks_like_override(match_score: float, new_status: str) -> bool:
    """Detect when a recruiter's decision differs from the score band's suggestion."""
    if match_score >= 75 and new_status == "Rejected":
        return True
    if match_score < 50 and new_status == "Shortlisted":
        return True
    return False


@router.post(
    "/{screening_id}",
    response_model=ReviewUpdateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a human screening decision or override (with reason)",
)
def submit_review_decision(
    screening_id: int,
    payload: ReviewDecisionCreate,
    db: Session = Depends(get_db),
) -> ReviewUpdateResponse:
    """Update a candidate's status and log the human decision with timestamp."""
    screening = db.get(ScreeningResult, screening_id)
    if screening is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Screening result #{screening_id} was not found.",
        )

    detected_override = payload.is_override or _looks_like_override(
        screening.match_score, payload.new_status
    )
    if detected_override and len(payload.reason) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Please enter a short reason (at least 5 characters) when overriding "
                "the AI recommendation."
            ),
        )

    previous_status = screening.status
    decision = ReviewDecision(
        screening_result_id=screening.id,
        reviewer_name=payload.reviewer_name,
        previous_status=previous_status,
        new_status=payload.new_status,
        is_override=detected_override,
        reason=payload.reason,
    )
    screening.status = payload.new_status

    db.add(decision)
    db.commit()
    db.refresh(decision)
    db.refresh(screening)

    return ReviewUpdateResponse(
        decision=ReviewDecisionResponse.model_validate(decision),
        screening=screening_service.to_screening_detail(screening),
    )


@router.get(
    "/{screening_id}/history",
    response_model=list[ReviewDecisionResponse],
    summary="Get full timestamped audit trail for one screening result",
)
def get_review_history(
    screening_id: int,
    db: Session = Depends(get_db),
) -> list[ReviewDecisionResponse]:
    """Return every human review decision made for this candidate-job pair, newest first."""
    screening = db.get(ScreeningResult, screening_id)
    if screening is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Screening result #{screening_id} was not found.",
        )
    rows = list(
        db.scalars(
            select(ReviewDecision)
            .where(ReviewDecision.screening_result_id == screening_id)
            .order_by(ReviewDecision.created_at.desc(), ReviewDecision.id.desc())
        ).all()
    )
    return [ReviewDecisionResponse.model_validate(row) for row in rows]
