"""Shared workflow state.

Every node reads what it needs from WorkflowState and returns only the keys
it produces; LangGraph merges those updates into the state.

| Node                  | Receives                                         | Returns                    |
|-----------------------|--------------------------------------------------|----------------------------|
| parse_resume          | resume_text                                      | candidate                  |
| analyze_job           | job_description                                  | job                        |
| tailor_resume         | candidate, job                                   | tailored_resume            |
| write_cover_letter    | candidate, job, job_description                  | cover_letter               |
| prepare_application   | candidate, job, tailored_resume, cover_letter,   | application                |
|                       | application_fields                               |                            |
| quality_gate          | validation                                       | passed                     |

Every agent node also returns {"validation": {<agent>: ValidationReport}}.
Because parse_resume/analyze_job (and tailor_resume/write_cover_letter) run
in parallel and write `validation` in the same step, that key uses a merge
reducer instead of being overwritten.
"""

from typing import Annotated, TypedDict

from resume.schemas.application import ApplicationField, ApplicationPreparation
from resume.schemas.candidate import CandidateProfile
from resume.schemas.cover_letter import CoverLetter
from resume.schemas.job import JobAnalysis
from resume.schemas.tailored_resume import TailoredResume
from resume.schemas.validation import ValidationReport


def merge_reports(
    left: dict[str, ValidationReport] | None,
    right: dict[str, ValidationReport] | None,
) -> dict[str, ValidationReport]:
    return {**(left or {}), **(right or {})}


class WorkflowInput(TypedDict, total=False):
    resume_text: str
    job_description: str
    application_fields: list[ApplicationField]


class WorkflowState(WorkflowInput, total=False):
    # agent outputs
    candidate: CandidateProfile
    job: JobAnalysis
    tailored_resume: TailoredResume
    cover_letter: CoverLetter
    application: ApplicationPreparation

    # quality
    validation: Annotated[dict[str, ValidationReport], merge_reports]
    passed: bool
