"""Resume analysis service using Google Gemini (LangChain) with a clear Demo Mode fallback."""

import re
from datetime import datetime
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Candidate, Resume
from app.schemas.candidate import (
    AnalyzeResumeResponse,
    BatchAnalyzeItem,
    BatchAnalyzeResponse,
    CandidateResponse,
    EducationItem,
    ExperienceItem,
    ParsedResumeData,
    ProjectItem,
)
from app.services.gemini_client import AIServiceError, invoke_json_with_retry


DEMO_MODE_NOTICE = (
    "Demo Mode active: Local text analysis was used because no Google Gemini API key is configured. "
    "Add GEMINI_API_KEY to .env for full Gemini AI analysis."
)

# Careful, fairness-first prompt used with Google Gemini via LangChain.
RESUME_PARSING_SYSTEM_PROMPT = """You are a fair, accurate recruitment resume parsing assistant.
Your ONLY task is to extract job-related facts from the provided resume text into valid JSON.

STRICT RULES:
1. Extract ONLY information supported by the resume text. NEVER invent, exaggerate, or fabricate skills, degrees, companies, dates, or achievements.
2. Put directly stated facts in `explicit_facts`. Put any careful interpretation (for example estimating total years from date ranges) in `inferred_notes` starting with "Inferred: ".
3. FAIRNESS RULE: Completely IGNORE and do NOT extract, mention, or infer age, date of birth, gender, pronouns, religion, caste, ethnicity, nationality, disability, marital status, or photographs.
4. For every education, experience, and project item, include a short verbatim `evidence` quote from the resume.
5. Output ONLY a valid JSON object matching this schema:
{schema}
"""

# Keyword catalog used ONLY in Demo Mode (local parsing when no API key is configured).
_DEMO_TECH_SKILLS = [
    "Python", "FastAPI", "Flask", "Django", "SQL", "PostgreSQL", "MySQL", "SQLite",
    "Git", "GitHub", "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Linux",
    "React", "TypeScript", "JavaScript", "HTML", "CSS", "Tailwind CSS", "Node.js",
    "Java", "Spring Boot", "C++", "C", "REST API", "REST APIs", "GraphQL",
    "Machine Learning", "Deep Learning", "NLP", "LangChain", "LangGraph",
    "Google Gemini", "Gemini API", "OpenAI", "LLM", "Generative AI", "PyTorch",
    "TensorFlow", "scikit-learn", "Pandas", "NumPy", "Data Analysis", "Power BI",
    "Tableau", "Excel", "SEO", "Google Analytics", "Google Ads", "Meta Ads",
    "Social Media Marketing", "Content Writing", "Email Marketing", "Mailchimp",
    "HubSpot", "Looker Studio", "Copywriting", "Canva", "SolidWorks", "AutoCAD", "MATLAB",
]

_DEMO_SOFT_SKILLS = [
    "Communication", "Teamwork", "Collaboration", "Leadership", "Mentoring",
    "Problem Solving", "Critical Thinking", "Time Management", "Analytical Thinking",
    "Project Management", "Presentation", "Adaptability", "Curiosity",
]

_PROTECTED_LINE_MARKERS = (
    "gender:", "sex:", "age:", "date of birth", "dob:", "marital status",
    "religion:", "caste:", "ethnicity:", "nationality:", "single", "married",
    "male", "female", "years old",
)

_SECTION_HEADERS = {
    "summary": "summary",
    "objective": "summary",
    "profile": "summary",
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "soft skills": "soft_skills",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "internships": "experience",
    "internship": "experience",
    "education": "education",
    "academic background": "education",
    "qualifications": "education",
    "projects": "projects",
    "academic projects": "projects",
    "key projects": "projects",
    "certifications": "certifications",
    "certificates": "certifications",
    "achievements": "achievements",
    "awards": "achievements",
    "honors": "achievements",
    "personal details": "ignore",
    "personal information": "ignore",
}


def _strip_protected_lines(text: str) -> str:
    """Remove lines containing explicit protected attributes before Demo Mode parsing."""
    safe_lines: list[str] = []
    for line in text.splitlines():
        lower = line.strip().lower()
        if any(
            re.search(rf"\b{re.escape(marker)}\b", lower)
            for marker in ("gender", "age", "dob", "date of birth", "marital status", "religion", "caste", "ethnicity")
        ):
            continue
        safe_lines.append(line)
    return "\n".join(safe_lines)


