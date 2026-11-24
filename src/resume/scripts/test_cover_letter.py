
import asyncio

from resume.agents.cover_letter import generate_cover_letter
from resume.scripts.samples import SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS


async def main():
    print("Starting Cover Letter Agent test...\n")

    letter = await generate_cover_letter(SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS)

    print("COVER LETTER")
    print("=" * 60)
    print(letter.full_text)

    print("\nBASIC VALIDATION")
    print("=" * 60)
    print(f"Body paragraphs: {len(letter.body_paragraphs)}")
    print(f"Word count: {len(letter.full_text.split())}")
    print(f"Evidence used: {letter.evidence_used}")
    print(f"Information gaps: {letter.information_gaps}")

    assert letter.full_text, "Cover letter is empty"
    assert letter.opening_paragraph, "No opening paragraph"
    assert letter.closing_paragraph, "No closing paragraph"
    assert letter.evidence_used, "No evidence listed"
    assert letter.recipient_name == "", (
        f"Recipient name was invented: {letter.recipient_name!r}"
    )

    print("\nCover Letter Agent test completed.")


if __name__ == "__main__":
    asyncio.run(main())
