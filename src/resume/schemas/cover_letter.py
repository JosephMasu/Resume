
from pydantic import Field

from resume.schemas.base import StructuredModel


class CoverLetter(StructuredModel):
    recipient_name: str = ""
    company_name: str = ""
    job_title: str = ""

    subject: str = ""
    salutation: str = ""

    opening_paragraph: str
    body_paragraphs: list[str] = Field(default_factory=list)
    closing_paragraph: str

    sign_off: str = ""
    full_text: str

    evidence_used: list[str] = Field(default_factory=list)
    information_gaps: list[str] = Field(default_factory=list)
