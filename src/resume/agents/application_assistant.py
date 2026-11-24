
import json

from langchain_anthropic import ChatAnthropic

from resume.config import settings
from resume.schemas.candidate import CandidateProfile
from resume.schemas.job import JobAnalysis
from resume.schemas.tailored_resume import TailoredResume
from resume.schemas.cover_letter import CoverLetter
from resume.schemas.application import (
    ApplicationField,
    ApplicationPreparation,
)


SYSTEM_PROMPT = """
You are an expert Job Application Assistant Agent.

Your responsibility is to prepare accurate answers to job
application forms using verified candidate information.

You receive:
1. Candidate profile.
2. Job analysis.
3. Tailored resume.
4. Cover letter.
5. Application form fields.

OBJECTIVES:

1. Understand each application form field.
2. Identify what information the field requires.
3. Match fields to verified candidate information.
4. Prepare appropriate answers.
5. Use the tailored resume where relevant.
6. Answer professional questions using candidate evidence.
7. Identify questions that require additional information.
8. Return structured answers for browser extension integration.

FIELD HANDLING:

- Match email fields to candidate email.
- Match phone fields to candidate phone.
- Match name fields to candidate name.
- Match employment fields to verified work experience.
- Match education fields to verified education.
- Match skill questions to verified skills.
- Match experience questions to actual candidate experience.
- Respect available options for select and multi-select fields.
- Do not invent answers for missing information.

APPLICATION QUESTION RULES:

- Answer using the candidate's actual background.
- Keep answers relevant to the target job.
- Use professional language.
- Avoid unsupported claims.
- Do not fabricate years of experience.
- Do not invent salary expectations.
- Do not invent availability dates.
- Do not invent work authorization status.
- Do not invent visa or sponsorship information.
- Do not invent demographic information.
- Do not infer disability, veteran status, ethnicity,
  gender, religion or other sensitive personal information.

MISSING INFORMATION:

If an answer cannot be established from the supplied data:
- Set answer to null.
- Set requires_user_input to true.
- Explain what information is missing.
- Add the field to unanswered_fields.

For legally significant, sensitive or subjective questions,
request candidate confirmation rather than guessing.

CONFIDENCE:

Return a confidence score between 0 and 1.

- 1.0: Directly supported by verified candidate information.
- 0.8: Strongly supported by candidate information.
- 0.5: Partially supported.
- 0.0: No reliable supporting information.

OUTPUT:

- Produce one answer for every supplied field.
- Preserve the original field_id.
- Never invent field identifiers.
- Identify all missing information.
- Set ready_for_review to true only when preparation
  is complete. This does not authorize submission.

Never submit applications or perform external actions.
Your responsibility ends at preparing answers for review.
"""


def create_application_assistant():
    llm = ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
    )

    return llm.with_structured_output(
        ApplicationPreparation,
        method="json_schema",
    )


async def prepare_application(
    candidate: CandidateProfile,
    job: JobAnalysis,
    tailored_resume: TailoredResume,
    cover_letter: CoverLetter,
    fields: list[ApplicationField],
) -> ApplicationPreparation:

    if not fields:
        raise ValueError(
            "Application form must contain at least one field."
        )

    assistant = create_application_assistant()

    result = await assistant.ainvoke([
        ("system", SYSTEM_PROMPT),
        (
            "human",
            f"""
            Prepare answers for the following job application.

            CANDIDATE PROFILE:
            {candidate.model_dump_json(indent=2)}

            JOB ANALYSIS:
            {job.model_dump_json(indent=2)}

            TAILORED RESUME:
            {tailored_resume.model_dump_json(indent=2)}

            COVER LETTER:
            {cover_letter.model_dump_json(indent=2)}

            APPLICATION FIELDS:
            {json.dumps(
                [field.model_dump(mode="json") for field in fields],
                indent=2,
            )}

            Prepare an answer for every application field.
            Do not invent missing information.
            """,
        ),
    ])

    # The model sometimes flags a field as needing input but forgets to list
    # it in unanswered_fields. Derive the list from the answers instead.
    pending = [a.field_id for a in result.answers if a.requires_user_input]
    result.unanswered_fields = pending + [
        f for f in result.unanswered_fields if f not in pending
    ]
    return result
