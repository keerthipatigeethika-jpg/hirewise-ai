"""The 5 specialized AI agents coordinated by LangGraph."""

from typing import Any
from pydantic import BaseModel, Field

from app.agents.state import ScreeningWorkflowState
from app.services.gemini_client import AIServiceError, invoke_json_with_retry
from app.services.matching_service import compute_candidate_match, normalize_job_requirements
from app.services.resume_analyzer import analyze_resume_text


class _InsightItem(BaseModel):
    point: str
    evidence: str = ""
    source: str = "explicit"  # "explicit" | "inferred"


class _EvaluationPayload(BaseModel):
    summary: str = Field(default="")
    strengths: list[_InsightItem] = Field(default_factory=list)
    verification_areas: list[_InsightItem] = Field(default_factory=list)
    interview_questions: list[str] = Field(default_factory=list)
    evidence_quotes: list[_InsightItem] = Field(default_factory=list)


def _append_trace(state: ScreeningWorkflowState, agent_name: str, summary: str) -> list[dict[str, Any]]:
    trace = list(state.get("trace") or [])
    trace.append({"agent": agent_name, "status": "completed", "summary": summary})
    return trace


# ------------------------------------------------------------------
# Agent 1: Resume Parsing Agent
# ------------------------------------------------------------------
def resume_parsing_agent(state: ScreeningWorkflowState) -> ScreeningWorkflowState:
    """Extracts structured, job-relevant details from raw resume text."""
    parsed, is_demo = analyze_resume_text(
        raw_text=state["resume_text"],
        filename=state.get("resume_filename", ""),
        force_demo=bool(state.get("force_demo", False)),
    )
    parsed_dict = parsed.model_dump()
    skills_count = len(parsed_dict.get("technical_skills", []))
    mode_label = "Demo Mode" if is_demo else "Gemini AI"

    return {
        **state,
        "parsed_resume": parsed_dict,
        "is_demo_mode": is_demo,
        "trace": _append_trace(
            state,
            "Resume Parsing Agent",
            f"Extracted {skills_count} skills and {parsed_dict.get('total_experience_years', 0):.1f} yrs experience ({mode_label}).",
        ),
    }


# ------------------------------------------------------------------
# Agent 2: Job Description Analysis Agent
# ------------------------------------------------------------------
def job_analysis_agent(state: ScreeningWorkflowState) -> ScreeningWorkflowState:
    """Structures the job's required skills, preferred skills, experience, education, and weights."""
    requirements = normalize_job_requirements(state["job_data"])
    req_count = len(requirements["required_skills"])
    pref_count = len(requirements["preferred_skills"])

    return {
        **state,
        "job_requirements": requirements,
        "trace": _append_trace(
            state,
            "Job Description Analysis Agent",
            f"Identified {req_count} required skills, {pref_count} preferred skills, and scoring weights.",
        ),
    }


# ------------------------------------------------------------------
# Agent 3: Candidate Matching Agent
# ------------------------------------------------------------------
def candidate_matching_agent(state: ScreeningWorkflowState) -> ScreeningWorkflowState:
    """Scores candidate vs. job using ONLY job-related criteria and transparent weights."""
    match = compute_candidate_match(
        parsed_resume=state["parsed_resume"],
        job_requirements=state["job_requirements"],
    )

    return {
        **state,
        "matching_result": match,
        "trace": _append_trace(
            state,
            "Candidate Matching Agent",
            f"Calculated transparent job-relevance score: {match['match_score']:.1f}/100.",
        ),
    }


# ------------------------------------------------------------------
# Agent 4: Evaluation Agent
# ------------------------------------------------------------------
def _find_evidence_quote(keyword: str, resume_text: str) -> str:
    """Locate a short real quote from the resume mentioning a skill or requirement."""
    clean_kw = keyword.split("(", 1)[0].strip().lower()
    short_tokens = [t.strip() for t in clean_kw.replace("and", ",").split(",") if len(t.strip()) >= 2]
    search_terms = [clean_kw] + short_tokens

    for line in resume_text.splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if not stripped or len(stripped) < 4:
            continue
        if any(term in lower for term in search_terms if term):
            return stripped[:180]
    return ""


