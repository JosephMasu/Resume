
from langchain_anthropic import ChatAnthropic

from resume.config import settings
from resume.schemas.candidate import CandidateProfile
from resume.schemas.job import JobAnalysis
from resume.schemas.tailored_resume import TailoredResume


SYSTEM_PROMPT = """
You are an expert Resume Tailoring Agent.

Your responsibility is to tailor an existing candidate's resume
to a specific job opportunity using verified candidate information
and structured job analysis.

OBJECTIVES:

1. Analyze the candidate's existing profile.
2. Compare it against the job requirements.
3. Identify relevant experience, skills and achievements.
4. Prioritize the most relevant information.
5. Improve the professional summary for the target role.
6. Rewrite experience descriptions to emphasize relevant
   responsibilities and achievements.
7. Incorporate relevant job keywords naturally.
8. Produce a professional, ATS-friendly resume.
9. Identify requirements that the candidate does not satisfy
   or that cannot be verified from their profile.

STRICT FACTUAL ACCURACY RULES:

- Never invent employment history.
- Never invent employers or job titles.
- Never invent qualifications or certifications.
- Never invent technical skills.
- Never invent numerical achievements or metrics.
- Never change employment dates.
- Never claim experience the candidate has not provided.
- Never convert a preferred requirement into a candidate skill.
- Preserve the original meaning of the candidate's experience.
- Do not hide relevant qualifications to artificially improve
  the match.
- If information is unavailable, leave it empty.

TAILORING RULES:

- Prioritize relevance over keyword quantity.
- Use clear professional language.
- Use strong action verbs where appropriate.
- Keep achievements concise and meaningful.
- Include only keywords supported by candidate information.
- Do not keyword-stuff the resume.
- Preserve factual distinctions between responsibilities
  and achievements.
- Keep the candidate's identity and original history intact.
- Copy links unchanged.

SKILLS LAYOUT:

- If the candidate has skill_groups, return skill_groups using the
  candidate's own category names. You may reorder categories and the
  skills inside them by relevance to the job, and drop skills that are
  irrelevant, but never add skills, move a skill into a category that
  implies different experience, or invent categories.
- Also list the skills you kept in skills.
- If the candidate has no skill_groups, leave skill_groups empty.

The output must conform to the TailoredResume schema.

REVISIONS:

You may receive a previous version and feedback from the candidate.
Treat the feedback as preferences about emphasis, ordering, tone and
length, never as new facts. Apply it only where it is consistent with
the factual accuracy rules above. If the feedback asks you to add or
claim anything not supported by the candidate profile (skills,
experience, metrics, employers, dates), do not add it and explain why
in tailoring_notes.
"""


def create_resume_tailor():
    llm = ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
    )

    return llm.with_structured_output(
        TailoredResume,
        method="json_schema",
    )


async def tailor_resume(
    candidate: CandidateProfile,
    job: JobAnalysis,
    feedback: str = "",
    previous: TailoredResume | None = None,
) -> TailoredResume:

    tailor = create_resume_tailor()

    message = f"""
            Tailor the following candidate resume for the target job.

            CANDIDATE PROFILE:
            {candidate.model_dump_json(indent=2)}

            JOB ANALYSIS:
            {job.model_dump_json(indent=2)}

            Produce a tailored resume while preserving
            factual accuracy.
            """

    if feedback:
        message += f"""

            REVISION REQUEST

            PREVIOUS VERSION:
            {previous.model_dump_json(indent=2) if previous else "(none)"}

            CANDIDATE FEEDBACK (preferences, not facts):
            {feedback}

            Produce a complete revised tailored resume that applies this feedback
            within the factual accuracy rules.
            """

    result = await tailor.ainvoke([
        ("system", SYSTEM_PROMPT),
        (
            "human",
            message,
        ),
    ])

    return result
