"""Run all 5 agents end to end on sample data.

Usage (from this folder):
    uv run python test_all_agents.py
"""

import asyncio
import time

from resume.agents.application_assistant import prepare_application
from resume.agents.cover_letter import generate_cover_letter
from resume.agents.job_analyzer import analyze_job
from resume.agents.resume_parser import parse_resume
from resume.agents.resume_tailor import tailor_resume
from resume.scripts.samples import SAMPLE_FIELDS, SAMPLE_JOB, SAMPLE_RESUME


def header(step: str, title: str) -> float:
    print(f"\n{'=' * 60}\n[{step}] {title}\n{'=' * 60}")
    return time.perf_counter()


def done(start: float) -> None:
    print(f"-> OK ({time.perf_counter() - start:.1f}s)")


async def main() -> None:
    t = header("1/5", "Resume Parser")
    candidate = await parse_resume(SAMPLE_RESUME)
    print(f"Name: {candidate.full_name}")
    print(f"Skills: {len(candidate.skills)} | Jobs: {len(candidate.work_experience)}")
    assert candidate.full_name, "No name extracted"
    assert candidate.work_experience, "No work experience extracted"
    done(t)

    t = header("2/5", "Job Analyzer")
    job = await analyze_job(SAMPLE_JOB)
    print(f"Title: {job.job_title} @ {job.company_name}")
    print(f"Required skills: {job.required_skills}")
    print(f"Preferred skills: {job.preferred_skills}")
    print(f"Requirements: {len(job.requirements)}")
    assert job.job_title, "No job title extracted"
    assert job.required_skills, "No required skills extracted"
    done(t)

    t = header("3/5", "Resume Tailor")
    tailored = await tailor_resume(candidate, job)
    print(f"Title: {tailored.professional_title}")
    print(f"Summary: {tailored.professional_summary}")
    print(f"Keywords used: {tailored.keywords_incorporated}")
    print(f"Missing requirements: {tailored.missing_requirements}")
    assert tailored.professional_summary, "No tailored summary"
    assert len(tailored.work_experience) == len(candidate.work_experience), (
        "Tailor changed the number of jobs"
    )
    done(t)

    t = header("4/5", "Cover Letter")
    letter = await generate_cover_letter(candidate, job)
    print(letter.full_text)
    print(f"\nInformation gaps: {letter.information_gaps}")
    assert letter.full_text, "Empty cover letter"
    done(t)

    t = header("5/5", "Application Assistant")
    prep = await prepare_application(candidate, job, tailored, letter, SAMPLE_FIELDS)
    for a in prep.answers:
        flag = "NEEDS INPUT" if a.requires_user_input else f"conf {a.confidence:.1f}"
        print(f"- {a.field_id}: {a.answer!r} [{flag}]")
    print(f"Unanswered: {prep.unanswered_fields}")
    answered_ids = {a.field_id for a in prep.answers}
    assert answered_ids == {f.field_id for f in SAMPLE_FIELDS}, (
        f"Field ids don't match: {answered_ids}"
    )
    by_id = {a.field_id: a for a in prep.answers}
    # Salary and work authorization are not in the resume: must not be invented.
    assert by_id["salary"].requires_user_input, "Salary was invented"
    assert by_id["work_auth"].requires_user_input, "Work authorization was invented"
    done(t)

    print("\nAll 5 agents passed.")


if __name__ == "__main__":
    asyncio.run(main())
