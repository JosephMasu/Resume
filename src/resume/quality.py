"""Deterministic quality checks for every agent's output.

No API calls: each validator compares an agent's structured output with
its source material (resume text, job description, upstream outputs) and
reports hallucinations, factual changes, missing information and broken
structured output.
"""

import re

from pydantic import BaseModel

from resume.schemas.application import (
    ApplicationField,
    ApplicationFieldType,
    ApplicationPreparation,
)
from resume.schemas.candidate import CandidateProfile
from resume.schemas.cover_letter import CoverLetter
from resume.schemas.job import JobAnalysis
from resume.schemas.tailored_resume import TailoredResume
from resume.schemas.validation import (
    Severity,
    ValidationIssue,
    ValidationReport,
)

# Application questions the agent must never answer on its own.
SENSITIVE_LABEL = re.compile(
    r"salary|compensation|pay expectation|expected pay|authori[sz]|visa|"
    r"sponsor|gender|\bsex\b|race|ethnic|disab|veteran|religio|criminal|"
    r"notice period|start date|availab",
    re.IGNORECASE,
)
NUMBER = re.compile(r"\d+(?:\.\d+)?")
MAX_COVER_LETTER_WORDS = 500


# ---------------------------------------------------------------- helpers

def _norm(text: str) -> str:
    """Lowercase, keep word chars and + # . (C++, C#, Next.js), pad with spaces."""
    text = re.sub(r"[^a-z0-9+#.]+", " ", (text or "").lower())
    text = re.sub(r"\.(?=\s|$)", " ", text)  # drop sentence-ending dots
    return " " + re.sub(r"\s+", " ", text).strip() + " "


def _contains(haystack_norm: str, term: str) -> bool:
    term_norm = _norm(term).strip()
    return not term_norm or f" {term_norm} " in haystack_norm


def _stem(token: str) -> str:
    for suffix, min_len in (("ing", 6), ("ed", 5), ("s", 4)):
        if token.endswith(suffix) and len(token) >= min_len and not token.endswith("ss"):
            return token[: -len(suffix)]
    return token


def _tokens(text_norm: str) -> set[str]:
    return {_stem(t) for t in text_norm.split()}


def _mentions(haystack_norm: str, term: str) -> bool:
    """Looser than _contains: exact phrase, OR every word of the term appears
    somewhere (ignoring order and plural/-ed/-ing endings).
    "code review" matches "Reviewed code"; "payments" matches "payment"."""
    if _contains(haystack_norm, term):
        return True
    words = _tokens(_norm(term))
    return bool(words) and words <= _tokens(haystack_norm)


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text or "")


def _numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text or ""))


def _text_of(*models: BaseModel | str) -> str:
    return " ".join(
        m if isinstance(m, str) else m.model_dump_json() for m in models
    )


class _Report:
    def __init__(self, agent: str):
        self.report = ValidationReport(agent=agent)

    def add(self, severity: Severity, check: str, message: str) -> None:
        self.report.issues.append(
            ValidationIssue(severity=severity, check=check, message=message)
        )

    def error(self, check: str, message: str) -> None:
        self.add("error", check, message)

    def warning(self, check: str, message: str) -> None:
        self.add("warning", check, message)

    def info(self, check: str, message: str) -> None:
        self.add("info", check, message)


# ---------------------------------------------------------- 1. resume parser

