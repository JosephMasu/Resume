
import asyncio

from resume.agents.resume_tailor import tailor_resume
from resume.scripts.samples import SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS


async def main():
    print("Starting Resume Tailor Agent test...\n")

    tailored = await tailor_resume(SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS)

    print("RESUME TAILOR OUTPUT")
    print("=" * 60)
    print(tailored.model_dump_json(indent=2))

    print("\nBASIC VALIDATION")
    print("=" * 60)
    print(f"Professional title: {tailored.professional_title}")
    print(f"Work experiences: {len(tailored.work_experience)}")
    print(f"Keywords incorporated: {tailored.keywords_incorporated}")
    print(f"Missing requirements: {tailored.missing_requirements}")

    assert tailored.full_name == SAMPLE_CANDIDATE.full_name, "Name was changed"
    assert tailored.professional_summary, "No tailored summary"

    # Factual accuracy: same employers and dates, no invented skills.
    original = {(w.company, w.start_date, w.end_date)
                for w in SAMPLE_CANDIDATE.work_experience}
    tailored_jobs = {(w.company, w.start_date, w.end_date)
                     for w in tailored.work_experience}
    assert tailored_jobs == original, (
        f"Employers or dates changed: {tailored_jobs ^ original}"
    )
    assert "AWS" not in tailored.skills, "AWS was invented as a skill"

    print("\nResume Tailor Agent test completed.")


if __name__ == "__main__":
    asyncio.run(main())
