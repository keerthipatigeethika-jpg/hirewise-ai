"""Pydantic schemas for screening results, LangGraph trace, reports, and dashboard stats."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.candidate import CandidateResponse


class ReportResponse(BaseModel):
    """Explainable AI screening report stored for a candidate-job pair."""

    id: int
    screening_result_id: int
    summary: str = ""
    experience_assessment: str = ""
    education_assessment: str = ""
    strengths: list[dict[str, Any]] = Field(default_factory=list)
    verification_areas: list[dict[str, Any]] = Field(default_factory=list)
    interview_questions: list[str] = Field(default_factory=list)
    evidence_quotes: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReviewDecisionSummary(BaseModel):
    """Audit entry for a human recruiter decision or override."""

    id: int
    reviewer_name: str
    previous_status: str
    new_status: str
    is_override: bool
    reason: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScreeningItemResponse(BaseModel):
    """Candidate row displayed in the ranking table."""

    id: int
    job_id: int
    job_title: str
    candidate_id: int
    resume_id: int
    resume_filename: str
    candidate_name: str
    candidate_email: str | None = None
    candidate_phone: str | None = None
    total_experience_years: float = 0.0
    technical_skills: list[str] = Field(default_factory=list)
    education_summary: str = ""

    match_score: float
    weights_used: dict[str, Any] = Field(default_factory=dict)
    score_breakdown: dict[str, Any] = Field(default_factory=dict)
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    preferred_skills_matched: list[str] = Field(default_factory=list)
    status: str
    ai_recommendation: str
    is_demo_mode: bool
    created_at: datetime
    updated_at: datetime


class ScreeningDetailResponse(ScreeningItemResponse):
    """Full candidate screening record including profile, report, workflow trace, and reviews."""

    candidate: CandidateResponse
    report: ReportResponse | None = None
    workflow_trace: list[dict[str, Any]] = Field(default_factory=list)
    review_decisions: list[ReviewDecisionSummary] = Field(default_factory=list)
    disclaimer: str = (
        "AI assists screening. The recruiter makes the final decision. "
        "This score is a job-relevance indicator, not an objective measure of candidate quality."
    )


class ScreeningListResponse(BaseModel):
    """Wrapper returned by GET /api/screening."""

    total: int
    is_demo_mode: bool = False
    items: list[ScreeningItemResponse]


class RunScreeningItem(BaseModel):
    """Outcome for one resume processed by the 5-agent workflow."""

    resume_id: int
    filename: str
    success: bool
    screening_id: int | None = None
    match_score: float | None = None
    status: str | None = None
    is_demo_mode: bool = False
    error_message: str | None = None


class BatchScreeningResponse(BaseModel):
    """Summary returned after running the LangGraph workflow on a job's resumes."""

    job_id: int
    job_title: str
    total: int
    succeeded: int
    failed: int
    is_demo_mode: bool
    notice: str | None = None
    results: list[RunScreeningItem]


class ScoreBucket(BaseModel):
    """One bar in the dashboard score distribution chart."""

    label: str
    count: int
    color: str


class RecentActivityItem(BaseModel):
    """Recent screening or review event shown on the Dashboard."""

    id: int
    type: str  # "screened" | "reviewed"
    title: str
    subtitle: str
    score: float | None = None
    status: str
    timestamp: datetime


class DashboardStatsResponse(BaseModel):
    """Aggregated metrics for the HireWise AI Dashboard."""

    total_candidates: int
    total_jobs: int
    resumes_processed: int
    candidates_shortlisted: int
    is_demo_mode: bool
    score_distribution: list[ScoreBucket]
    recent_activity: list[RecentActivityItem]
