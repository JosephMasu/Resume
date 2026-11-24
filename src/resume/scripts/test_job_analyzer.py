
import asyncio

from resume.agents.job_analyzer import analyze_job
from resume.scripts.samples import SAMPLE_JOB


async def main():
    print("Starting Job Analyzer Agent test...\n")

    job = await analyze_job(SAMPLE_JOB)

    print("JOB ANALYZER OUTPUT")
    print("=" * 60)
    print(job.model_dump_json(indent=2))

    print("\nBASIC VALIDATION")
    print("=" * 60)
    print(f"Job title: {job.job_title}")
    print(f"Company: {job.company_name}")
    print(f"Required skills: {len(job.required_skills)}")
    print(f"Preferred skills: {len(job.preferred_skills)}")
    print(f"Requirements: {len(job.requirements)}")

    assert job.job_title, "Job title was not extracted"
    assert job.company_name, "Company name was not extracted"
    assert job.required_skills, "Required skills were not extracted"
    assert job.requirements, "Requirements were not extracted"
    assert any(r.importance == "preferred" for r in job.requirements), (
        "No preferred requirements found (expected AWS / French / fintech)"
    )

    print("\nJob Analyzer Agent test completed.")


if __name__ == "__main__":
    asyncio.run(main())
