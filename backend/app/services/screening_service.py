"""Service layer running the LangGraph workflow and persisting results in SQLite."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.workflow import run_screening_workflow
from app.core.config import get_settings
from app.db.models import (
    Candidate,
    Job,
    Report,
    Resume,
    ReviewDecision,
    ScreeningResult,
)
from app.schemas.candidate import CandidateResponse
from app.schemas.screening import (
    BatchScreeningResponse,
    DashboardStatsResponse,
    RecentActivityItem,
    ReportResponse,
    ReviewDecisionSummary,
    RunScreeningItem,
    ScoreBucket,
    ScreeningDetailResponse,
    ScreeningItemResponse,
)
from app.services.gemini_client import AIServiceError
from app.services.resume_analyzer import DEMO_MODE_NOTICE


def _job_to_dict(job: Job) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "department": job.department,
        "required_skills": job.required_skills or [],
        "preferred_skills": job.preferred_skills or [],
        "min_experience_years": job.min_experience_years,
        "education_requirement": job.education_requirement,
        "description": job.description,
        "weight_skills": job.weight_skills,
        "weight_experience": job.weight_experience,
        "weight_education": job.weight_education,
        "weight_projects": job.weight_projects,
    }


def _education_summary(candidate: Candidate) -> str:
    edu = candidate.education or []
    if not edu:
        return "Not specified"
    first = edu[0]
    if isinstance(first, dict):
        return (first.get("degree") or first.get("field_of_study") or "Listed")[:90]
    return str(first)[:90]


def to_screening_item(result: ScreeningResult) -> ScreeningItemResponse:
    """Convert a ScreeningResult row (+ relationships) to a ranking table item."""
    candidate = result.candidate
    job = result.job
    resume = result.resume

    return ScreeningItemResponse(
        id=result.id,
        job_id=result.job_id,
        job_title=job.title if job else "",
        candidate_id=result.candidate_id,
        resume_id=result.resume_id,
        resume_filename=resume.original_filename if resume else "",
        candidate_name=candidate.full_name if candidate else "Unknown Candidate",
        candidate_email=candidate.email if candidate else None,
        candidate_phone=candidate.phone if candidate else None,
        total_experience_years=candidate.total_experience_years if candidate else 0.0,
        technical_skills=candidate.technical_skills if candidate else [],
        education_summary=_education_summary(candidate) if candidate else "Not specified",
        match_score=result.match_score,
        weights_used=result.weights_used or {},
        score_breakdown=result.score_breakdown or {},
        matching_skills=result.matching_skills or [],
        missing_skills=result.missing_skills or [],
        preferred_skills_matched=result.preferred_skills_matched or [],
        status=result.status,
        ai_recommendation=result.ai_recommendation,
        is_demo_mode=result.is_demo_mode,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


def to_screening_detail(result: ScreeningResult) -> ScreeningDetailResponse:
    """Convert a ScreeningResult row to a full explainable detail response."""
    summary = to_screening_item(result)
    report_obj = (
        ReportResponse.model_validate(result.report) if result.report is not None else None
    )
    reviews = [
        ReviewDecisionSummary.model_validate(r) for r in (result.review_decisions or [])
    ]
    trace = (result.workflow_state or {}).get("trace", [])

    return ScreeningDetailResponse(
        **summary.model_dump(),
        candidate=CandidateResponse.model_validate(result.candidate),
        report=report_obj,
        workflow_trace=trace,
        review_decisions=reviews,
    )


def screen_single_resume(
    db: Session,
    resume: Resume,
    job: Job,
    force_demo: bool = False,
) -> ScreeningDetailResponse:
    """Run the 5-agent LangGraph workflow on one resume and save Candidate, Score, and Report."""
    if not resume.extracted_text or not resume.extracted_text.strip():
        raise AIServiceError(
            f"Resume '{resume.original_filename}' has no readable text. "
            "Upload a valid PDF or DOCX resume first."
        )

    final_state = run_screening_workflow(
        resume_text=resume.extracted_text,
        resume_filename=resume.original_filename,
        job_data=_job_to_dict(job),
        force_demo=force_demo,
    )

    parsed = final_state["parsed_resume"]
    match = final_state["matching_result"]
    report_data = final_state["final_report"]
    is_demo = bool(final_state.get("is_demo_mode", False))

    # Upsert Candidate linked to this resume
    candidate = db.get(Candidate, resume.candidate_id) if resume.candidate_id else None
    if candidate is None:
        candidate = Candidate()
        db.add(candidate)

    candidate.full_name = parsed.get("full_name") or "Unknown Candidate"
    candidate.email = parsed.get("email")
    candidate.phone = parsed.get("phone")
    candidate.location = parsed.get("location")
    candidate.total_experience_years = float(parsed.get("total_experience_years") or 0.0)
    candidate.technical_skills = parsed.get("technical_skills") or []
    candidate.soft_skills = parsed.get("soft_skills") or []
    candidate.education = parsed.get("education") or []
    candidate.experience = parsed.get("experience") or []
    candidate.projects = parsed.get("projects") or []
    candidate.certifications = parsed.get("certifications") or []
    candidate.achievements = parsed.get("achievements") or []
    candidate.inferred_notes = parsed.get("inferred_notes") or []
    db.flush()

    resume.candidate_id = candidate.id
    resume.processing_status = "screened"
    resume.error_message = None

    # Upsert ScreeningResult for (job_id, resume_id)
    screening = db.scalar(
        select(ScreeningResult).where(
            ScreeningResult.job_id == job.id,
            ScreeningResult.resume_id == resume.id,
        )
    )
    if screening is None:
        screening = ScreeningResult(
            job_id=job.id,
            candidate_id=candidate.id,
            resume_id=resume.id,
            status="Pending",  # Always Pending until a HUMAN recruiter decides!
        )
        db.add(screening)

    screening.candidate_id = candidate.id
    screening.match_score = float(match["match_score"])
    screening.weights_used = match["weights_used"]
    screening.score_breakdown = match["score_breakdown"]
    screening.matching_skills = match["matching_skills"]
    screening.missing_skills = match["missing_skills"]
    screening.preferred_skills_matched = match["preferred_skills_matched"]
    screening.ai_recommendation = match["ai_recommendation"]
    screening.is_demo_mode = is_demo
    screening.workflow_state = {
        "trace": final_state.get("trace", []),
        "explicit_facts": parsed.get("explicit_facts", []),
        "inferred_notes": parsed.get("inferred_notes", []),
    }
    db.flush()

    # Upsert Report
    report = screening.report
    if report is None:
        report = Report(screening_result_id=screening.id)
        db.add(report)

    report.summary = report_data.get("summary", "")
    report.experience_assessment = report_data.get("experience_assessment", "")
    report.education_assessment = report_data.get("education_assessment", "")
    report.strengths = report_data.get("strengths", [])
    report.verification_areas = report_data.get("verification_areas", [])
    report.interview_questions = report_data.get("interview_questions", [])
    report.evidence_quotes = report_data.get("evidence_quotes", [])

    db.commit()
    db.refresh(screening)
    return to_screening_detail(screening)


def screen_all_resumes_for_job(
    db: Session,
    job: Job,
    force_demo: bool = False,
) -> BatchScreeningResponse:
    """Run the 5-agent workflow across every readable resume attached to a job."""
    settings = get_settings()
    resumes = list(
        db.scalars(
            select(Resume).where(Resume.job_id == job.id).order_by(Resume.id.asc())
        ).all()
    )

    items: list[RunScreeningItem] = []
    succeeded = 0
    failed = 0
    used_demo = force_demo or settings.is_demo_mode

    for resume in resumes:
        if not resume.extracted_text or not resume.extracted_text.strip():
            failed += 1
            items.append(
                RunScreeningItem(
                    resume_id=resume.id,
                    filename=resume.original_filename,
                    success=False,
                    error_message="Skipped because no readable text was extracted from this file.",
                )
            )
            continue

        try:
            detail = screen_single_resume(db, resume, job, force_demo=force_demo)
            used_demo = detail.is_demo_mode
            succeeded += 1
            items.append(
                RunScreeningItem(
                    resume_id=resume.id,
                    filename=resume.original_filename,
                    success=True,
                    screening_id=detail.id,
                    match_score=detail.match_score,
                    status=detail.status,
                    is_demo_mode=detail.is_demo_mode,
                )
            )
        except AIServiceError as exc:
            failed += 1
            items.append(
                RunScreeningItem(
                    resume_id=resume.id,
                    filename=resume.original_filename,
                    success=False,
                    error_message=str(exc),
                )
            )

    return BatchScreeningResponse(
        job_id=job.id,
        job_title=job.title,
        total=len(resumes),
        succeeded=succeeded,
        failed=failed,
        is_demo_mode=used_demo,
        notice=DEMO_MODE_NOTICE if used_demo else None,
        results=items,
    )


def list_screening_results(
    db: Session,
    job_id: int | None = None,
    status_filter: str | None = None,
    min_score: float | None = None,
    search: str | None = None,
    sort_by: str = "score_desc",
) -> list[ScreeningItemResponse]:
    """Return ranked screening results with filtering and sorting."""
    query = select(ScreeningResult)
    if job_id is not None:
        query = query.where(ScreeningResult.job_id == job_id)
    if status_filter:
        query = query.where(func.lower(ScreeningResult.status) == status_filter.strip().lower())
    if min_score is not None:
        query = query.where(ScreeningResult.match_score >= min_score)

    rows = list(db.scalars(query).all())
    items = [to_screening_item(row) for row in rows]

    if search:
        term = search.strip().lower()
        items = [
            item
            for item in items
            if term in item.candidate_name.lower()
            or term in item.job_title.lower()
            or term in item.resume_filename.lower()
            or any(term in skill.lower() for skill in item.technical_skills)
            or any(term in skill.lower() for skill in item.matching_skills)
        ]

    if sort_by == "score_asc":
        items.sort(key=lambda x: x.match_score)
    elif sort_by == "experience_desc":
        items.sort(key=lambda x: (x.total_experience_years, x.match_score), reverse=True)
    elif sort_by == "newest":
        items.sort(key=lambda x: x.created_at, reverse=True)
    else:
        items.sort(key=lambda x: x.match_score, reverse=True)

    return items


def get_dashboard_stats(db: Session) -> DashboardStatsResponse:
    """Compute live summary counts, score distribution, and recent activity for Dashboard."""
    settings = get_settings()

    total_candidates = db.scalar(select(func.count(Candidate.id))) or 0
    total_jobs = db.scalar(select(func.count(Job.id))) or 0
    resumes_processed = (
        db.scalar(
            select(func.count(Resume.id)).where(
                Resume.processing_status.in_(["extracted", "analyzed", "screened"])
            )
        )
        or 0
    )
    candidates_shortlisted = (
        db.scalar(
            select(func.count(ScreeningResult.id)).where(
                ScreeningResult.status == "Shortlisted"
            )
        )
        or 0
    )

    all_scores = list(db.scalars(select(ScreeningResult.match_score)).all())
    strong = sum(1 for s in all_scores if s >= 75)
    moderate = sum(1 for s in all_scores if 50 <= s < 75)
    low = sum(1 for s in all_scores if s < 50)

    distribution = [
        ScoreBucket(label="Strong (75–100)", count=strong, color="#16A34A"),
        ScoreBucket(label="Moderate (50–74)", count=moderate, color="#D97706"),
        ScoreBucket(label="Low (0–49)", count=low, color="#DC2626"),
    ]

    recent_activity: list[RecentActivityItem] = []
    recent_screened = list(
        db.scalars(
            select(ScreeningResult).order_by(ScreeningResult.updated_at.desc()).limit(6)
        ).all()
    )
    for row in recent_screened:
        recent_activity.append(
            RecentActivityItem(
                id=row.id,
                type="screened",
                title=f"Candidate screened for {row.job.title if row.job else 'Job'}",
                subtitle=row.resume.original_filename if row.resume else "",
                score=row.match_score,
                status=row.status,
                timestamp=row.updated_at,
            )
        )

    recent_reviews = list(
        db.scalars(
            select(ReviewDecision).order_by(ReviewDecision.created_at.desc()).limit(4)
        ).all()
    )
    for rev in recent_reviews:
        sr = rev.screening_result
        recent_activity.append(
            RecentActivityItem(
                id=rev.id,
                type="reviewed",
                title=f"{rev.reviewer_name} marked status as {rev.new_status}",
                subtitle=sr.job.title if (sr and sr.job) else "",
                score=sr.match_score if sr else None,
                status=rev.new_status,
                timestamp=rev.created_at,
            )
        )

    recent_activity.sort(key=lambda item: item.timestamp, reverse=True)

    return DashboardStatsResponse(
        total_candidates=total_candidates,
        total_jobs=total_jobs,
        resumes_processed=resumes_processed,
        candidates_shortlisted=candidates_shortlisted,
        is_demo_mode=settings.is_demo_mode,
        score_distribution=distribution,
        recent_activity=recent_activity[:8],
    )
