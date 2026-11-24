"""End-to-end test: one CV + one job description through the full
LangGraph workflow (5 real API calls).

Usage (from this folder):
    uv run python test_workflow.py

Writes the full result to <project>/output/workflow_result.json.
"""

import asyncio
import json
import time

from resume.config import PROJECT_ROOT
from resume.graph.workflow import build_workflow
from resume.quality import format_reports
from resume.scripts.samples import SAMPLE_FIELDS, SAMPLE_JOB, SAMPLE_RESUME
from resume.tools.exporter import export_documents


async def main():
    print("Starting end-to-end workflow test (5 agents, 5 API calls)...\n")
    graph = build_workflow()

    start = time.perf_counter()
    state = {}
    async for mode, chunk in graph.astream(
        {
            "resume_text": SAMPLE_RESUME,
            "job_description": SAMPLE_JOB,
            "application_fields": SAMPLE_FIELDS,
        },
        stream_mode=["updates", "values"],
    ):
        if mode == "updates":
            for node in chunk:
                print(f"  [{time.perf_counter() - start:5.1f}s] {node} finished")
        else:
            state = chunk
    total = time.perf_counter() - start

    candidate, job = state["candidate"], state["job"]
    tailored, letter, app = (
        state["tailored_resume"], state["cover_letter"], state["application"]
    )

    print("\n" + "=" * 60 + "\nRESULTS\n" + "=" * 60)
    print(f"Candidate: {candidate.full_name} | {len(candidate.skills)} skills | "
          f"{len(candidate.work_experience)} jobs")
    print(f"Job: {job.job_title} @ {job.company_name}")
    print(f"  required: {job.required_skills}")
    print(f"  preferred: {job.preferred_skills}")
    print(f"Tailored title: {tailored.professional_title}")
    print(f"Tailored summary: {tailored.professional_summary}")
    print(f"Missing requirements: {tailored.missing_requirements}")
    print(f"\nCOVER LETTER\n{'-' * 60}\n{letter.full_text}\n{'-' * 60}")
    print("\nAPPLICATION ANSWERS")
    for a in app.answers:
        flag = "NEEDS INPUT" if a.requires_user_input else f"conf {a.confidence:.1f}"
        print(f"  - {a.field_id}: {a.answer!r} [{flag}]")

    print("\n" + "=" * 60 + "\nQUALITY VALIDATION\n" + "=" * 60)
    print(format_reports(state["validation"]))

    out_dir = PROJECT_ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / "workflow_result.json"
    out.write_text(json.dumps({
        "candidate": candidate.model_dump(),
        "job": job.model_dump(),
        "tailored_resume": tailored.model_dump(),
        "cover_letter": letter.model_dump(),
        "application": app.model_dump(mode="json"),
        "validation": {k: v.model_dump() for k, v in state["validation"].items()},
        "passed": state["passed"],
    }, indent=2))

    exported = export_documents(tailored, letter, out_dir, draft=not state["passed"])
    print("\nEXPORTED DOCUMENTS")
    for f in exported.files:
        print(f"  {f}")
    for w in exported.warnings:
        print(f"  Warning: {w}")

    print(f"\nTotal time: {total:.1f}s")
    print(f"Full result saved to {out}")
    assert state["passed"], "Quality validation found errors (see above)"
    print("\nEnd-to-end workflow test PASSED.")


if __name__ == "__main__":
    asyncio.run(main())
