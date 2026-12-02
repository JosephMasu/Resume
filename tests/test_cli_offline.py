"""Offline tests of the interactive `resume run` command (fake agents,
scripted keyboard input, no API calls)."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from test_review_offline import Recorder

from resume import cli
from resume.scripts.samples import SAMPLE_FIELDS, SAMPLE_JOB, SAMPLE_RESUME


@pytest.fixture
def files(tmp_path):
    (tmp_path / "cv.txt").write_text(SAMPLE_RESUME)
    (tmp_path / "job.txt").write_text(SAMPLE_JOB)
    (tmp_path / "fields.json").write_text(json.dumps([f.model_dump(mode="json") for f in SAMPLE_FIELDS]))
    return tmp_path


def run(files, keys, no_review=False, fields=True):
    keys = iter(keys)

    def fake_input(prompt=""):
        try:
            return next(keys)
        except StopIteration:
            raise AssertionError(f"unexpected prompt: {prompt!r}") from None

    cli._input = fake_input
    rec = Recorder()
    args = SimpleNamespace(
        cv=str(files / "cv.txt"), job=str(files / "job.txt"),
        fields=str(files / "fields.json") if fields else None,
        out=str(files / "out"), format="docx,pdf", no_review=no_review,
    )
    try:
        code = asyncio.run(cli._run(args, agents=rec.agents()))
    finally:
        cli._input = input
    return code, rec, files / "out"


def names(out):
    return sorted(p.name for p in out.iterdir())


def test_review_revise_approve_and_answer(files, capsys):
    code, rec, out = run(files, [
        "r", "shorter summary",        # revise the resume once
        "a",                           # approve
        "5+", "4000", "no",            # years_python, salary, work_auth
    ])
    assert code == 0
    assert [c[0] for c in rec.calls].count("tailor") == 2
    assert not [n for n in names(out) if "DRAFT" in n]  # previews cleaned up
    assert "Masu_Muhindo_Joseph_Resume_Acme_Fintech_Ltd.pdf" in names(out)
    app = json.loads((out / "application.json").read_text())
    by_id = {a["field_id"]: a for a in app["answers"]}
    assert by_id["salary"]["answer"] == "4000" and by_id["work_auth"]["answer"] is False
    printed = capsys.readouterr().out
    assert "REVIEW YOUR DOCUMENTS (round 2)" in printed
    assert "REVISED: shorter summary" in printed


def test_bad_answer_is_asked_again(files, capsys):
    code, _, _ = run(files, ["a", "10+", "4000", "yes", "3-5"])
    assert code == 0
    assert "Choose one of: 0-2, 3-5, 5+" in capsys.readouterr().out


def test_cancel_exports_nothing(files):
    code, rec, out = run(files, ["q"])
    assert code == 1
    assert not [n for n in names(out) if n.endswith((".docx", ".pdf"))]
    assert "application" not in [c[0] for c in rec.calls]


def test_unknown_choice_reprompts(files):
    code, _, _ = run(files, ["x", "a"], fields=False)
    assert code == 0


def test_no_review_runs_each_agent_once_without_prompts(files):
    code, rec, out = run(files, [], no_review=True)
    assert code == 0
    assert sorted(c[0] for c in rec.calls) == ["application", "job", "letter", "parse", "tailor"]
    assert "Masu_Muhindo_Joseph_Cover_Letter_Acme_Fintech_Ltd.docx" in names(out)
