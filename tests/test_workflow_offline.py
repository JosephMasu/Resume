"""Offline test of the LangGraph wiring with fake agents (no API calls)."""

import asyncio
import time

from resume.graph.workflow import Agents, build_workflow
from resume.scripts.samples import (
    SAMPLE_APPLICATION,
    SAMPLE_CANDIDATE,
    SAMPLE_COVER_LETTER,
    SAMPLE_FIELDS,
    SAMPLE_JOB,
    SAMPLE_JOB_ANALYSIS,
    SAMPLE_RESUME,
    SAMPLE_TAILORED_RESUME,
)

DELAY = 0.3


def fake(result, calls, name):
    async def agent(*args):
        calls.append(name)
        await asyncio.sleep(DELAY)
        return result
    return agent


def make_agents(calls):
    return Agents(
        parse_resume=fake(SAMPLE_CANDIDATE, calls, "parse"),
        analyze_job=fake(SAMPLE_JOB_ANALYSIS, calls, "job"),
        tailor_resume=fake(SAMPLE_TAILORED_RESUME, calls, "tailor"),
        generate_cover_letter=fake(SAMPLE_COVER_LETTER, calls, "letter"),
        prepare_application=fake(SAMPLE_APPLICATION, calls, "application"),
    )


def run(fields=SAMPLE_FIELDS):
    calls = []
    graph = build_workflow(make_agents(calls))
    start = time.perf_counter()
    state = asyncio.run(graph.ainvoke({
        "resume_text": SAMPLE_RESUME,
        "job_description": SAMPLE_JOB,
        "application_fields": fields,
    }))
    return state, calls, time.perf_counter() - start


def test_full_workflow_produces_every_output():
    state, calls, _ = run()
    for key in ("candidate", "job", "tailored_resume", "cover_letter", "application"):
        assert key in state, key
    assert set(state["validation"]) == {
        "resume_parser", "job_analyzer", "resume_tailor",
        "cover_letter", "application_assistant",
    }
    assert state["passed"] is True
    assert calls[-1] == "application"
    assert set(calls[:2]) == {"parse", "job"}
    assert set(calls[2:4]) == {"tailor", "letter"}


def test_stages_run_in_parallel():
    # 5 agents x 0.3s = 1.5s sequential; 3 parallel stages = ~0.9s.
    _, _, elapsed = run()
    assert elapsed < 4 * DELAY, f"took {elapsed:.2f}s - stages not parallel?"


def test_no_fields_skips_application():
    state, calls, _ = run(fields=[])
    assert "application" not in state
    assert "application" not in calls
    assert state["passed"] is True
