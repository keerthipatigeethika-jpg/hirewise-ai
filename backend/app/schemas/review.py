"""Pydantic schemas for human review decisions, overrides, and candidate comparison."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.screening import ScreeningDetailResponse


DecisionStatus = Literal["Pending", "Shortlisted", "Rejected", "On hold"]


class ReviewDecisionCreate(BaseModel):
    """Payload submitted when a human recruiter updates a candidate's screening status."""

    new_status: DecisionStatus
    reviewer_name: str = Field(default="Recruiter", min_length=1, max_length=120)
    is_override: bool = Field(
        default=False,
        description="True when the recruiter overrides the AI suggestion.",
    )
    reason: str = Field(
        default="",
        max_length=1000,
        description="Required when overriding or rejecting a candidate.",
    )

    @model_validator(mode="after")
    def validate_override_reason(self) -> "ReviewDecisionCreate":
        self.reviewer_name = self.reviewer_name.strip() or "Recruiter"
        self.reason = self.reason.strip()
        if self.is_override and len(self.reason) < 5:
            raise ValueError(
                "Please provide a short reason (at least 5 characters) when overriding the AI recommendation."
            )
        return self


class ReviewDecisionResponse(BaseModel):
    """Saved human review record with timestamp for auditability."""

    id: int
    screening_result_id: int
    reviewer_name: str
    previous_status: str
    new_status: str
    is_override: bool
    reason: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReviewUpdateResponse(BaseModel):
    """Response returned after saving a human review decision."""

    decision: ReviewDecisionResponse
    screening: ScreeningDetailResponse


class CompareRequest(BaseModel):
    """IDs of 2 to 4 screening results to compare side by side."""

    screening_ids: list[int] = Field(..., min_length=2, max_length=4)


class CompareResponse(BaseModel):
    """Side-by-side comparison payload for selected candidates."""

    total: int
    job_title: str
    candidates: list[ScreeningDetailResponse]
    shared_skills: list[str]
    disclaimer: str = (
        "AI assists screening. The recruiter makes the final decision. "
        "Comparison uses job-related requirements only."
    )
