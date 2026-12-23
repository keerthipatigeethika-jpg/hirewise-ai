"""Pydantic schemas for validating Job requests and responses."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


JobStatus = Literal["open", "closed"]


def _normalize_skill_list(value: object) -> list[str]:
    """Accept a list of strings (or a comma-separated string) and clean duplicates."""
    if value is None:
        return []
    if isinstance(value, str):
        raw_items = value.replace("\n", ",").split(",")
    elif isinstance(value, list):
        raw_items = [str(item) for item in value]
    else:
        raise ValueError("Skills must be a list of strings or a comma-separated string.")

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        skill = item.strip().lstrip("-•* ").strip()
        if skill and skill.lower() not in seen:
            cleaned.append(skill)
            seen.add(skill.lower())
    return cleaned


class JobBase(BaseModel):
    """Shared fields for a job opening."""

    title: str = Field(..., min_length=2, max_length=200, description="Job title, e.g. Junior AI / Python Developer")
    department: str = Field(default="", max_length=200, description="Company or department name")
    required_skills: list[str] = Field(default_factory=list, description="Must-have skills for this role")
    preferred_skills: list[str] = Field(default_factory=list, description="Nice-to-have skills for this role")
    min_experience_years: float = Field(default=0.0, ge=0.0, le=50.0, description="Minimum relevant years of experience")
    education_requirement: str = Field(default="", max_length=300, description="Required or preferred degree")
    description: str = Field(..., min_length=10, description="Full job description text")

    # Transparent, job-related scoring weights (must add up to 100).
    weight_skills: float = Field(default=40.0, ge=0.0, le=100.0)
    weight_experience: float = Field(default=30.0, ge=0.0, le=100.0)
    weight_education: float = Field(default=15.0, ge=0.0, le=100.0)
    weight_projects: float = Field(default=15.0, ge=0.0, le=100.0)

    status: JobStatus = Field(default="open")

    @field_validator("required_skills", "preferred_skills", mode="before")
    @classmethod
    def clean_skills(cls, value: object) -> list[str]:
        return _normalize_skill_list(value)

    @field_validator("title", "department", "education_requirement", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class JobCreate(JobBase):
    """Payload to create a new job opening."""

    @model_validator(mode="after")
    def weights_sum_to_100(self) -> "JobCreate":
        total = (
            self.weight_skills
            + self.weight_experience
            + self.weight_education
            + self.weight_projects
        )
        if abs(total - 100.0) > 0.01:
            raise ValueError(
                f"Scoring weights must add up to 100 (currently {total:.1f})."
            )
        return self


class JobUpdate(BaseModel):
    """Payload to update an existing job opening (all fields optional)."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    department: str | None = Field(default=None, max_length=200)
    required_skills: list[str] | None = None
    preferred_skills: list[str] | None = None
    min_experience_years: float | None = Field(default=None, ge=0.0, le=50.0)
    education_requirement: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, min_length=10)

    weight_skills: float | None = Field(default=None, ge=0.0, le=100.0)
    weight_experience: float | None = Field(default=None, ge=0.0, le=100.0)
    weight_education: float | None = Field(default=None, ge=0.0, le=100.0)
    weight_projects: float | None = Field(default=None, ge=0.0, le=100.0)

    status: JobStatus | None = None

    @field_validator("required_skills", "preferred_skills", mode="before")
    @classmethod
    def clean_skills(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _normalize_skill_list(value)

    @field_validator("title", "department", "education_requirement", "description")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class JobResponse(JobBase):
    """Job opening returned by the API, including live counts."""

    id: int
    resume_count: int = 0
    screened_count: int = 0
    shortlisted_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobListResponse(BaseModel):
    """Wrapper returned by GET /api/jobs."""

    total: int
    items: list[JobResponse]


class SeedJobsResponse(BaseModel):
    """Summary returned after loading sample jobs from sample-data/."""

    created: int
    skipped_existing: int
    jobs: list[JobResponse]
