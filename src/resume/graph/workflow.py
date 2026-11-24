"""LangGraph orchestration of the five agents.

    START
      |-- parse_resume --.          (parallel: independent inputs)
      '-- analyze_job ---+
                         |-- tailor_resume -------.     (parallel: both need
                         '-- write_cover_letter --+      only candidate + job)
                                                  |
                                        prepare_application
                                                  |
                                             quality_gate -- END

Each agent node validates its own output (resume.quality) and stores the
report in state["validation"]. quality_gate sets state["passed"].
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from resume import quality
from resume.agents.application_assistant import prepare_application
from resume.agents.cover_letter import generate_cover_letter
from resume.agents.job_analyzer import analyze_job
from resume.agents.resume_parser import parse_resume
from resume.agents.resume_tailor import tailor_resume
from resume.graph.state import WorkflowInput, WorkflowState
from resume.schemas.validation import ValidationIssue, ValidationReport

AgentFn = Callable[..., Awaitable[Any]]


@dataclass
class Agents:
    """The agent functions the graph calls. Swap them out in tests."""

    parse_resume: AgentFn = parse_resume
    analyze_job: AgentFn = analyze_job
    tailor_resume: AgentFn = tailor_resume
    generate_cover_letter: AgentFn = generate_cover_letter
    prepare_application: AgentFn = prepare_application


# Retry transient API failures (network, 429, 5xx); not bad input.
RETRY = RetryPolicy(max_attempts=3)


def build_workflow(agents: Agents | None = None):
    a = agents or Agents()

    async def parse_resume_node(state: WorkflowState) -> dict:
        candidate = await a.parse_resume(state["resume_text"])
        report = quality.validate_candidate(candidate, state["resume_text"])
        return {"candidate": candidate, "validation": {report.agent: report}}

    async def analyze_job_node(state: WorkflowState) -> dict:
        job = await a.analyze_job(state["job_description"])
        report = quality.validate_job(job, state["job_description"])
        return {"job": job, "validation": {report.agent: report}}

    async def tailor_resume_node(state: WorkflowState) -> dict:
        tailored = await a.tailor_resume(state["candidate"], state["job"])
        report = quality.validate_tailored_resume(
            tailored, state["candidate"], state["job"]
        )
        return {"tailored_resume": tailored, "validation": {report.agent: report}}

    async def cover_letter_node(state: WorkflowState) -> dict:
        letter = await a.generate_cover_letter(state["candidate"], state["job"])
        report = quality.validate_cover_letter(
            letter, state["candidate"], state["job"], state["job_description"]
        )
        return {"cover_letter": letter, "validation": {report.agent: report}}

    async def application_node(state: WorkflowState) -> dict:
        fields = state.get("application_fields") or []
        if not fields:
            report = ValidationReport(
                agent="application_assistant",
                issues=[ValidationIssue(
                    severity="info", check="skipped",
                    message="No application fields supplied; step skipped.",
                )],
            )
            return {"validation": {report.agent: report}}
        prep = await a.prepare_application(
            state["candidate"], state["job"], state["tailored_resume"],
            state["cover_letter"], fields,
        )
        report = quality.validate_application(prep, fields, state["candidate"])
        return {"application": prep, "validation": {report.agent: report}}

    def quality_gate(state: WorkflowState) -> dict:
        reports = state.get("validation", {})
        return {"passed": all(r.passed for r in reports.values())}

    g = StateGraph(WorkflowState, input_schema=WorkflowInput)
    g.add_node("parse_resume", parse_resume_node, retry_policy=RETRY)
    g.add_node("analyze_job", analyze_job_node, retry_policy=RETRY)
    g.add_node("tailor_resume", tailor_resume_node, retry_policy=RETRY)
    g.add_node("write_cover_letter", cover_letter_node, retry_policy=RETRY)
    g.add_node("prepare_application", application_node, retry_policy=RETRY)
    g.add_node("quality_gate", quality_gate)

    # Stage 1 (parallel): parse resume + analyze job
    g.add_edge(START, "parse_resume")
    g.add_edge(START, "analyze_job")
    # Stage 2 (parallel, waits for BOTH stage-1 nodes)
    g.add_edge(["parse_resume", "analyze_job"], "tailor_resume")
    g.add_edge(["parse_resume", "analyze_job"], "write_cover_letter")
    # Stage 3 (waits for both stage-2 nodes)
    g.add_edge(["tailor_resume", "write_cover_letter"], "prepare_application")
    g.add_edge("prepare_application", "quality_gate")
    g.add_edge("quality_gate", END)

    return g.compile()
