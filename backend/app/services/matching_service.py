"""Transparent, fair, job-only candidate matching and scoring engine.

IMPORTANT FAIRNESS PRINCIPLES:
- NEVER reads candidate name, email, phone, age, gender, religion, caste,
  ethnicity, disability, marital status, or photos.
- Uses ONLY job-related skills, relevant work experience, education match,
  and relevant project experience.
- Always returns the exact weights used and per-category breakdown.
- Score is an assistive job-relevance indicator, NOT a judgment of candidate quality.
"""

import re
from typing import Any


# Simple synonym dictionary so different phrasings of the same skill match accurately.
_SKILL_ALIASES: dict[str, list[str]] = {
    "python": ["python", "py"],
    "rest api": ["rest api", "rest apis", "fastapi", "flask", "django rest", "restful"],
    "fastapi": ["fastapi", "rest api", "rest apis"],
    "flask": ["flask", "rest api", "rest apis"],
    "sql": ["sql", "postgresql", "postgres", "mysql", "sqlite", "relational database", "relational databases"],
    "git": ["git", "github", "gitlab", "version control"],
    "llm": ["llm", "llms", "generative ai", "genai", "google gemini", "gemini api", "openai", "langchain", "langgraph"],
    "machine learning": ["machine learning", "ml", "scikit-learn", "tensorflow", "pytorch", "deep learning"],
    "react": ["react", "reactjs", "frontend", "typescript", "javascript", "html", "css"],
    "docker": ["docker", "container", "containers", "cloud", "aws", "gcp", "azure", "cloud run"],
    "seo": ["seo", "keyword research", "on-page", "search engine optimization", "search engine optimisation"],
    "google analytics": ["google analytics", "ga4", "ga", "web analytics"],
    "social media": ["social media", "instagram", "linkedin campaigns", "social media marketing", "social media campaign"],
    "content writing": ["content writing", "copywriting", "blog writing", "content creation"],
    "google ads": ["google ads", "sem", "ppc", "paid search"],
    "email marketing": ["email marketing", "mailchimp", "hubspot", "newsletter"],
    "meta ads": ["meta ads", "facebook ads", "instagram ads"],
    "reporting dashboard": ["looker studio", "data studio", "reporting dashboard", "power bi", "tableau"],
    "mentoring": ["mentor", "mentoring", "coaching", "team mentoring"],
}

_STOP_WORDS = {
    "and", "or", "the", "with", "for", "of", "in", "to", "a", "an", "on", "at",
    "such", "as", "using", "building", "basic", "experience", "knowledge",
    "skills", "good", "have", "related", "field", "degree", "example",
}


def _extract_skill_aliases(requirement: str) -> set[str]:
    """Return lowercase phrases/keywords that satisfy a single job requirement string."""
    req_lower = requirement.lower().strip()
    aliases: set[str] = {req_lower}

    # Include short text before parentheses, e.g. "SEO (keyword research)" -> "seo"
    base = re.sub(r"\([^)]*\)", "", req_lower).strip()
    if base:
        aliases.add(base)

    # Include terms inside parentheses, e.g. "(FastAPI or Flask)" -> "fastapi", "flask"
    for paren in re.findall(r"\(([^)]*)\)", req_lower):
        for token in re.split(r"[,/]|\bor\b|\band\b", paren):
            cleaned = token.strip()
            if len(cleaned) >= 2 and cleaned not in _STOP_WORDS:
                aliases.add(cleaned)

    # Add dictionary synonyms if any key appears in the requirement.
    for key, synonyms in _SKILL_ALIASES.items():
        if key in req_lower or any(s in req_lower for s in synonyms[:2]):
            aliases.update(synonyms)

    # Remove generic stopwords and overly tiny phrases.
    return {a for a in aliases if len(a) >= 2 and a not in _STOP_WORDS}


def _candidate_matches_requirement(
    requirement: str,
    candidate_skills_blob: str,
    candidate_full_job_blob: str,
) -> bool:
    """Check whether a candidate's skills or job text match a required/preferred skill."""
    aliases = _extract_skill_aliases(requirement)
    for alias in aliases:
        # Word-boundary regex prevents "ga" matching inside "engagement" or "java" inside "javascript".
        pattern = rf"(?<![a-zA-Z0-9]){re.escape(alias)}(?![a-zA-Z0-9])"
        if re.search(pattern, candidate_skills_blob):
            return True
        # Also allow matches in project descriptions/experience highlights when it's a specific phrase.
        if len(alias) >= 3 and re.search(pattern, candidate_full_job_blob):
            return True
    return False


