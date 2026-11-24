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


def test_matches_cv_layout(exported):
    pdf = next(f for f in exported.files if f.name.endswith("Resume_Acme_Fintech_Ltd.pdf"))
    with pymupdf.open(pdf) as d:
        assert d[0].rect.width == 612 and d[0].rect.height == 792  # US Letter
        fonts = {f[3] for f in d[0].get_fonts()}
        assert any("Nimbus Roman" in f for f in fonts)  # Times
        uris = [link["uri"] for link in d[0].get_links()]
    assert uris == ["https://github.com/example-candidate"]
    text = pdf_text(pdf)
    assert "Applied AI: LangChain" in text  # grouped skills
    assert "Software Engineer & Co-Founder | Shwary | Remote | September 2025 – Present" in text
    assert text.index("SUMMARY") < text.index("TECHNICAL SKILLS") < text.index("EXPERIENCE") < text.index("EDUCATION")

    docx_path = pdf.with_suffix(".docx")
    d = docx.Document(str(docx_path))
    targets = [r.target_ref for r in d.part.rels.values() if r.is_external]
    assert targets == ["https://github.com/example-candidate"]
    assert d.styles["Normal"].font.name == "Times New Roman"


def test_flat_skills_fallback(tmp_path):
    flat = SAMPLE_TAILORED_RESUME.model_copy(update={"skill_groups": []})
    result = export_documents(flat, None, tmp_path, formats=("pdf",))
    assert "Python, Java, JavaScript" in pdf_text(result.files[0])


def test_letter_signature_not_all_caps(exported):
    pdf = next(f for f in exported.files if "Cover_Letter" in f.name and f.suffix == ".pdf")
    assert "Sincerely,\nMasu Muhindo Joseph" in pdf_text(pdf)


def test_letter_matches_cv_style(exported):
    cv = next(f for f in exported.files if f.name.endswith("Resume_Acme_Fintech_Ltd.pdf"))
    letter = next(f for f in exported.files if f.name.endswith("Cover_Letter_Acme_Fintech_Ltd.pdf"))

    def styles(path):
        with pymupdf.open(path) as d:
            return {(s["font"], round(s["size"], 1), s["color"])
                    for b in d[0].get_text("dict")["blocks"]
                    for line in b.get("lines", []) for s in line["spans"] if s["text"].strip()}

    assert styles(letter) <= styles(cv)  # same fonts, sizes and colors as the CV
    assert "APPLICATION FOR SENIOR AI ENGINEER" in pdf_text(letter)
    with pymupdf.open(letter) as d:
        assert d[0].get_drawings(), "subject heading should have a rule like CV headings"
    assert "APPLICATION FOR SENIOR AI ENGINEER" in docx_text(letter.with_suffix(".docx"))


def test_uses_each_users_own_details(tmp_path):
    """The platform serves many users: nothing from the sample candidate
    (or the project author) may leak into another user's documents."""
    from resume.schemas.candidate import Link

    other = SAMPLE_TAILORED_RESUME.model_copy(update={
        "full_name": "Amina Okello",
        "email": "amina@example.org",
        "phone": "+254 711 111111",
        "location": "Nairobi, Kenya",
        "links": [
            Link(label="LinkedIn", url="https://www.linkedin.com/in/amina-okello"),
            Link(label="Portfolio", url="https://amina.example.org"),
        ],
    })
    result = export_documents(other, SAMPLE_COVER_LETTER, tmp_path, today=TODAY)
    for f in result.files:
        text = pdf_text(f) if f.suffix == ".pdf" else docx_text(f)
        assert "Amina Okello".lower() in text.lower(), f.name
        for leaked in ("masu", "example-candidate", "+256", "masu@example.com"):
            assert leaked not in text.lower(), (f.name, leaked)

    pdf = next(f for f in result.files if f.name == "Amina_Okello_Resume_Acme_Fintech_Ltd.pdf")
    with pymupdf.open(pdf) as d:
        uris = [link["uri"] for link in d[0].get_links()]
    assert uris == ["https://www.linkedin.com/in/amina-okello", "https://amina.example.org"]


def test_user_without_links(tmp_path):
    no_links = SAMPLE_TAILORED_RESUME.model_copy(update={"links": []})
    result = export_documents(no_links, None, tmp_path, formats=("pdf",))
    with pymupdf.open(result.files[0]) as d:
        assert d[0].get_links() == []
    first_lines = pdf_text(result.files[0]).splitlines()[:4]
    assert "+256 700 000000" in first_lines  # phone line, with no dangling " | "
