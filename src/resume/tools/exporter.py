"""Export the tailored resume and cover letter as DOCX and PDF.

Layout is deliberately ATS-friendly (applicant tracking systems):
single column, standard fonts, real text, no tables, images or text boxes.
Both formats are rendered from the same section model, so DOCX and PDF
always contain the same content.
"""

import html
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pymupdf
from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from resume.schemas.cover_letter import CoverLetter
from resume.schemas.tailored_resume import TailoredResume

FORMATS = ("docx", "pdf")
MAX_RESUME_PAGES = 2
FONT = "Calibri"
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
PAGE_WIDTH_MM, PAGE_HEIGHT_MM, MARGIN_MM = 210, 297, 18  # A4


# ------------------------------------------------------------ section model

@dataclass
class Entry:
    title: str
    subtitle: str = ""
    dates: str = ""
    bullets: list[str] = field(default_factory=list)


@dataclass
class Section:
    heading: str
    paragraph: str = ""
    entries: list[Entry] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)


@dataclass
class ResumeLayout:
    name: str
    contact: str
    title: str
    sections: list[Section]


def _join(*parts: str, sep: str = " | ") -> str:
    return sep.join(p.strip() for p in parts if p and p.strip())


def _dates(start: str, end: str) -> str:
    return _join(start, end, sep=" \u2013 ")


def build_resume_layout(r: TailoredResume) -> ResumeLayout:
    sections: list[Section] = []
    if r.professional_summary:
        sections.append(Section("Professional Summary", paragraph=r.professional_summary))
    if r.skills:
        sections.append(Section("Skills", paragraph=", ".join(r.skills)))
    if r.work_experience:
        sections.append(Section("Experience", entries=[
            Entry(
                title=_join(w.position, w.company, sep=" \u2013 "),
                subtitle=w.location,
                dates=_dates(w.start_date, w.end_date),
                # Achievements first: they are the strongest evidence.
                bullets=w.achievements + w.responsibilities,
            )
            for w in r.work_experience
        ]))
    if r.education:
        sections.append(Section("Education", entries=[
            Entry(
                title=_join(e.qualification, e.institution, sep=" \u2013 "),
                subtitle=_join(e.field_of_study if e.field_of_study not in (e.qualification or "") else "",
                               e.location, e.grade),
                dates=_dates(e.start_date, e.graduation_date),
            )
            for e in r.education
        ]))
    if r.certifications:
        sections.append(Section("Certifications", bullets=r.certifications))
    if r.projects:
        sections.append(Section("Projects", bullets=r.projects))
    if r.languages:
        sections.append(Section("Languages", paragraph=", ".join(r.languages)))

    return ResumeLayout(
        name=r.full_name or "Candidate",
        contact=_join(r.email, r.phone, r.location),
        title=r.professional_title,
        sections=sections,
    )


@dataclass
class LetterLayout:
    name: str
    contact: str
    date: str
    recipient: list[str]
    subject: str
    salutation: str
    paragraphs: list[str]
    sign_off: str


def build_letter_layout(
    letter: CoverLetter, resume: TailoredResume, today: date | None = None
) -> LetterLayout:
    name = resume.full_name or "Candidate"
    today = today or date.today()
    sign_off = letter.sign_off.strip() or "Sincerely,"
    if name.lower() not in sign_off.lower():
        sign_off = f"{sign_off}\n{name}"
    subject = letter.subject or (
        f"Application for {letter.job_title}" if letter.job_title else ""
    )
    return LetterLayout(
        name=name,
        contact=_join(resume.email, resume.phone, resume.location),
        date=f"{today.day} {today:%B %Y}",
        recipient=[p for p in (letter.recipient_name, letter.company_name) if p],
        subject=subject,
        salutation=letter.salutation or "Dear Hiring Manager,",
        paragraphs=[p for p in [letter.opening_paragraph, *letter.body_paragraphs,
                                letter.closing_paragraph] if p.strip()],
        sign_off=sign_off,
    )


# ------------------------------------------------------------------- DOCX

def _new_docx() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(PAGE_WIDTH_MM), Mm(PAGE_HEIGHT_MM)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Mm(MARGIN_MM))
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = FONT, Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(2)
    normal.paragraph_format.line_spacing = 1.08
    return doc


