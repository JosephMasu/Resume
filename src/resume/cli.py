"""`resume` command line.

    resume run --cv CV.pdf --job job.txt [--fields form.json]
               [--out output] [--format docx,pdf] [--no-review]

By default the run pauses so you can review the tailored resume and cover
letter (approve / revise with feedback / cancel), and asks the questions
only you can answer (salary, work authorization...). --no-review runs
straight through, as before.
"""

import argparse
import asyncio
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

# Swappable in tests.
_input = input


def _ask(prompt: str) -> str:
    return _input(prompt).strip()


def _parse_args(argv):
    p = argparse.ArgumentParser(
        prog="resume",
        description="Tailor a CV, write a cover letter and prepare application "
                    "answers for one job.",
    )
    sub = p.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Run the full 5-agent workflow")
    run.add_argument("--cv", required=True, help="CV file (.pdf, .docx, .txt, .md)")
    run.add_argument("--job", required=True, help="Job description file (.pdf, .docx, .txt, .md)")
    run.add_argument("--fields", help="Optional JSON file with application form fields")
    run.add_argument("--out", default="output", help="Output folder (default: ./output)")
    run.add_argument("--format", default="docx,pdf",
                     help="Document formats to export: docx, pdf or docx,pdf (default)")
    run.add_argument("--no-review", action="store_true",
                     help="Don't pause for review; run straight through")
    return p.parse_args(argv)


def _rule(title: str = "") -> None:
    print("\n" + "=" * 60 + (f"\n{title}\n" + "=" * 60 if title else ""))


def _print_validation(reports: dict) -> None:
    for name, rep in reports.items():
        errors = [i for i in rep["issues"] if i["severity"] == "error"]
        warnings = [i for i in rep["issues"] if i["severity"] == "warning"]
        status = "PASS" if not errors else "FAIL"
        print(f"  [{status}] {name}: {len(errors)} errors, {len(warnings)} warnings")
        for i in errors + warnings:
            print(f"      {i['severity'].upper()}: {i['message']}")


# ------------------------------------------------------------ review prompts

def ask_review(request: dict, preview_files: list[Path]) -> dict:
    _rule(f"REVIEW YOUR DOCUMENTS (round {request['round']})")
    r, letter = request["tailored_resume"], request["cover_letter"]
    print(f"Summary: {r['professional_summary']}")
    if r["skill_groups"]:
        print("Skills order: " + " > ".join(g["category"] for g in r["skill_groups"]))
    if r["missing_requirements"]:
        print("Job requirements not shown on your CV:")
        for m in r["missing_requirements"]:
            print(f"  - {m}")
    print(f"\nCover letter ({len(letter['full_text'].split())} words):\n")
    print(letter["full_text"])
    print("\nChecks:")
    _print_validation(request["validation"])
    print("\nDraft files to open and read:")
    for f in preview_files:
        print(f"  {f}")
    if request.get("error"):
        print(f"\n! {request['error']}")

    left = request["revisions_left"]
    options = "[a] approve   " + (
        f"[r] revise resume   [l] revise letter   [b] revise both   ({left} left)   " if left else ""
    ) + "[q] cancel"
    while True:
        choice = _ask(f"\n{options}\n> ").lower()
        if choice in ("a", "approve"):
            return {"action": "approve"}
        if choice in ("q", "cancel"):
            return {"action": "cancel"}
        if left and choice in ("r", "l", "b"):
            reply: dict[str, Any] = {"action": "revise"}
            if choice in ("r", "b"):
                reply["resume_feedback"] = _ask("What should change in the resume? ")
            if choice in ("l", "b"):
                reply["letter_feedback"] = _ask("What should change in the cover letter? ")
            return reply
        print("Please choose one of the options above.")


