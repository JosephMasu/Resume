
from typing import Literal

from pydantic import Field

from resume.schemas.base import StructuredModel


RequirementCategory = Literal[
    "education",
    "experience",
    "technical_skill",
    "soft_skill",
    "certification",
    "language",
    "other",
]

RequirementImportance = Literal["required", "preferred", "unspecified"]


class JobRequirement(StructuredModel):
    requirement: str
    category: RequirementCategory = "other"
    importance: RequirementImportance = "unspecified"


class JobAnalysis(StructuredModel):
    job_title: str = ""
    company_name: str = ""
    location: str = ""
    employment_type: str = ""
    seniority_level: str = ""

    job_summary: str = ""
    responsibilities: list[str] = Field(default_factory=list)

    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)

    technical_requirements: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)

    education_requirements: list[str] = Field(default_factory=list)
    experience_requirements: list[str] = Field(default_factory=list)

    keywords: list[str] = Field(default_factory=list)

    requirements: list[JobRequirement] = Field(default_factory=list)