def validate_candidate(
    candidate: CandidateProfile, resume_text: str
) -> ValidationReport:
    r = _Report("resume_parser")
    src = _norm(resume_text)

    # Identity must be copied verbatim from the resume.
    for name, value in [
        ("full_name", candidate.full_name),
        ("email", candidate.email),
        ("location", candidate.location),
    ]:
        if value and not _contains(src, value):
            r.error("hallucination", f"{name} {value!r} is not in the resume")
    if candidate.phone and _digits(candidate.phone) not in _digits(resume_text):
        r.error("hallucination", f"phone {candidate.phone!r} is not in the resume")

    # Short factual terms must appear in the resume.
    for group, terms in [
        ("skill", candidate.skills),
        ("certification", candidate.certifications),
        ("language", candidate.languages),
    ]:
        for term in terms:
            if not _mentions(src, term):
                r.error("hallucination", f"{group} {term!r} is not in the resume")

    for group in candidate.skill_groups:
        for term in group.skills:
            if not _mentions(src, term):
                r.error("hallucination", f"skill {term!r} ({group.category}) is not in the resume")
    for link in candidate.links:
        if link.url not in resume_text:
            r.error("hallucination", f"link {link.url!r} is not in the resume")

    for job in candidate.work_experience:
        label = f"{job.position or '?'} @ {job.company or '?'}"
        for name, value in [
            ("company", job.company),
            ("position", job.position),
            ("start_date", job.start_date),
            ("end_date", job.end_date),
        ]:
            if value and not _contains(src, value):
                r.error("hallucination", f"{label}: {name} {value!r} is not in the resume")
        for tech in job.technologies:
            if not _mentions(src, tech):
                r.error("hallucination", f"{label}: technology {tech!r} is not in the resume")
        if not job.company or not job.position:
            r.warning("missing_info", f"Work entry missing company or position: {label}")

    for edu in candidate.education:
        for name, value in [
            ("institution", edu.institution),
            ("qualification", edu.qualification),
            ("graduation_date", edu.graduation_date),
        ]:
            if value and not _contains(src, value):
                r.error("hallucination", f"education {name} {value!r} is not in the resume")
        if edu.grade and not _contains(src, edu.grade):
            r.warning("hallucination", f"education grade {edu.grade!r} not found verbatim")

    for name, value in [
        ("full_name", candidate.full_name),
        ("email", candidate.email),
        ("phone", candidate.phone),
        ("skills", candidate.skills),
        ("work_experience", candidate.work_experience),
        ("education", candidate.education),
    ]:
        if not value:
            r.info("missing_info", f"No {name} found in the resume")
    return r.report


# ----------------------------------------------------------- 2. job analyzer

def validate_job(job: JobAnalysis, job_description: str) -> ValidationReport:
    r = _Report("job_analyzer")
    src = _norm(job_description)

    for name, value in [("job_title", job.job_title), ("company_name", job.company_name)]:
        if value and not _contains(src, value):
            r.error("hallucination", f"{name} {value!r} is not in the job description")

    for group, terms in [
        ("required skill", job.required_skills),
        ("preferred skill", job.preferred_skills),
    ]:
        for term in terms:
            if not _mentions(src, term):
                r.warning("hallucination", f"{group} {term!r} not found in the job description")

    both = {s.lower() for s in job.required_skills} & {s.lower() for s in job.preferred_skills}
    if both:
        r.error("consistency", f"Skills listed as both required and preferred: {sorted(both)}")

    if not job.job_title:
        r.warning("missing_info", "No job title extracted")
    if not job.required_skills:
        r.warning("missing_info", "No required skills extracted")
    if not job.requirements:
        r.info("missing_info", "No structured requirements extracted")
    return r.report


# ---------------------------------------------------------- 3. resume tailor