def _score_education(requirement: str, education_items: list[dict[str, Any]]) -> tuple[float, str]:
    """Score educational qualification relevance from 0 to 100."""
    if not requirement.strip():
        return 100.0, "No strict education requirement specified for this job."
    if not education_items:
        return 0.0, "No education details were found in the resume; verify manually."

    edu_text = " ".join(
        f"{item.get('degree', '')} {item.get('field_of_study', '')} {item.get('evidence', '')}"
        for item in education_items
    ).lower()
    req_lower = requirement.lower()

    has_degree = any(
        token in edu_text
        for token in (
            "bachelor", "b.tech", "btech", "b.e", "b.sc", "bsc", "b.com", "bcom",
            "bca", "bba", "b.a", "master", "m.tech", "mtech", "m.sc", "msc", "mca", "mba", "phd",
        )
    )
    has_advanced = any(token in edu_text for token in ("master", "m.tech", "mtech", "m.sc", "mca", "mba", "phd"))

    # Domain keyword groups
    tech_req = any(k in req_lower for k in ("computer science", "information technology", " it ", "software", "data science", "computing"))
    mkt_req = any(k in req_lower for k in ("marketing", "business", "mass communication", "commerce", "media", "advertising", "mba"))

    domain_match = False
    if tech_req:
        domain_match = any(
            k in edu_text
            for k in ("computer science", "computer", "information technology", "software", "data science", "artificial intelligence", "electronics", "bca", "mca", "b.tech cs")
        )
    elif mkt_req:
        domain_match = any(
            k in edu_text
            for k in ("marketing", "business", "management", "mass communication", "journalism", "media", "commerce", "mba", "bba", "b.com")
        )
    else:
        req_words = {w for w in re.findall(r"[a-z]{4,}", req_lower) if w not in _STOP_WORDS}
        domain_match = any(w in edu_text for w in req_words)

    if domain_match and has_degree:
        bonus = 100.0 if (has_advanced or "mba" not in req_lower) else 92.0
        return bonus, "Candidate's degree level and field align closely with the job requirement."
    if domain_match:
        return 80.0, "Education field appears relevant; confirm degree completion level."
    if has_degree:
        return 40.0, "Candidate holds a degree, though in a different field than requested."
    return 25.0, "Listed qualification does not clearly match the required degree; verify manually."


def _score_experience(candidate_years: float, min_years: float) -> tuple[float, str]:
    """Score relevant experience years from 0 to 100 relative to the job minimum."""
    if min_years <= 0:
        return 100.0, f"No minimum experience required ({candidate_years:.1f} yrs listed)."
    if candidate_years <= 0:
        return 0.0, f"No work/internship duration identified (job asks for {min_years:.1f}+ yrs)."
    if candidate_years >= min_years:
        extra_ratio = min((candidate_years - min_years) / max(min_years, 1.0), 1.0)
        score = min(100.0, 88.0 + 12.0 * extra_ratio)
        return round(score, 1), f"Meets minimum requirement ({candidate_years:.1f} yrs vs {min_years:.1f} yrs minimum)."
    ratio = candidate_years / min_years
    score = round(max(10.0, ratio * 80.0), 1)
    return score, f"Below minimum experience ({candidate_years:.1f} yrs vs {min_years:.1f} yrs minimum)."


