
from enum import Enum

from pydantic import Field

from resume.schemas.base import StructuredModel


class ApplicationFieldType(str, Enum):
    TEXT = "text"
    EMAIL = "email"
    PHONE = "phone"
    DATE = "date"
    URL = "url"
    SELECT = "select"
    MULTI_SELECT = "multi_select"
    BOOLEAN = "boolean"
    FILE = "file"
    TEXTAREA = "textarea"
    UNKNOWN = "unknown"


class ApplicationField(StructuredModel):
    field_id: str
    label: str
    field_type: ApplicationFieldType = ApplicationFieldType.UNKNOWN

    required: bool = False
    options: list[str] = Field(default_factory=list)


class ApplicationAnswer(StructuredModel):
    field_id: str

    answer: str | list[str] | bool | None = None

    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    source: str = ""
    requires_user_input: bool = False
    explanation: str = ""


class ApplicationPreparation(StructuredModel):
    company_name: str = ""
    job_title: str = ""

    answers: list[ApplicationAnswer] = Field(
        default_factory=list
    )

    unanswered_fields: list[str] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(
        default_factory=list
    )

    ready_for_review: bool = False
