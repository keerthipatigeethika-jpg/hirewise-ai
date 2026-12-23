"""Pydantic schemas for structured AI resume analysis and candidate profiles."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


SourceLabel = Literal["explicit", "inferred"]


class EducationItem(BaseModel):
    """One educational qualification extracted from a resume."""

    degree: str = Field(default="", description="Degree or qualification name")
    field_of_study: str = Field(default="", description="Major or specialization")
    institution: str = Field(default="", description="University, college, or school")
    year: str = Field(default="", description="Graduation year or timeframe if stated")
    evidence: str = Field(default="", description="Short quote from the resume")


class ExperienceItem(BaseModel):
    """One work experience or internship entry extracted from a resume."""

    title: str = Field(default="", description="Role or job title")
    company: str = Field(default="", description="Employer or organization")
    duration: str = Field(default="", description="Dates or timeframe as stated")
    years: float = Field(default=0.0, ge=0.0, le=50.0, description="Estimated years in this role")
    highlights: list[str] = Field(default_factory=list, description="Key responsibilities or outcomes")
    evidence: str = Field(default="", description="Short quote from the resume")


class ProjectItem(BaseModel):
    """One project extracted from a resume."""

    name: str = Field(default="", description="Project title")
    description: str = Field(default="", description="Brief description of what was built")
    technologies: list[str] = Field(default_factory=list, description="Tools or technologies mentioned")
    evidence: str = Field(default="", description="Short quote from the resume")


class LabeledNote(BaseModel):
    """An observation tagged as explicitly stated in the resume or inferred by AI."""

    text: str
    source: SourceLabel = "explicit"


class ParsedResumeData(BaseModel):
    """Strict JSON structure returned by Gemini (or Demo Mode) after reading a resume.

    IMPORTANT FAIRNESS RULE:
    Protected personal attributes (age, gender, religion, caste, ethnicity,
    disability, marital status, photographs) are intentionally NOT part of this schema.
    """

    full_name: str = Field(default="Unknown Candidate")
    email: str | None = Field(default=None)
    phone: str | None = Field(default=None)
    location: str | None = Field(default=None)
    total_experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    explicit_facts: list[str] = Field(
        default_factory=list,
        description="Key facts directly stated in the resume",
    )
    inferred_notes: list[str] = Field(
        default_factory=list,
        description="Carefully labeled interpretations inferred by the AI (never invented)",
    )

    @field_validator("full_name", mode="before")
    @classmethod
    def fallback_name(cls, value: object) -> str:
        text = str(value or "").strip()
        return text if text else "Unknown Candidate"

    @field_validator(
        "technical_skills",
        "soft_skills",
        "certifications",
        "achievements",
        "explicit_facts",
        "inferred_notes",
        mode="before",
    )
    @classmethod
    def clean_string_list(cls, value: object) -> list[str]:
        if not value:
            return []
        if isinstance(value, str):
            return [value.strip()] if value.strip() else []
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            text = str(item or "").strip()
            if text and text.lower() not in seen:
                cleaned.append(text)
                seen.add(text.lower())
        return cleaned


class CandidateResponse(BaseModel):
    """Candidate profile returned by the API."""

    id: int
    full_name: str
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    total_experience_years: float = 0.0
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    education: list[dict] = Field(default_factory=list)
    experience: list[dict] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    inferred_notes: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CandidateListResponse(BaseModel):
    """Wrapper returned by GET /api/candidates."""

    total: int
    items: list[CandidateResponse]


class AnalyzeResumeResponse(BaseModel):
    """Result returned after analyzing one resume."""

    resume_id: int
    filename: str
    candidate: CandidateResponse
    processing_status: str
    analysis_mode: Literal["gemini", "demo"]
    is_demo_mode: bool
    notice: str | None = None


class BatchAnalyzeItem(BaseModel):
    """Per-resume outcome when analyzing all resumes for a job."""

    resume_id: int
    filename: str
    success: bool
    candidate_id: int | None = None
    analysis_mode: Literal["gemini", "demo"] | None = None
    is_demo_mode: bool = False
    error_message: str | None = None


class BatchAnalyzeResponse(BaseModel):
    """Summary returned after analyzing multiple resumes for a job."""

    job_id: int
    total: int
    succeeded: int
    failed: int
    is_demo_mode: bool
    notice: str | None = None
    results: list[BatchAnalyzeItem]
