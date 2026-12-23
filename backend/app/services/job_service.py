"""Business logic for creating, reading, updating, deleting, and seeding jobs."""

import re
from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import SAMPLE_DATA_DIR
from app.db.models import Job, Resume, ScreeningResult
from app.schemas.job import JobCreate, JobResponse, JobUpdate


def _build_job_response(db: Session, job: Job) -> JobResponse:
    """Attach resume, screened, and shortlisted counts to a Job model."""
    resume_count = (
        db.scalar(select(func.count(Resume.id)).where(Resume.job_id == job.id)) or 0
    )
    screened_count = (
        db.scalar(
            select(func.count(ScreeningResult.id)).where(
                ScreeningResult.job_id == job.id
            )
        )
        or 0
    )
    shortlisted_count = (
        db.scalar(
            select(func.count(ScreeningResult.id)).where(
                ScreeningResult.job_id == job.id,
                ScreeningResult.status == "Shortlisted",
            )
        )
        or 0
    )

    return JobResponse(
        id=job.id,
        title=job.title,
        department=job.department,
        required_skills=job.required_skills or [],
        preferred_skills=job.preferred_skills or [],
        min_experience_years=job.min_experience_years,
        education_requirement=job.education_requirement,
        description=job.description,
        weight_skills=job.weight_skills,
        weight_experience=job.weight_experience,
        weight_education=job.weight_education,
        weight_projects=job.weight_projects,
        status=job.status,
        resume_count=resume_count,
        screened_count=screened_count,
        shortlisted_count=shortlisted_count,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def list_jobs(
    db: Session,
    search: str | None = None,
    status: str | None = None,
) -> list[JobResponse]:
    """List jobs ordered newest first, with optional text search and status filter."""
    query = select(Job).order_by(Job.created_at.desc(), Job.id.desc())

    if status:
        query = query.where(Job.status == status.lower())

    jobs = list(db.scalars(query).all())

    if search:
        term = search.strip().lower()
        jobs = [
            job
            for job in jobs
            if term in job.title.lower()
            or term in job.department.lower()
            or term in job.description.lower()
            or any(term in skill.lower() for skill in (job.required_skills or []))
        ]

    return [_build_job_response(db, job) for job in jobs]


def get_job_model(db: Session, job_id: int) -> Job | None:
    """Fetch a raw SQLAlchemy Job row by ID."""
    return db.get(Job, job_id)


def get_job_response(db: Session, job_id: int) -> JobResponse | None:
    """Fetch a Job with counts by ID."""
    job = get_job_model(db, job_id)
    if job is None:
        return None
    return _build_job_response(db, job)


def create_job(db: Session, payload: JobCreate) -> JobResponse:
    """Insert a new job opening into SQLite and return it with counts."""
    job = Job(**payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    return _build_job_response(db, job)


def update_job(db: Session, job: Job, payload: JobUpdate) -> JobResponse:
    """Update a job opening and verify final scoring weights still total 100."""
    updates = payload.model_dump(exclude_unset=True)

    final_weights = (
        updates.get("weight_skills", job.weight_skills)
        + updates.get("weight_experience", job.weight_experience)
        + updates.get("weight_education", job.weight_education)
        + updates.get("weight_projects", job.weight_projects)
    )
    if abs(final_weights - 100.0) > 0.01:
        raise ValueError(
            f"Scoring weights must add up to 100 (currently {final_weights:.1f})."
        )

    for field, value in updates.items():
        setattr(job, field, value)

    db.commit()
    db.refresh(job)
    return _build_job_response(db, job)


def delete_job(db: Session, job: Job) -> None:
    """Delete a job opening (and its linked resumes/screening results)."""
    db.delete(job)
    db.commit()


def _parse_sample_job_file(file_path: Path) -> JobCreate:
    """Parse a plain-text job description file from sample-data/job-descriptions/."""
    text = file_path.read_text(encoding="utf-8")
    lines = [line.rstrip() for line in text.splitlines()]

    title = ""
    department = ""
    min_exp = 0.0
    education = ""
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    description_lines: list[str] = []

    section: str | None = None
    for line in lines:
        stripped = line.strip()
        lower = stripped.lower()

        if lower.startswith("job title:"):
            title = stripped.split(":", 1)[1].strip()
            section = None
        elif lower.startswith("company / department:"):
            department = stripped.split(":", 1)[1].strip()
            section = None
        elif lower.startswith("minimum experience:"):
            exp_text = stripped.split(":", 1)[1].strip()
            match = re.search(r"(\d+(?:\.\d+)?)", exp_text)
            min_exp = float(match.group(1)) if match else 0.0
            section = None
        elif lower.startswith("educational qualification:"):
            education = stripped.split(":", 1)[1].strip()
            section = None
        elif lower.startswith("required skills:"):
            section = "required"
        elif lower.startswith("preferred skills"):
            section = "preferred"
        elif lower.startswith("job description:"):
            section = "description"
        elif section == "required" and stripped.startswith("-"):
            required_skills.append(stripped.lstrip("- ").strip())
        elif section == "preferred" and stripped.startswith("-"):
            preferred_skills.append(stripped.lstrip("- ").strip())
        elif section == "description" and stripped:
            description_lines.append(stripped)

    return JobCreate(
        title=title or file_path.stem.replace("_", " ").title(),
        department=department,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        min_experience_years=min_exp,
        education_requirement=education,
        description=" ".join(description_lines) or text.strip(),
    )


def seed_sample_jobs(db: Session) -> tuple[int, int, list[JobResponse]]:
    """Load the sample job descriptions from sample-data/job-descriptions/ without duplicates."""
    jobs_dir = SAMPLE_DATA_DIR / "job-descriptions"
    if not jobs_dir.exists():
        raise FileNotFoundError(
            "The sample-data/job-descriptions folder was not found."
        )

    created = 0
    skipped = 0
    results: list[JobResponse] = []

    for txt_file in sorted(jobs_dir.glob("*.txt")):
        payload = _parse_sample_job_file(txt_file)
        existing = db.scalar(
            select(Job).where(
                func.lower(Job.title) == payload.title.lower(),
                func.lower(Job.department) == payload.department.lower(),
            )
        )
        if existing:
            skipped += 1
            results.append(_build_job_response(db, existing))
        else:
            results.append(create_job(db, payload))
            created += 1

    return created, skipped, results