def _bottom_border(paragraph) -> None:
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in {"w:val": "single", "w:sz": "6", "w:space": "1", "w:color": "1F3A5F"}.items():
        bottom.set(qn(k), v)
    pbdr.append(bottom)
    paragraph._p.get_or_add_pPr().append(pbdr)


def _text_width(doc):
    sec = doc.sections[0]
    return sec.page_width - sec.left_margin - sec.right_margin


def write_resume_docx(layout: ResumeLayout, path: Path) -> None:
    doc = _new_docx()
    p = doc.add_paragraph()
    run = p.add_run(layout.name)
    run.bold, run.font.size, run.font.color.rgb = True, Pt(20), ACCENT
    p.paragraph_format.space_after = Pt(0)
    if layout.title:
        p = doc.add_paragraph()
        run = p.add_run(layout.title)
        run.font.size = Pt(12)
        p.paragraph_format.space_after = Pt(0)
    doc.add_paragraph(layout.contact)

    for section in layout.sections:
        h = doc.add_paragraph()
        run = h.add_run(section.heading.upper())
        run.bold, run.font.size, run.font.color.rgb = True, Pt(11), ACCENT
        h.paragraph_format.space_before = Pt(10)
        h.paragraph_format.space_after = Pt(4)
        _bottom_border(h)

        if section.paragraph:
            doc.add_paragraph(section.paragraph)
        for b in section.bullets:
            doc.add_paragraph(b, style="List Bullet")
        for e in section.entries:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.tab_stops.add_tab_stop(_text_width(doc), WD_TAB_ALIGNMENT.RIGHT)
            p.add_run(e.title).bold = True
            if e.dates:
                p.add_run("\t" + e.dates)
            if e.subtitle:
                sub = doc.add_paragraph()
                sub.add_run(e.subtitle).italic = True
                sub.paragraph_format.keep_with_next = bool(e.bullets)
            for b in e.bullets:
                bp = doc.add_paragraph(b, style="List Bullet")
                bp.paragraph_format.space_after = Pt(1)
    doc.save(path)


def write_letter_docx(layout: LetterLayout, path: Path) -> None:
    doc = _new_docx()
    doc.styles["Normal"].font.size = Pt(11)
    doc.styles["Normal"].paragraph_format.space_after = Pt(8)
    p = doc.add_paragraph()
    run = p.add_run(layout.name)
    run.bold, run.font.size, run.font.color.rgb = True, Pt(16), ACCENT
    p.paragraph_format.space_after = Pt(0)
    _bottom_border(doc.add_paragraph(layout.contact))
    doc.add_paragraph(layout.date)
    if layout.recipient:
        doc.add_paragraph("\n".join(layout.recipient))
    if layout.subject:
        doc.add_paragraph().add_run(layout.subject).bold = True
    doc.add_paragraph(layout.salutation)
    for para in layout.paragraphs:
        doc.add_paragraph(para)
    doc.add_paragraph(layout.sign_off)
    doc.save(path)


# -------------------------------------------------------------------- PDF

CSS = """
* { font-family: sans-serif; font-size: 10pt; line-height: 1.3; color: #222; }
p { margin: 0 0 3pt 0; }
.name { font-size: 19pt; font-weight: bold; color: #1F3A5F; margin: 0; }
.title { font-size: 11.5pt; margin: 0; }
.contact { margin: 0 0 4pt 0; }
h2 { font-size: 10.5pt; font-weight: bold; color: #1F3A5F; margin: 9pt 0 3pt 0;
      border-bottom: 1px solid #1F3A5F; }
.entry { font-weight: bold; margin: 5pt 0 0 0; }
.dates { font-weight: normal; color: #555; }
.sub { font-style: italic; margin: 0; }
ul { margin: 1pt 0 0 0; padding-left: 13pt; }
li { margin: 0 0 1pt 0; }
.letter p { font-size: 10.5pt; margin: 0 0 9pt 0; }
.letter p.name { font-size: 16pt; margin: 0; }
.letter p.contact { margin: 0; }
"""


def _e(text: str) -> str:
    return html.escape(text or "").replace("\n", "<br/>")


