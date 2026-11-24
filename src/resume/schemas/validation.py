
from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["error", "warning", "info"]


class ValidationIssue(BaseModel):
    severity: Severity
    check: str
    message: str


class ValidationReport(BaseModel):
    """Quality report for one agent's output.

    error   -> factual problem / hallucination / broken output. Fails the run.
    warning -> suspicious, needs a human look.
    info    -> missing information worth knowing about.
    """

    agent: str
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def passed(self) -> bool:
        return not self.errors