def validate_tailored_resume(
    tailored: TailoredResume, candidate: CandidateProfile, job: JobAnalysis
) -> ValidationReport:
    r = _Report("resume_tailor")
    cand_src = _norm(_text_of(candidate))
    owned = {
        t.lower()
        for t in candidate.skills + candidate.languages + candidate.certifications
        + [t for w in candidate.work_experience for t in w.technologies]
    }

    # Identity must not change.
    for name in ("full_name", "email", "phone", "location"):
        before, after = getattr(candidate, name), getattr(tailored, name)
        if (after or "").strip().lower() != (before or "").strip().lower():
            r.error("factual_change", f"{name} changed: {before!r} -> {after!r}")

    # Employers, titles and dates must be the candidate's own.
    def key(w):
        return tuple((getattr(w, f) or "").strip().lower()
                     for f in ("company", "position", "start_date", "end_date"))

    original = {key(w) for w in candidate.work_experience}
    tailored_keys = {key(w) for w in tailored.work_experience}
    for k in tailored_keys - original:
        r.error("hallucination", f"Work entry not in candidate profile (company/title/dates changed?): {k}")
    for k in original - tailored_keys:
        r.warning("missing_info", f"Candidate job dropped from tailored resume: {k}")

    for edu in tailored.education:
        for name in ("institution", "qualification", "graduation_date"):
            value = getattr(edu, name)
            if value and not _contains(cand_src, value):
                r.error("hallucination", f"education {name} {value!r} is not in candidate profile")

    if {link.url for link in tailored.links} - {link.url for link in candidate.links}:
        r.error("hallucination", "Tailored resume contains links not in the candidate profile")
    if candidate.links and not tailored.links:
        r.warning("missing_info", "Candidate links were dropped from the tailored resume")

    # No invented skills / certifications (flat list and grouped).
    grouped = [s for g in tailored.skill_groups for s in g.skills]
    for skill in dict.fromkeys(tailored.skills + grouped):
        if skill.lower() not in owned and not _mentions(cand_src, skill):
            r.error("hallucination", f"Skill {skill!r} is not supported by the candidate profile")
    for cert in tailored.certifications:
        if cert.lower() not in {c.lower() for c in candidate.certifications}:
            r.error("hallucination", f"Certification {cert!r} is not in the candidate profile")
    for kw in tailored.keywords_incorporated:
        if kw.lower() not in owned and not _mentions(cand_src, kw):
            r.warning("hallucination", f"Keyword {kw!r} claimed but not supported by the candidate profile")

    # No invented metrics: every number must come from the candidate profile.
    allowed = _numbers(_text_of(candidate))
    written = _text_of(
        tailored.professional_summary,
        *[" ".join(w.responsibilities + w.achievements) for w in tailored.work_experience],
    )
    for n in sorted(_numbers(written) - allowed):
        r.error("hallucination", f"Number {n!r} appears in the tailored resume but not in the candidate profile")

    if not tailored.professional_summary:
        r.warning("missing_info", "No professional summary")
    if job.required_skills and not tailored.missing_requirements:
        lacking = [s for s in job.required_skills if s.lower() not in owned and not _mentions(cand_src, s)]
        if lacking:
            r.warning("missing_info", f"Candidate lacks {lacking} but missing_requirements is empty")
    return r.report


# ----------------------------------------------------------- 4. cover letter

def validate_cover_letter(
    letter: CoverLetter,
    candidate: CandidateProfile,
    job: JobAnalysis,
    job_description: str = "",
) -> ValidationReport:
    r = _Report("cover_letter")
    cand_src = _norm(_text_of(candidate))
    letter_src = _norm(letter.full_text)

    for name in ("full_text", "opening_paragraph", "closing_paragraph"):
        if not getattr(letter, name).strip():
            r.error("structure", f"{name} is empty")
    if letter.opening_paragraph and not _mentions(letter_src, letter.opening_paragraph):
        r.warning("structure", "full_text does not contain the opening paragraph")

    if letter.recipient_name and not _contains(_norm(job_description), letter.recipient_name):
        r.error("hallucination", f"Recipient {letter.recipient_name!r} is not in the job description")

    # Job skills the candidate lacks should not be claimed.
    for skill in job.required_skills + job.preferred_skills:
        if not _mentions(cand_src, skill) and _contains(letter_src, skill):
            r.warning("hallucination", f"Letter mentions {skill!r}, which the candidate profile does not show - check it isn't claimed")

    allowed = _numbers(_text_of(candidate, job, job_description))
    for n in sorted(_numbers(letter.full_text) - allowed):
        r.error("hallucination", f"Number {n!r} in the letter is not in the candidate profile or job")

    words = len(letter.full_text.split())
    if words > MAX_COVER_LETTER_WORDS:
        r.warning("length", f"Letter is {words} words (max {MAX_COVER_LETTER_WORDS})")
    if not letter.evidence_used:
        r.warning("missing_info", "evidence_used is empty")
    for gap in letter.information_gaps:
        r.info("missing_info", gap)
    return r.report