def _render_pdf(body: str, path: Path) -> int:
    story = pymupdf.Story(html=body, user_css=CSS)
    page = pymupdf.paper_rect("a4")
    margin = MARGIN_MM / 25.4 * 72
    where = page + (margin, margin, -margin, -margin)
    writer = pymupdf.DocumentWriter(str(path))
    pages, more = 0, True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
        pages += 1
    writer.close()
    return pages


def write_resume_pdf(layout: ResumeLayout, path: Path) -> int:
    parts = [f'<p class="name">{_e(layout.name)}</p>']
    if layout.title:
        parts.append(f'<p class="title">{_e(layout.title)}</p>')
    parts.append(f'<p class="contact">{_e(layout.contact)}</p>')
    for s in layout.sections:
        parts.append(f"<h2>{_e(s.heading.upper())}</h2>")
        if s.paragraph:
            parts.append(f"<p>{_e(s.paragraph)}</p>")
        if s.bullets:
            parts.append("<ul>" + "".join(f"<li>{_e(b)}</li>" for b in s.bullets) + "</ul>")
        for e in s.entries:
            dates = f' <span class="dates">| {_e(e.dates)}</span>' if e.dates else ""
            parts.append(f'<p class="entry">{_e(e.title)}{dates}</p>')
            if e.subtitle:
                parts.append(f'<p class="sub">{_e(e.subtitle)}</p>')
            if e.bullets:
                parts.append("<ul>" + "".join(f"<li>{_e(b)}</li>" for b in e.bullets) + "</ul>")
    return _render_pdf("".join(parts), path)


def write_letter_pdf(layout: LetterLayout, path: Path) -> int:
    parts = [
        '<div class="letter">',
        f'<p class="name">{_e(layout.name)}</p>',
        f'<p class="contact">{_e(layout.contact)}</p><h2></h2>',
        f"<p>{_e(layout.date)}</p>",
    ]
    if layout.recipient:
        parts.append(f"<p>{_e(chr(10).join(layout.recipient))}</p>")
    if layout.subject:
        parts.append(f"<p><b>{_e(layout.subject)}</b></p>")
    parts.append(f"<p>{_e(layout.salutation)}</p>")
    parts += [f"<p>{_e(p)}</p>" for p in layout.paragraphs]
    parts.append(f"<p>{_e(layout.sign_off)}</p></div>")
    return _render_pdf("".join(parts), path)


# ------------------------------------------------------------- public API

@dataclass
class ExportResult:
    files: list[Path]
    resume_pdf_pages: int | None = None
    warnings: list[str] = field(default_factory=list)


def _slug(text: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", text or "")
    return "_".join(w if not w.isupper() or len(w) <= 3 else w.capitalize() for w in words)


def export_documents(
    resume: TailoredResume,
    letter: CoverLetter | None,
    out_dir: str | Path,
    formats: tuple[str, ...] = FORMATS,
    draft: bool = False,
    today: date | None = None,
) -> ExportResult:
    bad = set(formats) - set(FORMATS)
    if bad:
        raise ValueError(f"Unknown format(s) {sorted(bad)}; use {FORMATS}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    company = (letter.company_name if letter else "") or ""
    stem = _slug(resume.full_name or "Candidate")
    suffix = (f"_{_slug(company)}" if company else "") + ("_DRAFT" if draft else "")
    result = ExportResult(files=[])

    r_layout = build_resume_layout(resume)
    l_layout = build_letter_layout(letter, resume, today) if letter else None

    for fmt in formats:
        r_path = out / f"{stem}_Resume{suffix}.{fmt}"
        if fmt == "docx":
            write_resume_docx(r_layout, r_path)
        else:
            result.resume_pdf_pages = write_resume_pdf(r_layout, r_path)
        result.files.append(r_path)
        if l_layout:
            l_path = out / f"{stem}_Cover_Letter{suffix}.{fmt}"
            (write_letter_docx if fmt == "docx" else write_letter_pdf)(l_layout, l_path)
            result.files.append(l_path)

    if result.resume_pdf_pages and result.resume_pdf_pages > MAX_RESUME_PAGES:
        result.warnings.append(
            f"Resume is {result.resume_pdf_pages} pages (recommended max "
            f"{MAX_RESUME_PAGES}). Consider trimming older bullet points."
        )
    if draft:
        result.warnings.append(
            "Quality validation found errors, so files are marked DRAFT. "
            "Fix the issues before sending."
        )
    return result