def _split_sections(text: str) -> dict[str, list[str]]:
    """Split resume text into common named sections."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        header_key = line.rstrip(":").strip().lower()
        if header_key in _SECTION_HEADERS and len(line) <= 40:
            current = _SECTION_HEADERS[header_key]
            sections.setdefault(current, [])
            continue
        if current != "ignore":
            sections.setdefault(current, []).append(line)
    return sections


def _estimate_experience_years(text: str, experience_lines: list[str]) -> tuple[float, list[str]]:
    """Extract explicit years of experience or infer from date ranges."""
    explicit_notes: list[str] = []
    inferred_notes: list[str] = []

    # 1. Look for explicit phrases like "2.5 years of experience" or "1.5+ years".
    explicit_match = re.search(
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:experience|exp)",
        text,
        flags=re.IGNORECASE,
    )
    if explicit_match:
        yrs = float(explicit_match.group(1))
        return round(min(yrs, 40.0), 1), []

    # 2. Otherwise estimate from year ranges inside the experience section.
    month_map = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    now = datetime.now()
    total_months = 0.0
    exp_blob = "\n".join(experience_lines)

    # Match "Jan 2023 - Present" or "2022 - 2024"
    range_pattern = re.compile(
        r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+)?(20\d{2}|19\d{2})\s*[-–to]+\s*"
        r"(present|current|(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+)?(20\d{2}|19\d{2}))",
        flags=re.IGNORECASE,
    )
    for m in range_pattern.finditer(exp_blob):
        start_month = month_map.get((m.group(1) or "").lower(), 1)
        start_year = int(m.group(2))
        end_token = (m.group(3) or "").lower()
        if end_token in ("present", "current"):
            end_year, end_month = now.year, now.month
        else:
            end_month = month_map.get((m.group(4) or "").lower(), 12)
            end_year = int(m.group(5))
        months = (end_year - start_year) * 12 + (end_month - start_month)
        if 0 < months <= 480:
            total_months += months

    if total_months > 0:
        years = round(total_months / 12.0, 1)
        inferred_notes.append(
            f"Inferred: Estimated ~{years} years of experience from date ranges listed in the resume."
        )
        return years, inferred_notes

    # 3. Check for explicit month-based internships like "6-month internship"
    month_match = re.search(r"(\d+)\s*-?\s*months?\s+intern", exp_blob, flags=re.IGNORECASE)
    if month_match:
        years = round(int(month_match.group(1)) / 12.0, 1)
        inferred_notes.append(
            f"Inferred: Estimated ~{years} years from an explicit internship duration."
        )
        return years, inferred_notes

    return 0.0, explicit_notes


def analyze_resume_demo(raw_text: str, filename: str = "") -> ParsedResumeData:
    """Local Demo Mode parser that reads the REAL resume text without needing Gemini.

    Clearly labeled as Demo Mode. Never invents skills or personal traits.
    """
    safe_text = _strip_protected_lines(raw_text)
    sections = _split_sections(safe_text)
    header_lines = sections.get("header", [])

    # Name: usually the first clean non-contact line of the header
    full_name = "Unknown Candidate"
    for line in header_lines[:4]:
        if "@" in line or re.search(r"\d{5,}", line) or "http" in line.lower():
            continue
        cleaned = re.sub(r"[^a-zA-Z .'-]", "", line).strip()
        if 2 <= len(cleaned.split()) <= 4 and len(cleaned) <= 50:
            full_name = cleaned
            break
    if full_name == "Unknown Candidate" and filename:
        stem = re.sub(r"^resume_\d+_", "", filename.rsplit(".", 1)[0], flags=re.IGNORECASE)
        full_name = stem.replace("_", " ").strip().title() or "Unknown Candidate"

    # Contact info (display only — never used in scoring)
    email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", safe_text)
    email = email_match.group(0) if email_match else None

    phone = None
    for candidate_match in re.finditer(
        r"(?<!\d)(?:\+?\d{1,3}[ \t-]?)?(?:\(?\d{2,5}\)?[ \t-]?){1,3}\d{3,5}(?!\d)",
        safe_text,
    ):
        value = candidate_match.group(0).strip()
        if 10 <= len(re.sub(r"\D", "", value)) <= 15:
            phone = value
            break

    # Skills detected from actual resume text
    lower_text = safe_text.lower()
    tech_skills: list[str] = []
    seen_skills: set[str] = set()
    for skill in _DEMO_TECH_SKILLS:
        pattern = rf"(?<![a-zA-Z0-9]){re.escape(skill.lower())}(?![a-zA-Z0-9])"
        if re.search(pattern, lower_text) and skill.lower() not in seen_skills:
            # Avoid matching single-letter "C" unless listed cleanly as a skill token.
            if skill == "C" and not re.search(r"\b(?:c\s+programming|c\s*,|,\s*c\b|skills.*?\bc\b)", lower_text):
                continue
            tech_skills.append(skill)
            seen_skills.add(skill.lower())

    soft_skills = [
        skill for skill in _DEMO_SOFT_SKILLS
        if re.search(rf"(?<![a-zA-Z]){re.escape(skill.lower())}(?![a-zA-Z])", lower_text)
    ]

    # Education
    edu_lines = sections.get("education", [])
    education: list[EducationItem] = []
    for line in edu_lines[:4]:
        year_m = re.search(r"(20\d{2}|19\d{2})", line)
        education.append(
            EducationItem(
                degree=line[:140],
                field_of_study="",
                institution="",
                year=year_m.group(1) if year_m else "",
                evidence=line[:180],
            )
        )

    # Experience
    exp_lines = sections.get("experience", [])
    experience: list[ExperienceItem] = []
    current_exp: ExperienceItem | None = None
    for line in exp_lines:
        is_bullet = line.startswith(("-", "•", "*"))
        if is_bullet and current_exp is not None:
            current_exp.highlights.append(line.lstrip("-•* ").strip())
        elif len(experience) < 6:
            current_exp = ExperienceItem(
                title=line[:140],
                company="",
                duration="",
                years=0.0,
                highlights=[],
                evidence=line[:180],
            )
            experience.append(current_exp)

    total_years, inferred_notes = _estimate_experience_years(safe_text, exp_lines)

    # Projects
    proj_lines = sections.get("projects", [])
    projects: list[ProjectItem] = []
    for line in proj_lines:
        if line.startswith(("-", "•", "*")) and projects:
            projects[-1].description = (projects[-1].description + " " + line.lstrip("-•* ").strip()).strip()
        elif len(projects) < 6:
            clean_line = line.lstrip("-•* ").strip()
            name, _, desc = clean_line.partition(":")
            projects.append(
                ProjectItem(
                    name=name.strip()[:120],
                    description=desc.strip()[:260],
                    technologies=[s for s in tech_skills if s.lower() in clean_line.lower()],
                    evidence=clean_line[:180],
                )
            )

    certifications = [l.lstrip("-•* ").strip() for l in sections.get("certifications", [])[:6]]
    achievements = [l.lstrip("-•* ").strip() for l in sections.get("achievements", [])[:6]]

    explicit_facts: list[str] = []
    if tech_skills:
        explicit_facts.append(f"Skills explicitly listed: {', '.join(tech_skills[:10])}")
    if education:
        explicit_facts.append(f"Education explicitly listed: {education[0].degree}")
    if experience:
        explicit_facts.append(f"Experience section contains {len(experience)} entry/entries.")

    inferred_notes.append(
        "Inferred: Parsed locally in Demo Mode (rule-based text extraction). Configure GEMINI_API_KEY for full Gemini AI analysis."
    )

    return ParsedResumeData(
        full_name=full_name,
        email=email,
        phone=phone,
        location=None,
        total_experience_years=total_years,
        technical_skills=tech_skills,
        soft_skills=soft_skills,
        education=education,
        experience=experience,
        projects=projects,
        certifications=certifications,
        achievements=achievements,
        explicit_facts=explicit_facts,
        inferred_notes=inferred_notes,
    )


def analyze_resume_with_gemini(raw_text: str, llm: object | None = None) -> ParsedResumeData:
    """Analyze extracted resume text using Google Gemini via LangChain and validate JSON."""
    from langchain_core.prompts import ChatPromptTemplate

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", RESUME_PARSING_SYSTEM_PROMPT),
            (
                "human",
                "Parse the following resume text carefully. Ignore all protected personal traits.\n\n"
                "RESUME TEXT:\n{resume_text}",
            ),
        ]
    )
    schema_json = ParsedResumeData.model_json_schema()
    messages = prompt.format_messages(
        schema=schema_json,
        resume_text=raw_text[:20000],  # Safe cap to avoid oversized prompt payloads.
    )
    return invoke_json_with_retry(messages, ParsedResumeData, max_retries=1, llm=llm)


def analyze_resume_text(
    raw_text: str,
    filename: str = "",
    force_demo: bool = False,
) -> tuple[ParsedResumeData, bool]:
    """Analyze resume text with Gemini (or clearly labeled Demo Mode if no key is set)."""
    settings = get_settings()
    use_demo = force_demo or settings.is_demo_mode

    if use_demo:
        return analyze_resume_demo(raw_text, filename=filename), True

    parsed = analyze_resume_with_gemini(raw_text)
    return parsed, False


def _save_candidate_from_parsed(
    db: Session,
    resume: Resume,
    parsed: ParsedResumeData,
) -> Candidate:
    """Create or update the Candidate linked to a Resume using validated parsed JSON."""
    candidate = db.get(Candidate, resume.candidate_id) if resume.candidate_id else None
    if candidate is None:
        candidate = Candidate()
        db.add(candidate)

    candidate.full_name = parsed.full_name
    candidate.email = parsed.email
    candidate.phone = parsed.phone
    candidate.location = parsed.location
    candidate.total_experience_years = parsed.total_experience_years
    candidate.technical_skills = parsed.technical_skills
    candidate.soft_skills = parsed.soft_skills
    candidate.education = [item.model_dump() for item in parsed.education]
    candidate.experience = [item.model_dump() for item in parsed.experience]
    candidate.projects = [item.model_dump() for item in parsed.projects]
    candidate.certifications = parsed.certifications
    candidate.achievements = parsed.achievements
    candidate.inferred_notes = parsed.inferred_notes

    db.flush()
    resume.candidate_id = candidate.id
    if resume.processing_status in ("uploaded", "extracted"):
        resume.processing_status = "analyzed"
    resume.error_message = None

    db.commit()
    db.refresh(candidate)
    db.refresh(resume)
    return candidate


def analyze_and_save_resume(db: Session, resume: Resume) -> AnalyzeResumeResponse:
    """Run AI (or Demo Mode) resume analysis on one extracted resume and store the Candidate."""
    if not resume.extracted_text or not resume.extracted_text.strip():
        raise AIServiceError(
            f"Resume '{resume.original_filename}' has no extracted text to analyze. "
            "Please upload a readable PDF or DOCX file first."
        )

    parsed, is_demo = analyze_resume_text(
        raw_text=resume.extracted_text,
        filename=resume.original_filename,
    )
    candidate = _save_candidate_from_parsed(db, resume, parsed)

    return AnalyzeResumeResponse(
        resume_id=resume.id,
        filename=resume.original_filename,
        candidate=CandidateResponse.model_validate(candidate),
        processing_status=resume.processing_status,
        analysis_mode="demo" if is_demo else "gemini",
        is_demo_mode=is_demo,
        notice=DEMO_MODE_NOTICE if is_demo else None,
    )


def analyze_job_resumes(db: Session, job_id: int, resumes: list[Resume]) -> BatchAnalyzeResponse:
    """Analyze all readable resumes belonging to a job opening."""
    settings = get_settings()
    items: list[BatchAnalyzeItem] = []
    succeeded = 0
    failed = 0
    used_demo = settings.is_demo_mode

    for resume in resumes:
        if not resume.extracted_text or not resume.extracted_text.strip():
            failed += 1
            items.append(
                BatchAnalyzeItem(
                    resume_id=resume.id,
                    filename=resume.original_filename,
                    success=False,
                    error_message="Skipped because no readable text was extracted from this file.",
                )
            )
            continue

        try:
            result = analyze_and_save_resume(db, resume)
            used_demo = result.is_demo_mode
            succeeded += 1
            items.append(
                BatchAnalyzeItem(
                    resume_id=resume.id,
                    filename=resume.original_filename,
                    success=True,
                    candidate_id=result.candidate.id,
                    analysis_mode=result.analysis_mode,
                    is_demo_mode=result.is_demo_mode,
                )
            )
        except AIServiceError as exc:
            failed += 1
            items.append(
                BatchAnalyzeItem(
                    resume_id=resume.id,
                    filename=resume.original_filename,
                    success=False,
                    error_message=str(exc),
                )
            )

    return BatchAnalyzeResponse(
        job_id=job_id,
        total=len(resumes),
        succeeded=succeeded,
        failed=failed,
        is_demo_mode=used_demo,
        notice=DEMO_MODE_NOTICE if used_demo else None,
        results=items,
    )
