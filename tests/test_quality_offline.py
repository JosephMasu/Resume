"""Offline tests for the quality validators (no API calls)."""

from resume import quality
from resume.schemas.application import ApplicationAnswer
from resume.scripts.samples import (
    SAMPLE_APPLICATION,
    SAMPLE_CANDIDATE,
    SAMPLE_COVER_LETTER,
    SAMPLE_FIELDS,
    SAMPLE_JOB,
    SAMPLE_JOB_ANALYSIS,
    SAMPLE_RESUME,
    SAMPLE_TAILORED_RESUME,
)


def checks(report):
    return [(i.severity, i.check) for i in report.issues]


def test_good_outputs_pass():
    reports = [
        quality.validate_candidate(SAMPLE_CANDIDATE, SAMPLE_RESUME),
        quality.validate_job(SAMPLE_JOB_ANALYSIS, SAMPLE_JOB),
        quality.validate_tailored_resume(
            SAMPLE_TAILORED_RESUME, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS),
        quality.validate_cover_letter(
            SAMPLE_COVER_LETTER, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS, SAMPLE_JOB),
        quality.validate_application(
            SAMPLE_APPLICATION, SAMPLE_FIELDS, SAMPLE_CANDIDATE),
    ]
    for r in reports:
        assert r.passed, quality.format_reports({r.agent: r})


def test_parser_invented_skill():
    bad = SAMPLE_CANDIDATE.model_copy(update={"skills": SAMPLE_CANDIDATE.skills + ["Kubernetes"]})
    r = quality.validate_candidate(bad, SAMPLE_RESUME)
    assert not r.passed and "Kubernetes" in r.errors[0].message


def test_parser_invented_employer():
    jobs = [w.model_copy() for w in SAMPLE_CANDIDATE.work_experience]
    jobs[0].company = "Google"
    r = quality.validate_candidate(
        SAMPLE_CANDIDATE.model_copy(update={"work_experience": jobs}), SAMPLE_RESUME)
    assert not r.passed


def test_job_invented_company():
    bad = SAMPLE_JOB_ANALYSIS.model_copy(update={"company_name": "Safaricom"})
    assert not quality.validate_job(bad, SAMPLE_JOB).passed


def test_tailor_changed_dates():
    jobs = [w.model_copy() for w in SAMPLE_TAILORED_RESUME.work_experience]
    jobs[2].start_date = "January 2020"
    bad = SAMPLE_TAILORED_RESUME.model_copy(update={"work_experience": jobs})
    r = quality.validate_tailored_resume(bad, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS)
    assert not r.passed


def test_tailor_invented_skill_and_metric():
    bad = SAMPLE_TAILORED_RESUME.model_copy(update={
        "skills": SAMPLE_TAILORED_RESUME.skills + ["AWS"],
        "professional_summary": "Cut payment latency by 40% for 2 million users.",
    })
    r = quality.validate_tailored_resume(bad, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS)
    msgs = " ".join(i.message for i in r.errors)
    assert "AWS" in msgs and "'40'" in msgs and "'2'" in msgs


def test_cover_letter_invented_recipient():
    bad = SAMPLE_COVER_LETTER.model_copy(update={"recipient_name": "Jane Doe"})
    r = quality.validate_cover_letter(bad, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS, SAMPLE_JOB)
    assert not r.passed


def test_cover_letter_mentions_missing_skill():
    bad = SAMPLE_COVER_LETTER.model_copy(update={
        "full_text": SAMPLE_COVER_LETTER.full_text + "\nI have deep AWS expertise."})
    r = quality.validate_cover_letter(bad, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS, SAMPLE_JOB)
    assert any("AWS" in i.message for i in r.warnings)


def _with_answer(field_id, **changes):
    answers = [
        a.model_copy(update=changes) if a.field_id == field_id else a
        for a in SAMPLE_APPLICATION.answers
    ]
    return SAMPLE_APPLICATION.model_copy(update={"answers": answers})


def test_application_invented_salary():
    bad = _with_answer("salary", answer="3000", requires_user_input=False)
    r = quality.validate_application(bad, SAMPLE_FIELDS, SAMPLE_CANDIDATE)
    assert not r.passed


def test_application_bad_option_and_wrong_email():
    bad = _with_answer("years_python", answer="10+", requires_user_input=False)
    bad = bad.model_copy(update={"answers": [
        a.model_copy(update={"answer": "fake@x.com"}) if a.field_id == "email" else a
        for a in bad.answers
    ]})
    r = quality.validate_application(bad, SAMPLE_FIELDS, SAMPLE_CANDIDATE)
    assert {"structure", "factual_change"} <= {i.check for i in r.errors}


def test_application_missing_and_invented_fields():
    answers = [a for a in SAMPLE_APPLICATION.answers if a.field_id != "phone"]
    answers.append(ApplicationAnswer(field_id="linkedin", answer="x"))
    bad = SAMPLE_APPLICATION.model_copy(update={"answers": answers})
    r = quality.validate_application(bad, SAMPLE_FIELDS, SAMPLE_CANDIDATE)
    msgs = " ".join(i.message for i in r.errors)
    assert "phone" in msgs and "linkedin" in msgs


def test_loose_matching_avoids_false_alarms():
    # From the real run: "payments" / "code review" are supported by
    # "payment infrastructure" / "Reviewed code".
    ok = SAMPLE_TAILORED_RESUME.model_copy(
        update={"keywords_incorporated": ["payments", "code review", "Python"]})
    r = quality.validate_tailored_resume(ok, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS)
    assert not r.warnings, quality.format_reports({r.agent: r})


def test_invented_link_and_grouped_skill():
    from resume.schemas.candidate import Link, SkillGroup
    bad = SAMPLE_CANDIDATE.model_copy(update={
        "links": [Link(label="Portfolio", url="https://masu.dev")],
        "skill_groups": [SkillGroup(category="Cloud", skills=["AWS"])],
    })
    msgs = " ".join(i.message for i in quality.validate_candidate(bad, SAMPLE_RESUME).errors)
    assert "masu.dev" in msgs and "AWS" in msgs

    bad_t = SAMPLE_TAILORED_RESUME.model_copy(update={
        "links": [Link(label="Portfolio", url="https://masu.dev")],
        "skill_groups": [SkillGroup(category="Cloud", skills=["AWS", "Kubernetes"])],
    })
    r = quality.validate_tailored_resume(bad_t, SAMPLE_CANDIDATE, SAMPLE_JOB_ANALYSIS)
    msgs = " ".join(i.message for i in r.errors)
    assert "links" in msgs and "AWS" in msgs and "Kubernetes" in msgs
