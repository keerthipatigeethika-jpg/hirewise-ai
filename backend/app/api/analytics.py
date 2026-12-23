"""REST API endpoints for Analytics, CSV Download, and PDF Screening Report Export."""

import csv
from io import StringIO
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Job, ScreeningResult
from app.services import screening_service
from app.services.pdf_report_service import build_screening_pdf


router = APIRouter(prefix="/analytics", tags=["Analytics & Exports"])


@router.get("/summary", summary="Get job-wise candidate distribution and screening analytics")
def analytics_summary(db: Session = Depends(get_db)) -> dict:
    """Return aggregated analytics for the Reports & Analytics page."""
    jobs = list(db.scalars(select(Job).order_by(Job.created_at.desc())).all())
    all_results = list(db.scalars(select(ScreeningResult)).all())

    total_screened = len(all_results)
    avg_score = round(sum(r.match_score for r in all_results) / total_screened, 1) if total_screened else 0.0

    status_counts = {
        "Pending": sum(1 for r in all_results if r.status == "Pending"),
        "Shortlisted": sum(1 for r in all_results if r.status == "Shortlisted"),
        "On hold": sum(1 for r in all_results if r.status == "On hold"),
        "Rejected": sum(1 for r in all_results if r.status == "Rejected"),
    }

    score_bands = [
        {"label": "Strong (75–100)", "count": sum(1 for r in all_results if r.match_score >= 75), "color": "#16A34A"},
        {"label": "Moderate (50–74)", "count": sum(1 for r in all_results if 50 <= r.match_score < 75), "color": "#D97706"},
        {"label": "Low (0–49)", "count": sum(1 for r in all_results if r.match_score < 50), "color": "#DC2626"},
    ]

    job_distribution = []
    for job in jobs:
        job_results = [r for r in all_results if r.job_id == job.id]
        j_avg = (
            round(sum(r.match_score for r in job_results) / len(job_results), 1)
            if job_results
            else 0.0
        )
        job_distribution.append(
            {
                "job_id": job.id,
                "job_title": job.title,
                "total_screened": len(job_results),
                "shortlisted": sum(1 for r in job_results if r.status == "Shortlisted"),
                "pending": sum(1 for r in job_results if r.status == "Pending"),
                "on_hold": sum(1 for r in job_results if r.status == "On hold"),
                "rejected": sum(1 for r in job_results if r.status == "Rejected"),
                "average_score": j_avg,
            }
        )

    return {
        "total_screened": total_screened,
        "total_jobs": len(jobs),
        "average_score": avg_score,
        "status_counts": status_counts,
        "score_bands": score_bands,
        "job_distribution": job_distribution,
    }


@router.get("/export/csv", summary="Download candidate screening data as CSV")
def export_candidates_csv(
    job_id: int | None = Query(default=None, description="Optional filter by job opening"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export ranked candidates and their matching/missing skills as a downloadable CSV."""
    items = screening_service.list_screening_results(db, job_id=job_id, sort_by="score_desc")

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Screening ID",
            "Job Title",
            "Candidate Name",
            "Email",
            "Phone",
            "Experience (Years)",
            "Education",
            "Match Score (0-100)",
            "Matching Required Skills",
            "Missing Required Skills",
            "Status",
            "Demo Mode",
            "Resume File",
        ]
    )
    for item in items:
        writer.writerow(
            [
                item.id,
                item.job_title,
                item.candidate_name,
                item.candidate_email or "",
                item.candidate_phone or "",
                f"{item.total_experience_years:.1f}",
                item.education_summary,
                f"{item.match_score:.1f}",
                "; ".join(item.matching_skills),
                "; ".join(item.missing_skills),
                item.status,
                "Yes" if item.is_demo_mode else "No",
                item.resume_filename,
            ]
        )

    output.seek(0)
    filename = f"hirewise_candidates_job_{job_id}.csv" if job_id else "hirewise_candidates_all.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf/{screening_id}", summary="Export one candidate screening report as PDF")
def export_screening_pdf(
    screening_id: int,
    blind: bool = Query(default=False, description="Hide name & contact details in exported PDF"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Generate and download a formatted PDF explainable screening report."""
    row = db.get(ScreeningResult, screening_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Screening result #{screening_id} was not found.",
        )

    detail = screening_service.to_screening_detail(row)
    pdf_buffer = build_screening_pdf(detail, blind=blind)
    safe_name = f"hirewise_report_{screening_id}.pdf"
    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )
