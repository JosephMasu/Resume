
from langchain_anthropic import ChatAnthropic

from resume.config import settings
from resume.schemas.job import JobAnalysis


SYSTEM_PROMPT = """
You are an expert Job Analysis Agent.

Your responsibility is to analyze job descriptions and
extract structured information that can be used by other
AI agents in a recruitment assistance platform.

OBJECTIVES:

1. Identify the job title and hiring organization.
2. Extract the job location and employment type.
3. Identify the seniority level.
4. Summarize the job description.
5. Extract the main responsibilities.
6. Identify mandatory and preferred skills.
7. Identify technical and non-technical requirements.
8. Extract education and experience requirements.
9. Identify important keywords used in the job description.

RULES:

- Only extract information supported by the job description.
- Never invent company information or job requirements.
- Distinguish mandatory requirements from preferred qualifications.
- Do not assume that a skill is mandatory unless the description
  indicates that it is.
- Preserve important technical terminology.
- Avoid duplicate keywords.
- Keep extracted requirements concise and meaningful.
- If information is missing, return an empty string "" or an empty list.
- Do not evaluate a candidate.
- Do not generate resumes or cover letters.

CATEGORIES FOR REQUIREMENTS:

- education
- experience
- technical_skill
- soft_skill
- certification
- language
- other

IMPORTANCE VALUES:

- required
- preferred
- unspecified

Return structured output matching the JobAnalysis schema.
"""


def create_job_analyzer():
    llm = ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
    )

    return llm.with_structured_output(
        JobAnalysis,
        method="json_schema",
    )


async def analyze_job(job_description: str) -> JobAnalysis:
    if not job_description.strip():
        raise ValueError("Job description cannot be empty.")

    analyzer = create_job_analyzer()

    result = await analyzer.ainvoke([
        ("system", SYSTEM_PROMPT),
        (
            "human",
            "Analyze the following job description:\n\n"
            f"{job_description}",
        ),
    ])

    return result
