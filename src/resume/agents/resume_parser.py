
from langchain_anthropic import ChatAnthropic

from resume.config import settings
from resume.schemas.candidate import CandidateProfile


SYSTEM_PROMPT = """
You are an expert Resume Parsing Agent.

Your responsibility is to extract factual information from
a candidate's resume and convert it into structured data.

RULES:

1. Extract only information explicitly present in the resume.
2. Never invent qualifications, employment history, skills,
   achievements, dates, or certifications.
3. Preserve the original meaning of the candidate's experience.
4. Separate responsibilities from measurable achievements.
5. Extract technologies and tools where explicitly mentioned.
6. Preserve employment and education dates accurately.
7. If information is missing, return an empty string "" or an empty list.
8. Do not rewrite or optimize the resume.
9. Do not assess the candidate's suitability for a job.
10. Do not assume that a skill is present merely because
    it is commonly associated with a job title.
11. Extract profile links (LinkedIn, GitHub, portfolio, blog...) into
    links, with the label shown in the resume and the full URL. URLs
    behind clickable text are listed in a LINKS section at the end.
12. If the resume groups skills under category headings, copy each
    category name and its skills, in order, into skill_groups. Also list
    every skill in skills. If skills are not grouped, leave
    skill_groups empty.

Your output must conform to the supplied CandidateProfile schema.
"""


def create_resume_parser():
    llm = ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
    )

    return llm.with_structured_output(
        CandidateProfile,
        method="json_schema",
    )

async def parse_resume(resume_text: str) -> CandidateProfile:
    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    parser = create_resume_parser()

    result = await parser.ainvoke([
        ("system", SYSTEM_PROMPT),
        (
            "human",
            f"Extract the candidate information from this resume:\n\n"
            f"{resume_text}",
        ),
    ])

    return result