def _score_projects(
    projects: list[dict[str, Any]],
    required_skills: list[str],
    preferred_skills: list[str],
    experience_items: list[dict[str, Any]],
) -> tuple[float, str]:
    """Score project relevance from 0 to 100 based on job-skill overlap."""
    all_target = required_skills + preferred_skills
    if not projects and not experience_items:
        return 0.0, "No relevant projects were listed in the resume."

    project_blob = " ".join(
        f"{p.get('name', '')} {p.get('description', '')} {' '.join(p.get('technologies', []))} {p.get('evidence', '')}"
        for p in projects
    ).lower()
    exp_blob = " ".join(
        f"{e.get('title', '')} {' '.join(e.get('highlights', []))} {e.get('evidence', '')}"
        for e in experience_items
    ).lower()

    if not all_target:
        return (75.0 if projects else 40.0), "Projects are listed; no specific skill targets defined."

    req_hits = sum(
        1 for req in required_skills if _candidate_matches_requirement(req, project_blob, project_blob)
    )
    pref_hits = sum(
        1 for pref in preferred_skills if _candidate_matches_requirement(pref, project_blob, project_blob)
    )
    exp_hits = sum(
        1 for req in required_skills if _candidate_matches_requirement(req, exp_blob, exp_blob)
    )

    if projects:
        req_ratio = req_hits / len(required_skills) if required_skills else 0.5
        pref_ratio = pref_hits / len(preferred_skills) if preferred_skills else 0.0
        exp_support = (exp_hits / len(required_skills)) if required_skills else 0.0
        score = min(100.0, (req_ratio * 70.0) + (pref_ratio * 20.0) + (exp_support * 25.0))
        if req_hits == 0 and pref_hits == 0 and exp_hits == 0:
            return 0.0, "Projects are listed, but do not clearly match this job's skills."
        return round(score, 1), f"Projects/applied work demonstrate {req_hits} required and {pref_hits} preferred skill areas."

    # No separate projects section — give partial credit if hands-on work covers job skills.
    exp_ratio = exp_hits / len(required_skills) if required_skills else 0.0
    score = round(exp_ratio * 75.0, 1)
    if exp_hits == 0:
        return 0.0, "No projects or job-relevant hands-on highlights detected."
    return score, f"No separate Projects section; work highlights cover {exp_hits} required skill areas."


def normalize_job_requirements(job_data: dict[str, Any]) -> dict[str, Any]:
    """Build a clean structured job requirement snapshot for the workflow."""
    weights = {
        "skills": float(job_data.get("weight_skills", 40.0)),
        "experience": float(job_data.get("weight_experience", 30.0)),
        "education": float(job_data.get("weight_education", 15.0)),
        "projects": float(job_data.get("weight_projects", 15.0)),
    }
    total_w = sum(weights.values()) or 100.0
    # Normalize safely just in case of rounding drift.
    weights = {k: round((v / total_w) * 100.0, 2) for k, v in weights.items()}

    return {
        "title": job_data.get("title", ""),
        "department": job_data.get("department", ""),
        "required_skills": list(job_data.get("required_skills") or []),
        "preferred_skills": list(job_data.get("preferred_skills") or []),
        "min_experience_years": float(job_data.get("min_experience_years", 0.0) or 0.0),
        "education_requirement": job_data.get("education_requirement", ""),
        "description": job_data.get("description", ""),
        "weights": weights,
    }


