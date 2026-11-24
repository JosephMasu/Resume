import argparse
import asyncio
import json
import sys
import time
from pathlib import Path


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
    return p.parse_args(argv)


async def _run(args) -> int:
    from resume.graph.workflow import build_workflow
    from resume.quality import format_reports
    from resume.schemas.application import ApplicationField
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

    print(f"CV: {args.cv} ({len(resume_text)} chars) | Job: {args.job} "
          f"({len(job_text)} chars) | Form fields: {len(fields)}\n")

    start = time.perf_counter()
    state = {}
    async for mode, chunk in build_workflow().astream(
        {"resume_text": resume_text, "job_description": job_text,
         "application_fields": fields},
        stream_mode=["updates", "values"],
    ):
        if mode == "updates":
            for node in chunk:
                print(f"  [{time.perf_counter() - start:5.1f}s] {node} done")
        else:
            state = chunk

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tailored_resume.json").write_text(state["tailored_resume"].model_dump_json(indent=2))
    (out / "cover_letter.txt").write_text(state["cover_letter"].full_text)
    if "application" in state:
        (out / "application.json").write_text(state["application"].model_dump_json(indent=2))
    (out / "validation.json").write_text(json.dumps(
        {k: v.model_dump() for k, v in state["validation"].items()}, indent=2))

    formats = tuple(f.strip() for f in args.format.split(",") if f.strip())
    exported = export_documents(
        state["tailored_resume"], state["cover_letter"], out,
        formats=formats, draft=not state["passed"],
    )

    print("\nQUALITY VALIDATION")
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