def ask_questions(request: dict, previous: dict) -> dict:
    _rule("QUESTIONS ONLY YOU CAN ANSWER")
    errors = request.get("errors") or {}
    answers = dict(previous)
    for q in request["questions"]:
        print(f"\n{q['label']}" + (" (required)" if q["required"] else " (optional, Enter to skip)"))
        if q["options"]:
            print("  Options: " + ", ".join(q["options"]))
        if q["field_type"] == "boolean":
            print("  Answer yes or no.")
        if q["explanation"]:
            print(f"  Why we ask: {q['explanation']}")
        if q["field_id"] in errors:
            print(f"  ! {errors[q['field_id']]}")
        suggestion = q.get("suggested_answer")
        if suggestion:
            print(f"  Suggested draft: {suggestion}")
            value = _ask("  Your answer (Enter to use the draft): ") or suggestion
        else:
            value = _ask("  Your answer: ")
        answers[q["field_id"]] = value
    return answers


# ------------------------------------------------------------------- run

async def _run(args, agents=None) -> int:
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command

    from resume.graph.workflow import build_workflow
    from resume.quality import format_reports
    from resume.schemas.application import ApplicationField
    from resume.schemas.cover_letter import CoverLetter
    from resume.schemas.tailored_resume import TailoredResume
    from resume.tools.document_loader import DocumentError, load_document
    from resume.tools.exporter import export_documents

    try:
        resume_text = load_document(args.cv)
        job_text = load_document(args.job)
    except DocumentError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    fields = []
    if args.fields:
        raw = json.loads(Path(args.fields).read_text())
        fields = [ApplicationField.model_validate(f) for f in raw]
    formats = tuple(f.strip() for f in args.format.split(",") if f.strip())
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    review = not args.no_review
    graph = build_workflow(agents, review=review,
                           checkpointer=InMemorySaver() if review else None)
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    print(f"CV: {args.cv} ({len(resume_text)} chars) | Job: {args.job} "
          f"({len(job_text)} chars) | Form fields: {len(fields)}"
          + ("" if review else " | review: off"))

    start = time.perf_counter()
    payload: Any = {"resume_text": resume_text, "job_description": job_text,
                    "application_fields": fields}
    previews: list[Path] = []
    answers: dict = {}
    state: dict = {}
    while True:
        async for mode, chunk in graph.astream(payload, config, stream_mode=["updates", "values"]):
            if mode == "values":
                state = chunk
                continue
            for node in chunk:
                if node != "__interrupt__":
                    print(f"  [{time.perf_counter() - start:5.1f}s] {node} done")
        if not review:
            break
        snap = await graph.aget_state(config)
        if not snap.interrupts:
            state = snap.values
            break
        request = snap.interrupts[0].value
        if request["type"] == "review_documents":
            previews = export_documents(
                TailoredResume.model_validate(request["tailored_resume"]),
                CoverLetter.model_validate(request["cover_letter"]),
                out, formats=("pdf",), draft=True,
            ).files
            payload = Command(resume=ask_review(request, previews))
        else:
            answers = ask_questions(request, answers)
            payload = Command(resume=answers)
        print()

    for f in previews:  # drafts are replaced by the final files
        f.unlink(missing_ok=True)

    if state.get("cancelled"):
        print("\nCancelled. No documents were exported.")
        return 1

    exported = export_documents(
        state["tailored_resume"], state["cover_letter"], out,
        formats=formats, draft=not state["passed"],
    )
    (out / "tailored_resume.json").write_text(state["tailored_resume"].model_dump_json(indent=2))
    (out / "cover_letter.txt").write_text(state["cover_letter"].full_text)
    if "application" in state:
        (out / "application.json").write_text(state["application"].model_dump_json(indent=2))
    (out / "validation.json").write_text(json.dumps(
        {k: v.model_dump() for k, v in state["validation"].items()}, indent=2))

    _rule("QUALITY VALIDATION")
    print(format_reports(state["validation"]))
    print(f"\nSaved to {out.resolve()}/")
    for f in exported.files:
        print(f"  {f.name}")
    for w in exported.warnings:
        print(f"Warning: {w}")
    print("PASSED" if state["passed"] else "FAILED - review the errors above")
    return 0 if state["passed"] else 1


def main() -> None:
    args = _parse_args(sys.argv[1:])
    sys.exit(asyncio.run(_run(args)))