def _build_demo_evaluation(
    parsed_resume: dict[str, Any],
    job_requirements: dict[str, Any],
    matching_result: dict[str, Any],
    resume_text: str,
) -> dict[str, Any]:
    """Build an evidence-based, protected-trait-free evaluation report in Demo Mode."""
    title = job_requirements.get("title", "this role")
    score = matching_result["match_score"]
    matched = matching_result["matching_skills"]
    missing = matching_result["missing_skills"]
    preferred = matching_result["preferred_skills_matched"]
    breakdown = matching_result["score_breakdown"]

    strengths: list[dict[str, str]] = []
    evidence_quotes: list[dict[str, str]] = []

    for skill in matched[:4]:
        quote = _find_evidence_quote(skill, resume_text)
        item = {
            "point": f"Demonstrates required skill: {skill}.",
            "evidence": quote or "Referenced in extracted resume skills or experience.",
            "source": "explicit",
        }
        strengths.append(item)
        if quote:
            evidence_quotes.append({"point": skill, "evidence": quote, "source": "explicit"})

    for pref in preferred[:2]:
        quote = _find_evidence_quote(pref, resume_text)
        strengths.append(
            {
                "point": f"Brings preferred (good-to-have) skill: {pref}.",
                "evidence": quote or "Listed in resume.",
                "source": "explicit",
            }
        )

    if breakdown["experience"]["score"] >= 80:
        exp_items = parsed_resume.get("experience") or []
        exp_quote = exp_items[0].get("evidence", "") if exp_items else ""
        strengths.append(
            {
                "point": breakdown["experience"]["note"],
                "evidence": exp_quote,
                "source": "explicit" if exp_quote else "inferred",
            }
        )

    if not strengths:
        strengths.append(
            {
                "point": "Resume was parsed cleanly, though few direct keyword overlaps with this job were found.",
                "evidence": "",
                "source": "inferred",
            }
        )

    verification_areas: list[dict[str, str]] = []
    for gap in missing[:4]:
        verification_areas.append(
            {
                "point": f"Required skill not clearly evidenced in resume: {gap}.",
                "evidence": "Not found in extracted resume text — ask the candidate before assuming absence.",
                "source": "inferred",
            }
        )
    if breakdown["experience"]["score"] < 80:
        verification_areas.append(
            {
                "point": breakdown["experience"]["note"],
                "evidence": "Verify exact months of internships, freelance work, or full-time experience.",
                "source": "inferred",
            }
        )
    if breakdown["education"]["score"] < 75:
        edu_items = parsed_resume.get("education") or []
        edu_quote = edu_items[0].get("evidence", "") if edu_items else ""
        verification_areas.append(
            {
                "point": breakdown["education"]["note"],
                "evidence": edu_quote or "No matching degree found in extracted text.",
                "source": "explicit" if edu_quote else "inferred",
            }
        )

    interview_questions: list[str] = []
    if matched:
        interview_questions.append(
            f"Can you walk us through a concrete example where you applied {matched[0]} to solve a real problem?"
        )
    if missing:
        interview_questions.append(
            f"This role involves {missing[0]}. Have you worked with it or a similar tool, and how would you ramp up quickly?"
        )
    if len(missing) > 1:
        interview_questions.append(
            f"How comfortable are you with {missing[1]} based on your previous coursework, internships, or projects?"
        )
    projects = parsed_resume.get("projects") or []
    if projects:
        interview_questions.append(
            f"In your project '{projects[0].get('name', 'listed project')}', what was your specific contribution and biggest challenge?"
        )
    interview_questions.append(
        f"What interests you most about the {title} responsibilities described in the job posting?"
    )

    summary = (
        f"Based strictly on the configured job requirements for {title}, this profile received a "
        f"job-relevance indicator of {score:.1f}/100 ({len(matched)} required skill(s) matched, "
        f"{len(missing)} missing or unverified). Generated in Demo Mode — the recruiter makes the final decision."
    )

    return {
        "summary": summary,
        "strengths": strengths,
        "verification_areas": verification_areas,
        "interview_questions": interview_questions[:5],
        "evidence_quotes": evidence_quotes[:6],
    }


