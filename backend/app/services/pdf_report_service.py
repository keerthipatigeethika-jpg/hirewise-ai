"""PDF screening report generator using ReportLab."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.screening import ScreeningDetailResponse


NAVY = colors.HexColor("#1E2A5A")
PURPLE = colors.HexColor("#6C5CE7")
LIGHT_BG = colors.HexColor("#F7F8FA")
GREEN = colors.HexColor("#16A34A")
AMBER = colors.HexColor("#D97706")
RED = colors.HexColor("#DC2626")


def _score_color(score: float):
    if score >= 75:
        return GREEN
    if score >= 50:
        return AMBER
    return RED


def build_screening_pdf(detail: ScreeningDetailResponse, blind: bool = False) -> BytesIO:
    """Generate a clean, professional PDF screening report for one candidate."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title="HireWise AI Screening Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "HWTitle", parent=styles["Heading1"], fontSize=18, textColor=NAVY, spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "HWSub", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#475569"), spaceAfter=12
    )
    section_style = ParagraphStyle(
        "HWSec", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=12, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "HWBody", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B")
    )
    small_style = ParagraphStyle(
        "HWSmall", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=colors.HexColor("#475569")
    )

    display_name = (
        f"Candidate #{detail.candidate_id:03d} (Blind Screening)"
        if blind
        else detail.candidate_name
    )
    contact_line = (
        "Contact details hidden (Blind Screening Mode)"
        if blind
        else " | ".join(filter(None, [detail.candidate_email, detail.candidate_phone])) or "No contact info listed"
    )

    story = [
        Paragraph("HireWise AI — Candidate Screening Report", title_style),
        Paragraph(
            f"Role: <b>{escape(detail.job_title)}</b> &nbsp;|&nbsp; Status: <b>{escape(detail.status)}</b>"
            + (" &nbsp;|&nbsp; <i>Demo Mode</i>" if detail.is_demo_mode else ""),
            subtitle_style,
        ),
    ]

    # Header summary box
    summary_table = Table(
        [
            [
                Paragraph(f"<b>{escape(display_name)}</b><br/>{escape(contact_line)}", body_style),
                Paragraph(
                    f"<b>Job-Relevance Score</b><br/>"
                    f"<font size='16' color='{_score_color(detail.match_score).hexval()}'>"
                    f"<b>{detail.match_score:.1f} / 100</b></font>",
                    body_style,
                ),
            ]
        ],
        colWidths=[4.7 * inch, 2.5 * inch],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 10),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 8))

    # Disclaimer note
    story.append(
        Paragraph(
            "<i>AI assists screening. The recruiter makes the final decision. "
            "This score reflects alignment with job-related requirements only, not candidate quality.</i>",
            small_style,
        )
    )

    # Summary text
    if detail.report and detail.report.summary:
        story.append(Paragraph("Screening Summary", section_style))
        story.append(Paragraph(escape(detail.report.summary), body_style))

    # Transparent Score Breakdown table
    story.append(Paragraph("Transparent Score Breakdown & Weights", section_style))
    bd_rows = [["Category", "Weight", "Score (/100)", "Weighted Pts", "Assessment"]]
    for cat, info in (detail.score_breakdown or {}).items():
        bd_rows.append(
            [
                cat.capitalize(),
                f"{info.get('weight', 0)}%",
                f"{info.get('score', 0):.1f}",
                f"{info.get('weighted_points', 0):.1f}",
                Paragraph(escape(str(info.get("note", ""))), small_style),
            ]
        )
    bd_table = Table(bd_rows, colWidths=[1.05 * inch, 0.7 * inch, 0.85 * inch, 0.9 * inch, 3.7 * inch])
    bd_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("FONTSIZE", (0, 1), (3, -1), 8.5),
            ]
        )
    )
    story.append(bd_table)

    # Skills
    story.append(Paragraph("Required Skills Match", section_style))
    matched_txt = ", ".join(detail.matching_skills) if detail.matching_skills else "None detected"
    missing_txt = ", ".join(detail.missing_skills) if detail.missing_skills else "All required skills matched"
    story.append(Paragraph(f"<b>Matching Skills:</b> {escape(matched_txt)}", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph(f"<b>Missing / Unverified Skills:</b> {escape(missing_txt)}", body_style))

    # Strengths & Evidence
    if detail.report and detail.report.strengths:
        story.append(Paragraph("Strengths Related to the Job (with Evidence)", section_style))
        for item in detail.report.strengths:
            label = "Explicit" if item.get("source") == "explicit" else "AI Inferred"
            pt = escape(str(item.get("point", "")))
            ev = escape(str(item.get("evidence", "")))
            line = f"• <b>[{label}]</b> {pt}"
            if ev:
                line += f" <i>— “{ev}”</i>"
            story.append(Paragraph(line, small_style))
            story.append(Spacer(1, 2))

    # Areas to verify
    if detail.report and detail.report.verification_areas:
        story.append(Paragraph("Areas Requiring Further Verification", section_style))
        for item in detail.report.verification_areas:
            label = "Explicit" if item.get("source") == "explicit" else "AI Inferred"
            pt = escape(str(item.get("point", "")))
            story.append(Paragraph(f"• <b>[{label}]</b> {pt}", small_style))
            story.append(Spacer(1, 2))

    # Interview Questions
    if detail.report and detail.report.interview_questions:
        story.append(Paragraph("Suggested Interview Questions", section_style))
        for idx, q in enumerate(detail.report.interview_questions, start=1):
            story.append(Paragraph(f"{idx}. {escape(q)}", body_style))
            story.append(Spacer(1, 2))

    # Human Review Audit History
    if detail.review_decisions:
        story.append(Paragraph("Human Review & Override History", section_style))
        for rev in detail.review_decisions:
            tag = " [OVERRIDE]" if rev.is_override else ""
            txt = (
                f"• <b>{escape(rev.reviewer_name)}</b>: {escape(rev.previous_status)} → "
                f"{escape(rev.new_status)}{tag}"
            )
            if rev.reason:
                txt += f" — Reason: {escape(rev.reason)}"
            story.append(Paragraph(txt, small_style))

    doc.build(story)
    buffer.seek(0)
    return buffer
