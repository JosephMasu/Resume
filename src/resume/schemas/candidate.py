
from pydantic import Field

from resume.schemas.base import StructuredModel


class Link(StructuredModel):
    label: str  # e.g. "LinkedIn", "GitHub", "Blog"
    url: str


class SkillGroup(StructuredModel):
    category: str  # e.g. "Applied AI and Agents"
    skills: list[str] = Field(default_factory=list)


class WorkExperience(StructuredModel):
    company: str = ""
    position: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class Education(StructuredModel):
    institution: str = ""
    qualification: str = ""
    field_of_study: str = ""
    location: str = ""
    start_date: str = ""
    graduation_date: str = ""
    grade: str = ""


class CandidateProfile(StructuredModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    professional_summary: str = ""
    links: list[Link] = Field(default_factory=list)

    # Every skill, flat. If the resume groups skills under headings,
    # skill_groups keeps those categories as well.
    skills: list[str] = Field(default_factory=list)
    skill_groups: list[SkillGroup] = Field(default_factory=list)
    work_experience: list[WorkExperience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
