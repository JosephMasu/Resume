"""Offline tests of the human review pauses (fake agents, no API calls)."""

import asyncio
import uuid

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from resume.graph.review import MAX_REVISIONS
from resume.graph.workflow import Agents, build_workflow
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


class Recorder:
    def __init__(self):
        self.calls = []

    def fake(self, name, result):
        async def agent(*args, **kwargs):
            self.calls.append((name, kwargs))
            if name == "tailor" and kwargs.get("feedback"):
                return result.model_copy(update={"professional_summary": "REVISED: " + kwargs["feedback"]})
            if name == "letter" and kwargs.get("feedback"):
                return result.model_copy(update={"closing_paragraph": "REVISED: " + kwargs["feedback"]})
            return result
        return agent

    def agents(self):
        return Agents(
            parse_resume=self.fake("parse", SAMPLE_CANDIDATE),
            analyze_job=self.fake("job", SAMPLE_JOB_ANALYSIS),
            tailor_resume=self.fake("tailor", SAMPLE_TAILORED_RESUME),
            generate_cover_letter=self.fake("letter", SAMPLE_COVER_LETTER),
            prepare_application=self.fake("application", SAMPLE_APPLICATION),
        )


class Session:
    """Drives one paused/resumed run like the CLI or an API would."""

    def __init__(self, fields=SAMPLE_FIELDS):
        self.rec = Recorder()
        self.graph = build_workflow(self.rec.agents(), review=True, checkpointer=InMemorySaver())
        self.config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        self.pause = self._run({"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB,
                                "application_fields": fields})

    def _run(self, payload):
        asyncio.run(self.graph.ainvoke(payload, self.config))
        snap = asyncio.run(self.graph.aget_state(self.config))
        self.state = snap.values
        return snap.interrupts[0].value if snap.interrupts else None

    def reply(self, value):
        self.pause = self._run(Command(resume=value))
        return self.pause


def test_pauses_for_document_review_first():
    s = Session()
    assert s.pause["type"] == "review_documents"
    assert s.pause["round"] == 1 and s.pause["revisions_left"] == MAX_REVISIONS
    assert s.pause["tailored_resume"]["full_name"] == SAMPLE_TAILORED_RESUME.full_name
    assert set(s.pause["validation"]) == {"resume_tailor", "cover_letter"}
    assert "application" not in [c[0] for c in s.rec.calls]  # waits for approval


def test_approve_then_answer_questions():
    s = Session()
    q = s.reply({"action": "approve"})
    assert q["type"] == "answer_questions"
    assert [x["field_id"] for x in q["questions"]] == ["years_python", "salary", "work_auth"]

    done = s.reply({"years_python": "5+", "salary": "4000", "work_auth": "no"})
    assert done is None
    by_id = {a.field_id: a for a in s.state["application"].answers}
    assert by_id["salary"].answer == "4000" and by_id["salary"].source == "user"
    assert by_id["work_auth"].answer is False
    assert s.state["application"].unanswered_fields == []
    assert s.state["passed"] is True  # user-given sensitive answers are allowed


def test_revise_both_runs_agents_with_feedback():
    s = Session()
    again = s.reply({"action": "revise", "resume_feedback": "shorter summary",
                     "letter_feedback": "warmer close"})
    assert again["type"] == "review_documents" and again["round"] == 2
    assert again["tailored_resume"]["professional_summary"] == "REVISED: shorter summary"
    assert again["cover_letter"]["closing_paragraph"] == "REVISED: warmer close"
    revs = [c for c in s.rec.calls if c[1].get("feedback")]
    assert {c[0] for c in revs} == {"tailor", "letter"}
    assert revs[0][1]["previous"] is not None


def test_revise_only_the_letter():
    s = Session()
    s.reply({"action": "revise", "letter_feedback": "mention payments"})
    assert [c[0] for c in s.rec.calls if c[1].get("feedback")] == ["letter"]


def test_revision_limit():
    s = Session()
    for _ in range(MAX_REVISIONS):
        s.reply({"action": "revise", "resume_feedback": "again"})
    assert s.pause["revisions_left"] == 0
    blocked = s.reply({"action": "revise", "resume_feedback": "one more"})
    assert blocked["type"] == "review_documents" and "No revisions left" in blocked["error"]
    assert s.reply({"action": "approve"})["type"] == "answer_questions"


def test_invalid_replies_are_asked_again():
    s = Session()
    bad = s.reply({"action": "revise"})  # no feedback
    assert "feedback" in bad["error"]
    bad = s.reply("maybe")
    assert "approve" in bad["error"]
    q = s.reply("approve")
    assert q["type"] == "answer_questions"

    q = s.reply({"years_python": "10+", "salary": "", "work_auth": "yes"})
    assert set(q["errors"]) == {"years_python", "salary"}
    # only the questions with errors are asked again
    assert [x["field_id"] for x in q["questions"]] == ["years_python", "salary"]
    assert s.reply({"years_python": "3-5", "salary": "3500"}) is None
    by_id = {a.field_id: a for a in s.state["application"].answers}
    assert by_id["work_auth"].answer is True and by_id["years_python"].answer == "3-5"


def test_optional_question_can_be_left_blank():
    s = Session()
    s.reply("approve")
    s.reply({"years_python": "5+", "salary": "1", "work_auth": "y"})
    # why_us was answered by the agent (not pending), so nothing else is asked
    assert s.pause is None and s.state["passed"] is True


def test_cancel_stops_without_application():
    s = Session()
    assert s.reply({"action": "cancel"}) is None
    assert s.state["cancelled"] is True and s.state["passed"] is False
    assert "application" not in [c[0] for c in s.rec.calls]


def test_no_fields_skips_question_pause():
    s = Session(fields=[])
    assert s.reply("approve") is None
    assert s.state["passed"] is True


def test_review_requires_checkpointer():
    with pytest.raises(ValueError):
        build_workflow(review=True)
