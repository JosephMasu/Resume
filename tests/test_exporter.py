"""Offline tests for DOCX / PDF export (no API calls)."""

from datetime import date

import docx
import pymupdf
import pytest

from resume.schemas.tailored_resume import TailoredResume
from resume.scripts.samples import SAMPLE_COVER_LETTER, SAMPLE_TAILORED_RESUME
from resume.tools.exporter import export_documents

TODAY = date(2026, 11, 24)


def docx_text(path):
    return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)


def pdf_text(path):
    with pymupdf.open(path) as d:
        return "\n".join(page.get_text() for page in d)


@pytest.fixture
def exported(tmp_path):
    return export_documents(SAMPLE_TAILORED_RESUME, SAMPLE_COVER_LETTER, tmp_path, today=TODAY)


def test_creates_four_files_with_clear_names(exported):
    names = sorted(f.name for f in exported.files)
    assert names == [
        "Masu_Muhindo_Joseph_Cover_Letter_Acme_Fintech_Ltd.docx",
        "Masu_Muhindo_Joseph_Cover_Letter_Acme_Fintech_Ltd.pdf",
        "Masu_Muhindo_Joseph_Resume_Acme_Fintech_Ltd.docx",
        "Masu_Muhindo_Joseph_Resume_Acme_Fintech_Ltd.pdf",
    ]
    assert all(f.stat().st_size > 0 for f in exported.files)
    assert exported.warnings == []


@pytest.mark.parametrize("reader,suffix", [(docx_text, ".docx"), (pdf_text, ".pdf")])
def test_resume_contains_every_fact(exported, reader, suffix):
    path = next(f for f in exported.files if "Resume" in f.name and f.suffix == suffix)
    text = reader(path)
    r = SAMPLE_TAILORED_RESUME
    for value in [r.full_name, r.email, r.phone, r.professional_summary[:40]]:
        assert value in text
    for w in r.work_experience:
        for value in (w.company, w.position, w.start_date, w.end_date, *w.responsibilities):
            assert value in text, value
    assert "Bachelor of Information Technology" in text and "2021" in text
    assert "CERTIFICATIONS" not in text  # empty sections are skipped


def test_resume_is_ats_friendly(exported):
    path = next(f for f in exported.files if f.name.endswith("Resume_Acme_Fintech_Ltd.docx"))
    d = docx.Document(str(path))
    assert not d.tables and not d.inline_shapes
    assert exported.resume_pdf_pages <= 2


@pytest.mark.parametrize("reader,suffix", [(docx_text, ".docx"), (pdf_text, ".pdf")])
def test_cover_letter(exported, reader, suffix):
    path = next(f for f in exported.files if "Cover_Letter" in f.name and f.suffix == suffix)
    text = reader(path)
    for value in ["24 November 2026", "Dear Hiring Manager,", "Acme Fintech Ltd",
                  SAMPLE_COVER_LETTER.opening_paragraph, "Sincerely,", "Masu Muhindo Joseph"]:
        assert value in text, value


def test_draft_and_format_selection(tmp_path):
    result = export_documents(SAMPLE_TAILORED_RESUME, SAMPLE_COVER_LETTER, tmp_path,
                              formats=("pdf",), draft=True, today=TODAY)
    assert all(f.suffix == ".pdf" and f.stem.endswith("_DRAFT") for f in result.files)
    assert any("DRAFT" in w for w in result.warnings)
    with pytest.raises(ValueError):
        export_documents(SAMPLE_TAILORED_RESUME, None, tmp_path, formats=("odt",))


def test_long_resume_warns(tmp_path):
    jobs = [w.model_copy(update={"responsibilities": w.responsibilities * 12})
            for w in SAMPLE_TAILORED_RESUME.work_experience]
    long = TailoredResume(**{**SAMPLE_TAILORED_RESUME.model_dump(), "work_experience": [j.model_dump() for j in jobs]})
    result = export_documents(long, None, tmp_path, formats=("pdf",))
    assert result.resume_pdf_pages > 2
    assert any("pages" in w for w in result.warnings)


def test_no_cover_letter(tmp_path):
    result = export_documents(SAMPLE_TAILORED_RESUME, None, tmp_path, formats=("docx",))
    assert [f.name for f in result.files] == ["Masu_Muhindo_Joseph_Resume.docx"]
