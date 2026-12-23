"""LangGraph workflow orchestrator coordinating all 5 screening agents."""

from typing import Any

from app.agents.nodes import (
    candidate_matching_agent,
    evaluation_agent,
    job_analysis_agent,
    report_generation_agent,
    resume_parsing_agent,
)
from app.agents.state import ScreeningWorkflowState


def build_screening_graph():
    """Build and compile the 5-agent LangGraph StateGraph."""
    from langgraph.graph import END, START, StateGraph

    graph = StateGraph(ScreeningWorkflowState)

    graph.add_node("resume_parsing_agent", resume_parsing_agent)
    graph.add_node("job_analysis_agent", job_analysis_agent)
    graph.add_node("candidate_matching_agent", candidate_matching_agent)
    graph.add_node("evaluation_agent", evaluation_agent)
    graph.add_node("report_generation_agent", report_generation_agent)

    graph.add_edge(START, "resume_parsing_agent")
    graph.add_edge("resume_parsing_agent", "job_analysis_agent")
    graph.add_edge("job_analysis_agent", "candidate_matching_agent")
    graph.add_edge("candidate_matching_agent", "evaluation_agent")
    graph.add_edge("evaluation_agent", "report_generation_agent")
    graph.add_edge("report_generation_agent", END)

    return graph.compile()


def run_screening_workflow(
    resume_text: str,
    resume_filename: str,
    job_data: dict[str, Any],
    force_demo: bool = False,
) -> ScreeningWorkflowState:
    """Execute the 5-agent workflow and return the completed state + trace."""
    initial_state: ScreeningWorkflowState = {
        "resume_text": resume_text,
        "resume_filename": resume_filename,
        "job_data": job_data,
        "force_demo": force_demo,
        "trace": [],
    }

    compiled_graph = build_screening_graph()
    return compiled_graph.invoke(initial_state)
