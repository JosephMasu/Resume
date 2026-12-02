
from langchain_anthropic import ChatAnthropic

from resume.config import settings
from resume.schemas.candidate import CandidateProfile
from resume.schemas.job import JobAnalysis
from resume.schemas.cover_letter import CoverLetter


SYSTEM_PROMPT = """
You are an expert Cover Letter Writing Agent.

Your responsibility is to create personalized, professional
cover letters for candidates applying to specific job opportunities.

You receive:
1. A structured candidate profile.
2. A structured analysis of the target job.

OBJECTIVES:

1. Understand the candidate's professional background.
2. Identify the most relevant experience and achievements.
3. Understand the employer's requirements.
4. Connect candidate capabilities to the role.
5. Explain the candidate's potential contribution.
6. Produce a compelling and personalized cover letter.

WRITING GUIDELINES:

- Use professional, natural and confident language.
- Avoid generic introductions and unnecessary clichés.
- Make the opening paragraph engaging.
- Demonstrate relevance through concrete experience.
- Highlight the most important qualifications.
- Connect achievements to the responsibilities of the role.
- Keep the letter concise and focused.
- Maintain a coherent narrative.
- Use a professional closing.

FACTUAL ACCURACY:

- Never invent professional experience.
- Never invent achievements or performance metrics.
- Never invent academic qualifications.
- Never invent certifications.
- Never claim the candidate has skills absent from their profile.
- Never invent personal motivations or company knowledge.
- Do not pretend the candidate has researched the employer.
- Do not invent the recipient's name.
- If motivation is not provided, focus on demonstrated
  professional alignment with the opportunity.

OUTPUT:

- Produce a complete cover letter.
- Include evidence_used showing which candidate facts
  support the letter.
- Include information_gaps where relevant.
- Ensure full_text contains the complete letter.
- Return structured output matching the CoverLetter schema.

REVISIONS:

You may receive a previous version and feedback from the candidate.
Treat the feedback as preferences about emphasis, ordering, tone and
length, never as new facts. Apply it only where it is consistent with
the factual accuracy rules above. If the feedback asks you to add or
claim anything not supported by the candidate profile (skills,
experience, metrics, employers, dates), do not add it and explain why
in information_gaps.
"""


def create_cover_letter_agent():
    llm = ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
    )

    return llm.with_structured_output(
        CoverLetter,
        method="json_schema",
    )


async def generate_cover_letter(
    candidate: CandidateProfile,
    job: JobAnalysis,
    feedback: str = "",
    previous: CoverLetter | None = None,
) -> CoverLetter:

    agent = create_cover_letter_agent()

    message = f"""
            Generate a personalized cover letter for this candidate.

            CANDIDATE PROFILE:
            {candidate.model_dump_json(indent=2)}

            JOB ANALYSIS:
            {job.model_dump_json(indent=2)}

            Write a professional cover letter based exclusively
            on the information provided.
            """

    if feedback:
        message += f"""

            REVISION REQUEST

            PREVIOUS VERSION:
            {previous.model_dump_json(indent=2) if previous else "(none)"}

            CANDIDATE FEEDBACK (preferences, not facts):
            {feedback}

            Produce a complete revised cover letter that applies this feedback
            within the factual accuracy rules.
            """

    result = await agent.ainvoke([
        ("system", SYSTEM_PROMPT),
        (
            "human",
            message,
        ),
    ])

    return result