def compute_candidate_match(
    parsed_resume: dict[str, Any],
    job_requirements: dict[str, Any],
) -> dict[str, Any]:
    """Compute a deterministic, transparent, job-only match score (0–100).

    Explicitly ignores candidate identity and protected attributes.
    """
    required_skills = job_requirements.get("required_skills", [])
    preferred_skills = job_requirements.get("preferred_skills", [])
    min_exp = float(job_requirements.get("min_experience_years", 0.0) or 0.0)
    edu_req = job_requirements.get("education_requirement", "")
    weights = job_requirements.get("weights", {"skills": 40, "experience": 30, "education": 15, "projects": 15})

    # Build ONLY job-related text blobs (never include name, email, phone, location!).
    tech_skills = parsed_resume.get("technical_skills", []) or []
    soft_skills = parsed_resume.get("soft_skills", []) or []
    experience = parsed_resume.get("experience", []) or []
    education = parsed_resume.get("education", []) or []
    projects = parsed_resume.get("projects", []) or []
    certifications = parsed_resume.get("certifications", []) or []
    candidate_years = float(parsed_resume.get("total_experience_years", 0.0) or 0.0)

    skills_blob = " , ".join(tech_skills + soft_skills + certifications).lower()
    job_content_blob = " ".join(
        [
            skills_blob,
            " ".join(f"{e.get('title', '')} {' '.join(e.get('highlights', []))}" for e in experience),
            " ".join(f"{p.get('name', '')} {p.get('description', '')} {' '.join(p.get('technologies', []))}" for p in projects),
        ]
    ).lower()

    matching_skills = [
        req for req in required_skills if _candidate_matches_requirement(req, skills_blob, job_content_blob)
    ]
    missing_skills = [req for req in required_skills if req not in matching_skills]
    preferred_matched = [
        pref for pref in preferred_skills if _candidate_matches_requirement(pref, skills_blob, job_content_blob)
    ]

    # Category 1: Skills score (0–100)
    if required_skills:
        req_score = (len(matching_skills) / len(required_skills)) * 85.0
        pref_score = (len(preferred_matched) / len(preferred_skills)) * 15.0 if preferred_skills else 15.0
        skills_score = round(min(100.0, req_score + pref_score), 1)
    elif preferred_skills:
        skills_score = round((len(preferred_matched) / len(preferred_skills)) * 100.0, 1)
    else:
        skills_score = 50.0

    skills_note = (
        f"Matched {len(matching_skills)} of {len(required_skills)} required skills"
        + (f" and {len(preferred_matched)} of {len(preferred_skills)} preferred skills." if preferred_skills else ".")
    )

    # Category 2: Experience score (0–100), scaled by role relevance so
    # unrelated years (e.g., 4 yrs marketing for a Python dev role) do not inflate the score.
    raw_exp_score, raw_exp_note = _score_experience(candidate_years, min_exp)
    if required_skills:
        skill_relevance_ratio = len(matching_skills) / len(required_skills)
        # 0% required skills matched -> 0.12x relevance multiplier; >= 50% matched -> full 1.0x credit.
        relevance_multiplier = min(1.0, 0.12 + (skill_relevance_ratio / 0.5) * 0.88)
        exp_score = round(raw_exp_score * relevance_multiplier, 1)
        if skill_relevance_ratio == 0 and candidate_years > 0:
            exp_note = (
                f"{candidate_years:.1f} yrs experience listed, but no required skills for this role matched "
                "(experience weighted down for low role relevance)."
            )
        else:
            exp_note = raw_exp_note
    else:
        exp_score, exp_note = raw_exp_score, raw_exp_note

    # Category 3: Education score (0–100)
    edu_score, edu_note = _score_education(edu_req, education)
    if required_skills and len(matching_skills) == 0 and edu_score == 40.0:
        edu_score = 20.0
        edu_note = "Degree is in an unrelated field and no required role skills matched."

    # Category 4: Projects score (0–100)
    proj_score, proj_note = _score_projects(projects, required_skills, preferred_skills, experience)

    # Final weighted score (0–100)
    final_score = (
        skills_score * (weights["skills"] / 100.0)
        + exp_score * (weights["experience"] / 100.0)
        + edu_score * (weights["education"] / 100.0)
        + proj_score * (weights["projects"] / 100.0)
    )
    final_score = round(max(0.0, min(100.0, final_score)), 1)

    if final_score >= 75:
        recommendation = "Strong requirement match — suggest recruiter review for shortlist"
    elif final_score >= 50:
        recommendation = "Moderate match — review strengths and gaps carefully"
    else:
        recommendation = "Lower requirement match — verify manually before deciding"

    return {
        "match_score": final_score,
        "weights_used": weights,
        "score_breakdown": {
            "skills": {
                "score": skills_score,
                "weight": weights["skills"],
                "weighted_points": round(skills_score * (weights["skills"] / 100.0), 1),
                "note": skills_note,
            },
            "experience": {
                "score": exp_score,
                "weight": weights["experience"],
                "weighted_points": round(exp_score * (weights["experience"] / 100.0), 1),
                "note": exp_note,
            },
            "education": {
                "score": edu_score,
                "weight": weights["education"],
                "weighted_points": round(edu_score * (weights["education"] / 100.0), 1),
                "note": edu_note,
            },
            "projects": {
                "score": proj_score,
                "weight": weights["projects"],
                "weighted_points": round(proj_score * (weights["projects"] / 100.0), 1),
                "note": proj_note,
            },
        },
        "matching_skills": matching_skills,
        "missing_skills": missing_skills,
        "preferred_skills_matched": preferred_matched,
        "ai_recommendation": recommendation,
        "disclaimer": (
            "This score reflects alignment with the configured job requirements only. "
            "It is not an objective measure of candidate quality. The recruiter makes the final decision."
        ),
    }