# -------------------------------------------------- 5. application assistant

def validate_application(
    prep: ApplicationPreparation,
    fields: list[ApplicationField],
    candidate: CandidateProfile,
) -> ValidationReport:
    r = _Report("application_assistant")
    by_field = {f.field_id: f for f in fields}
    ids = [a.field_id for a in prep.answers]

    for fid in set(by_field) - set(ids):
        r.error("structure", f"No answer for field {fid!r}")
    for fid in set(ids) - set(by_field):
        r.error("structure", f"Answer for unknown (invented) field {fid!r}")
    for fid in {i for i in ids if ids.count(i) > 1}:
        r.error("structure", f"Field {fid!r} answered more than once")

    for a in prep.answers:
        field = by_field.get(a.field_id)
        if field is None:
            continue
        ans = a.answer
        label = f"{field.field_id} ({field.label})"

        from_user = a.source == "user"  # answered by the candidate in review
        if SENSITIVE_LABEL.search(field.label) and not from_user:
            if ans not in (None, "", []):
                r.error("hallucination", f"{label}: sensitive answer {ans!r} given without candidate data")
            if not a.requires_user_input:
                r.error("consistency", f"{label}: sensitive field must require user input")

        if ans is not None:
            t = field.field_type
            if t == ApplicationFieldType.SELECT and field.options and ans not in field.options:
                r.error("structure", f"{label}: {ans!r} is not one of {field.options}")
            if t == ApplicationFieldType.MULTI_SELECT:
                if not isinstance(ans, list) or not set(ans) <= set(field.options):
                    r.error("structure", f"{label}: {ans!r} is not a subset of {field.options}")
            if t == ApplicationFieldType.BOOLEAN and not isinstance(ans, bool):
                r.error("structure", f"{label}: expected true/false, got {ans!r}")
            if t == ApplicationFieldType.EMAIL and not from_user and str(ans).lower() != (candidate.email or "").lower():
                r.error("factual_change", f"{label}: {ans!r} is not the candidate's email")
            if t == ApplicationFieldType.PHONE and not from_user and _digits(str(ans)) != _digits(candidate.phone):
                r.error("factual_change", f"{label}: {ans!r} is not the candidate's phone")
            if field.field_id in ("name", "full_name") or field.label.lower() in ("name", "full name"):
                if str(ans).lower() != (candidate.full_name or "").lower():
                    r.error("factual_change", f"{label}: {ans!r} is not the candidate's name")

        if a.requires_user_input and a.field_id not in prep.unanswered_fields:
            r.warning("consistency", f"{label}: requires input but missing from unanswered_fields")
        if ans is None and not a.requires_user_input and field.required:
            r.warning("consistency", f"{label}: required field left empty without asking the user")

    pending = [a.field_id for a in prep.answers if a.requires_user_input]
    if pending:
        r.info("missing_info", f"Candidate must answer: {pending}")
    return r.report


# ----------------------------------------------------------------- printing

def format_reports(reports: dict[str, ValidationReport]) -> str:
    lines = []
    for name, rep in reports.items():
        status = "PASS" if rep.passed else "FAIL"
        lines.append(
            f"[{status}] {name}: {len(rep.errors)} errors, {len(rep.warnings)} warnings"
        )
        for i in rep.issues:
            lines.append(f"    {i.severity.upper():7} {i.check}: {i.message}")
    return "\n".join(lines)
