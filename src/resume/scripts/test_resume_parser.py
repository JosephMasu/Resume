
import asyncio
from resume.agents.resume_parser import parse_resume


SAMPLE_RESUME = """
MASU MUHINDO JOSEPH
Kampala, Uganda
Email: masu@example.com
Phone: +256 700 000000
GitHub: https://github.com/example-candidate

PROFESSIONAL SUMMARY
Software Engineer and AI Engineer with over 6 years of experience
building production software, fintech applications, and AI-powered
systems. Experienced in Python, JavaScript, TypeScript, React,
Node.js, and machine learning.

WORK EXPERIENCE

Software Engineer & Co-Founder
Shwary, Remote
September 2025 - Present

- Build digital payment infrastructure for underserved communities
  across East Africa.
- Develop full-stack application features using TypeScript and React.
- Contribute to product architecture and technical decisions.

Frontend Team Lead
VizionMate, Remote
April 2025 - June 2026

- Led frontend development and coordinated engineering activities.
- Reviewed code and maintained frontend development standards.
- Built user interfaces using React and TypeScript.

Full-Stack Engineer
QuariLabs, Uganda
February 2022 - April 2024

- Developed full-stack web applications.
- Built backend services using Python and Java.
- Worked with PostgreSQL and modern frontend frameworks.

EDUCATION

Bachelor of Information Technology
International University of East Africa
Graduated: 2021
CGPA: 4.38/5.00

TECHNICAL SKILLS

Languages: Python, Java, JavaScript, TypeScript
Frontend: React, Next.js
Backend and Data: Node.js, Django, Spring Boot, PostgreSQL
Applied AI: LangChain, LangGraph, Machine Learning, RAG, LLM Agents

LANGUAGES

English, French, Swahili.
"""


async def main():
    print("Starting Resume Parser Agent test...\n")

    candidate = await parse_resume(SAMPLE_RESUME)

    print("RESUME PARSER OUTPUT")
    print("=" * 60)
    print(candidate.model_dump_json(indent=2))

    print("\nBASIC VALIDATION")
    print("=" * 60)
    print(f"Name extracted: {candidate.full_name}")
    print(f"Skills extracted: {len(candidate.skills)}")
    print(f"Work experiences extracted: {len(candidate.work_experience)}")
    print(f"Education records extracted: {len(candidate.education)}")

    assert candidate.full_name, "Candidate name was not extracted"
    assert candidate.work_experience, "Work experience was not extracted"
    assert candidate.education, "Education was not extracted"

    print("\nResume Parser Agent test completed.")


if __name__ == "__main__":
    asyncio.run(main())
