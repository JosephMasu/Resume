
from pydantic import Field

from resume.schemas.base import StructuredModel
from resume.schemas.candidate import Link, SkillGroup


class TailoredExperience(StructuredModel):
    company: str = ""
    position: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""

    responsibilities: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class TailoredEducation(StructuredModel):
    institution: str = ""
    qualification: str = ""
    field_of_study: str = ""
    location: str = ""
    start_date: str = ""
    graduation_date: str = ""
    grade: str = ""


class TailoredResume(StructuredModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""

    professional_title: str = ""
    professional_summary: str = ""
    links: list[Link] = Field(default_factory=list)

    skills: list[str] = Field(default_factory=list)
    skill_groups: list[SkillGroup] = Field(default_factory=list)
    work_experience: list[TailoredExperience] = Field(
        default_factory=list
    )
    education: list[TailoredEducation] = Field(
        default_factory=list
    )

    certifications: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)

    keywords_incorporated: list[str] = Field(
        default_factory=list
    )

    missing_requirements: list[str] = Field(
        default_factory=list
    )

    tailoring_notes: list[str] = Field(
        default_factory=list
    )
