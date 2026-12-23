"""Shared state passed through the 5-agent LangGraph screening workflow."""

from typing import Any, TypedDict


class ScreeningWorkflowState(TypedDict, total=False):
    """Structured notebook handed from one AI agent to the next.

    Agent flow:
    1. Resume Parsing Agent       -> fills `parsed_resume`, `is_demo_mode`
    2. Job Description Agent      -> fills `job_requirements`
    3. Candidate Matching Agent   -> fills `matching_result`
    4. Evaluation Agent           -> fills `evaluation_insights`
    5. Report Generation Agent    -> fills `final_report`
    """

    # Inputs provided when the workflow starts
    resume_text: str
    resume_filename: str
    job_data: dict[str, Any]
    force_demo: bool

    # Outputs added step by step by the 5 agents
    parsed_resume: dict[str, Any]
    is_demo_mode: bool
    job_requirements: dict[str, Any]
    matching_result: dict[str, Any]
    evaluation_insights: dict[str, Any]
    final_report: dict[str, Any]

    # Simple trace log so beginners and recruiters can inspect every step
    trace: list[dict[str, Any]]