def _build_gemini_evaluation(
    parsed_resume: dict[str, Any],
    job_requirements: dict[str, Any],
    matching_result: dict[str, Any],
) -> dict[str, Any]:
    """Ask Gemini for evidence-backed screening insights and tailored interview questions."""
    from langchain_core.prompts import ChatPromptTemplate

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a fair, evidence-based recruitment screening assistant.\n"
                "RULES:\n"
                "1. Evaluate strictly using job-related requirements only.\n"
                "2. NEVER mention or infer age, gender, religion, caste, ethnicity, disability, or marital status.\n"
                "3. Do NOT fabricate skills or experience. Never recommend automatic rejection.\n"
                "4. For every strength and verification area, include a short verbatim `evidence` quote from the resume data and label `source` as 'explicit' (directly stated) or 'inferred' (careful interpretation).\n"
                "5. Output ONLY valid JSON matching this schema:\n{schema}",
            ),
            (
                "human",
                "Job Requirements: {job_requirements}\n\n"
                "Job-Only Resume Profile (identity removed): {resume_profile}\n\n"
                "Calculated Matching Result: {matching_result}\n\n"
                "Write a balanced summary, strengths, areas requiring further verification, "
                "and 4-5 tailored interview questions.",
            ),
        ]
    )

    # Strip identity fields before sending to the Evaluation Agent for extra fairness!
    job_only_profile = {
        k: v
        for k, v in parsed_resume.items()
        if k not in ("full_name", "email", "phone", "location")
    }
    messages = prompt.format_messages(
        schema=_EvaluationPayload.model_json_schema(),
        job_requirements=job_requirements,
        resume_profile=job_only_profile,
        matching_result=matching_result,
    )
    payload = invoke_json_with_retry(messages, _EvaluationPayload, max_retries=1)
    return payload.model_dump()


def evaluation_agent(state: ScreeningWorkflowState) -> ScreeningWorkflowState:
    """Generates evidence-based strengths, gaps to verify, and interview questions."""
    is_demo = bool(state.get("is_demo_mode", True))
    if is_demo:
        insights = _build_demo_evaluation(
            parsed_resume=state["parsed_resume"],
            job_requirements=state["job_requirements"],
            matching_result=state["matching_result"],
            resume_text=state.get("resume_text", ""),
        )
        mode_note = "Demo Mode evaluator"
    else:
        try:
            insights = _build_gemini_evaluation(
                parsed_resume=state["parsed_resume"],
                job_requirements=state["job_requirements"],
                matching_result=state["matching_result"],
            )
            mode_note = "Gemini AI evaluator"
        except AIServiceError:
            # Graceful fallback note so one flaky insight call doesn't discard valid matching data.
            insights = _build_demo_evaluation(
                parsed_resume=state["parsed_resume"],
                job_requirements=state["job_requirements"],
                matching_result=state["matching_result"],
                resume_text=state.get("resume_text", ""),
            )
            mode_note = "fallback local evaluator"

    return {
        **state,
        "evaluation_insights": insights,
        "trace": _append_trace(
            state,
            "Evaluation Agent",
            f"Generated {len(insights['strengths'])} strengths, {len(insights['verification_areas'])} areas to verify, and {len(insights['interview_questions'])} interview questions ({mode_note}).",
        ),
    }


# ------------------------------------------------------------------
# Agent 5: Report Generation Agent
# ------------------------------------------------------------------
def report_generation_agent(state: ScreeningWorkflowState) -> ScreeningWorkflowState:
    """Assembles the final explainable candidate screening report."""
    match = state["matching_result"]
    insights = state["evaluation_insights"]
    breakdown = match["score_breakdown"]

    final_report = {
        "summary": insights.get("summary", ""),
        "experience_assessment": breakdown["experience"]["note"],
        "education_assessment": breakdown["education"]["note"],
        "strengths": insights.get("strengths", []),
        "verification_areas": insights.get("verification_areas", []),
        "interview_questions": insights.get("interview_questions", []),
        "evidence_quotes": insights.get("evidence_quotes", []),
    }

    return {
        **state,
        "final_report": final_report,
        "trace": _append_trace(
            state,
            "Report Generation Agent",
            "Compiled final explainable screening report ready for human recruiter review.",
        ),
    }
