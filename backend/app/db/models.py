"""SQLAlchemy database models for HireWise AI.

Tables (with relationships and timestamps):
1. Users            - Recruiter accounts (login added in Phase 9)
2. Jobs             - Job openings and configurable scoring weights
3. Candidates       - Structured candidate profiles extracted from resumes
4. Resumes          - Uploaded PDF/DOCX files and extracted raw text
5. ScreeningResults - Candidate-to-job match scores and screening status
6. Reports          - Explainable AI screening reports with resume quotes
7. ReviewDecisions  - Audit trail of human reviews and overrides with reasons
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Recruiter account (authentication will be enabled in Phase 9)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="recruiter", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    jobs: Mapped[list["Job"]] = relationship(back_populates="owner")
    review_decisions: Mapped[list["ReviewDecision"]] = relationship(back_populates="reviewer")


class Job(Base):
    """Job opening created by a recruiter, including transparent scoring weights."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    min_experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    education_requirement: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Transparent, job-related scoring weights (must sum to 100).
    weight_skills: Mapped[float] = mapped_column(Float, default=40.0, nullable=False)
    weight_experience: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    weight_education: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    weight_projects: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False, index=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    owner: Mapped["User | None"] = relationship(back_populates="jobs")
    resumes: Mapped[list["Resume"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    screening_results: Mapped[list["ScreeningResult"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class Candidate(Base):
    """Structured candidate profile extracted from a resume.

    Note: Personal attributes (name, email, phone) are stored ONLY for display
    and contact — never used in scoring, and hidden when Blind Screening is on.
    """

    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200), default="Unknown Candidate", nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    location: Mapped[str | None] = mapped_column(String(150), nullable=True)

    # Structured resume data (populated in Phase 4)
    total_experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    technical_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    soft_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    education: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    experience: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    projects: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    certifications: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    achievements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    inferred_notes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    resumes: Mapped[list["Resume"]] = relationship(back_populates="candidate")
    screening_results: Mapped[list["ScreeningResult"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )


class Resume(Base):
    """Uploaded resume file metadata, raw extracted text, and processing status."""

    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="SET NULL"), nullable=True, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf | docx
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(40), default="uploaded", nullable=False, index=True
    )  # uploaded | extracted | analyzed | screened | failed
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    job: Mapped["Job"] = relationship(back_populates="resumes")
    candidate: Mapped["Candidate | None"] = relationship(back_populates="resumes")
    screening_results: Mapped[list["ScreeningResult"]] = relationship(
        back_populates="resume", cascade="all, delete-orphan"
    )


class ScreeningResult(Base):
    """Evaluation score linking one candidate/resume to one job opening."""

    __tablename__ = "screening_results"
    __table_args__ = (
        UniqueConstraint("job_id", "resume_id", name="uq_screening_job_resume"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )

    match_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    weights_used: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    matching_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_skills_matched: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    # Status managed by humans — AI NEVER automatically rejects candidates.
    status: Mapped[str] = mapped_column(
        String(30), default="Pending", nullable=False, index=True
    )  # Pending | Shortlisted | Rejected | On hold
    ai_recommendation: Mapped[str] = mapped_column(String(80), default="Needs Review", nullable=False)
    is_demo_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    workflow_state: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    job: Mapped["Job"] = relationship(back_populates="screening_results")
    candidate: Mapped["Candidate"] = relationship(back_populates="screening_results")
    resume: Mapped["Resume"] = relationship(back_populates="screening_results")
    report: Mapped["Report | None"] = relationship(
        back_populates="screening_result",
        uselist=False,
        cascade="all, delete-orphan",
    )
    review_decisions: Mapped[list["ReviewDecision"]] = relationship(
        back_populates="screening_result",
        cascade="all, delete-orphan",
        order_by="ReviewDecision.created_at.desc()",
    )


class Report(Base):
    """Explainable screening report containing evidence quotes and interview questions."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    screening_result_id: Mapped[int] = mapped_column(
        ForeignKey("screening_results.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    experience_assessment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    education_assessment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    strengths: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    verification_areas: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    interview_questions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    evidence_quotes: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    screening_result: Mapped["ScreeningResult"] = relationship(back_populates="report")


class ReviewDecision(Base):
    """Audit log of every human recruiter decision and override."""

    __tablename__ = "review_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    screening_result_id: Mapped[int] = mapped_column(
        ForeignKey("screening_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewer_name: Mapped[str] = mapped_column(String(120), default="Recruiter", nullable=False)
    previous_status: Mapped[str] = mapped_column(String(30), nullable=False)
    new_status: Mapped[str] = mapped_column(String(30), nullable=False)
    is_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    screening_result: Mapped["ScreeningResult"] = relationship(back_populates="review_decisions")
    reviewer: Mapped["User | None"] = relationship(back_populates="review_decisions")
