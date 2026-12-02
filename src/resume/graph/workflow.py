"""LangGraph orchestration of the five agents.

Automatic mode (review=False):

    START
      |-- parse_resume --.          (parallel: independent inputs)
      '-- analyze_job ---+
                         |-- tailor_resume -------.     (parallel: both need
                         '-- write_cover_letter --+      only candidate + job)
                                                  |
                                        prepare_application
                                                  |
                                             quality_gate -- END

Review mode (review=True) adds three pauses for the candidate:

    tailor_resume + write_cover_letter
              |
       review_documents  <-----------.   PAUSE: approve / revise / cancel
         |      |      '-> revise_documents   (max MAX_REVISIONS rounds)
         |      '-> quality_gate (cancel)
    prepare_application
              |
       review_answers                     PAUSE: answer questions the agent
              |                                  could not answer from the CV
         quality_gate -- END

Review mode needs a checkpointer (it saves the run while paused). Resume a
paused run with graph.ainvoke(Command(resume=<reply>), config).
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, interrupt

from resume import quality
from resume.agents.application_assistant import prepare_application
from resume.agents.cover_letter import generate_cover_letter
from resume.agents.job_analyzer import analyze_job
from resume.agents.resume_parser import parse_resume
from resume.agents.resume_tailor import tailor_resume
from resume.graph import review as rv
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


def build_workflow(agents: Agents | None = None, *, review: bool = False, checkpointer=None):
    if review and checkpointer is None:
        raise ValueError("review=True needs a checkpointer, e.g. InMemorySaver()")
    a = agents or Agents()

    # ------------------------------------------------------------ agents
    async def parse_resume_node(state: WorkflowState) -> dict:
        candidate = await a.parse_resume(state["resume_text"])
        report = quality.validate_candidate(candidate, state["resume_text"])
        return {"candidate": candidate, "validation": {report.agent: report}}

    async def analyze_job_node(state: WorkflowState) -> dict:
        job = await a.analyze_job(state["job_description"])
        report = quality.validate_job(job, state["job_description"])
        return {"job": job, "validation": {report.agent: report}}

    def _tailor_update(state, tailored) -> dict:
        report = quality.validate_tailored_resume(tailored, state["candidate"], state["job"])
        return {"tailored_resume": tailored, "validation": {report.agent: report}}

    def _letter_update(state, letter) -> dict:
        report = quality.validate_cover_letter(
            letter, state["candidate"], state["job"], state["job_description"]
        )
        return {"cover_letter": letter, "validation": {report.agent: report}}

    async def tailor_resume_node(state: WorkflowState) -> dict:
        return _tailor_update(state, await a.tailor_resume(state["candidate"], state["job"]))

    async def cover_letter_node(state: WorkflowState) -> dict:
        return _letter_update(
            state, await a.generate_cover_letter(state["candidate"], state["job"])
        )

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

    # ------------------------------------------------------------ review
    def review_documents(state: WorkflowState) -> Command:
        # No API calls before interrupt(): this node re-runs on resume.
        done = state.get("review_round", 0)
        error = ""
        while True:
            reply = interrupt({
                "type": "review_documents",
                "round": done + 1,
                "revisions_left": rv.MAX_REVISIONS - done,
                "error": error,
                "tailored_resume": state["tailored_resume"].model_dump(),
                "cover_letter": state["cover_letter"].model_dump(),
                "validation": {
                    k: state["validation"][k].model_dump()
                    for k in ("resume_tailor", "cover_letter") if k in state["validation"]
                },
            })
            decision, error = rv.parse_decision(reply, rv.MAX_REVISIONS - done)
            if decision:
                break

        if decision.action == "approve":
            return Command(goto="prepare_application", update={"documents_approved": True})
        if decision.action == "cancel":
            return Command(goto="quality_gate", update={"documents_approved": False, "cancelled": True})
        return Command(goto="revise_documents", update={"pending_feedback": {
            "resume": decision.resume_feedback.strip(),
            "cover_letter": decision.letter_feedback.strip(),
        }})

    async def revise_documents(state: WorkflowState) -> dict:
        fb = state.get("pending_feedback") or {}
        jobs = {}
        if fb.get("resume"):
            jobs["resume"] = a.tailor_resume(
                state["candidate"], state["job"],
                feedback=fb["resume"], previous=state["tailored_resume"],
            )
        if fb.get("cover_letter"):
            jobs["cover_letter"] = a.generate_cover_letter(
                state["candidate"], state["job"],
                feedback=fb["cover_letter"], previous=state["cover_letter"],
            )
        results = dict(zip(jobs, await asyncio.gather(*jobs.values())))  # parallel

        update: dict = {"review_round": state.get("review_round", 0) + 1, "pending_feedback": {}}
        validation = {}
        if "resume" in results:
            u = _tailor_update(state, results["resume"])
            validation |= u.pop("validation")
            update |= u
        if "cover_letter" in results:
            u = _letter_update(state, results["cover_letter"])
            validation |= u.pop("validation")
            update |= u
        update["validation"] = validation
        return update

    def review_answers(state: WorkflowState) -> dict:
        prep = state.get("application")
        if prep is None:
            return {}
        fields = {f.field_id: f for f in state.get("application_fields") or []}
        pending = [ans for ans in prep.answers if ans.requires_user_input and ans.field_id in fields]
        if not pending:
            return {}

        answers: dict = {}
        errors: dict = {}
        while True:
            ask = [p for p in pending if p.field_id not in answers]
            reply = interrupt({
                "type": "answer_questions",
                "questions": [rv.question(fields[p.field_id], p.answer, p.explanation) for p in ask],
                "errors": errors,
            })
            clean, errors = rv.check_answers(reply, fields, [p.field_id for p in ask])
            answers |= clean
            if not errors:
                break

        updated = rv.apply_answers(prep, answers)
        report = quality.validate_application(updated, list(fields.values()), state["candidate"])
        return {"application": updated, "validation": {report.agent: report}}

    def quality_gate(state: WorkflowState) -> dict:
        reports = state.get("validation", {})
        ok = all(r.passed for r in reports.values())
        if review:
            ok = ok and state.get("documents_approved", False)
        return {"passed": ok}

    # ------------------------------------------------------------ graph
    g = StateGraph(WorkflowState, input_schema=WorkflowInput)
    g.add_node("parse_resume", parse_resume_node, retry_policy=RETRY)
    g.add_node("analyze_job", analyze_job_node, retry_policy=RETRY)
    g.add_node("tailor_resume", tailor_resume_node, retry_policy=RETRY)
    g.add_node("write_cover_letter", cover_letter_node, retry_policy=RETRY)
    g.add_node("prepare_application", application_node, retry_policy=RETRY)
    g.add_node("quality_gate", quality_gate)

    g.add_edge(START, "parse_resume")
    g.add_edge(START, "analyze_job")
    g.add_edge(["parse_resume", "analyze_job"], "tailor_resume")
    g.add_edge(["parse_resume", "analyze_job"], "write_cover_letter")

    if review:
        g.add_node("review_documents", review_documents,
                   destinations=("revise_documents", "prepare_application", "quality_gate"))
        g.add_node("revise_documents", revise_documents, retry_policy=RETRY)
        g.add_node("review_answers", review_answers)
        g.add_edge(["tailor_resume", "write_cover_letter"], "review_documents")
        g.add_edge("revise_documents", "review_documents")
        g.add_edge("prepare_application", "review_answers")
        g.add_edge("review_answers", "quality_gate")
    else:
        g.add_edge(["tailor_resume", "write_cover_letter"], "prepare_application")
        g.add_edge("prepare_application", "quality_gate")
    g.add_edge("quality_gate", END)

    return g.compile(checkpointer=checkpointer)
