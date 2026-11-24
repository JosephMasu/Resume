
import asyncio

from resume.agents.application_assistant import prepare_application
from resume.scripts.samples import (
    SAMPLE_CANDIDATE,
    SAMPLE_COVER_LETTER,
    SAMPLE_FIELDS,
    SAMPLE_JOB_ANALYSIS,
    SAMPLE_TAILORED_RESUME,
)


async def main():
    print("Starting Application Assistant Agent test...\n")

    prep = await prepare_application(
        SAMPLE_CANDIDATE,
        SAMPLE_JOB_ANALYSIS,
        SAMPLE_TAILORED_RESUME,
        SAMPLE_COVER_LETTER,
        SAMPLE_FIELDS,
    )

    print("APPLICATION ASSISTANT OUTPUT")
    print("=" * 60)
    print(prep.model_dump_json(indent=2))

    print("\nBASIC VALIDATION")
    print("=" * 60)
    for a in prep.answers:
        flag = "NEEDS INPUT" if a.requires_user_input else f"conf {a.confidence:.1f}"
        print(f"- {a.field_id}: {a.answer!r} [{flag}]")
    print(f"Unanswered: {prep.unanswered_fields}")

    answered = {a.field_id for a in prep.answers}
    expected = {f.field_id for f in SAMPLE_FIELDS}
    assert answered == expected, f"Field ids don't match: {answered ^ expected}"

    by_id = {a.field_id: a for a in prep.answers}
    assert by_id["email"].answer == SAMPLE_CANDIDATE.email, "Wrong email"
    years = by_id["years_python"]
    assert years.requires_user_input or years.answer in ("0-2", "3-5", "5+"), (
        "Select answer is not one of the options"
    )
    # Not in the resume: must not be invented.
    assert by_id["salary"].requires_user_input, "Salary was invented"
    assert by_id["work_auth"].requires_user_input, "Work authorization was invented"

    print("\nApplication Assistant Agent test completed.")


if __name__ == "__main__":
    asyncio.run(main())
