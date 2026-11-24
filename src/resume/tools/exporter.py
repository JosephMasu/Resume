"""Export the tailored resume and cover letter as DOCX and PDF.

Every name, contact detail and link comes from the user's own CV (via the
parser and tailor); nothing personal is hard-coded here. Layout:

    FULL NAME                                 (centered, bold)
    Location | email                          (centered)
    Phone | <user's own links>                (centered, clickable)
                  SUMMARY                     (centered heading)
    TECHNICAL SKILLS ________________________ (heading + rule)
    Category: skill, skill, ...
    EXPERIENCE ______________________________
    Title | Company | Location | Dates        (title + company bold)
      - bullet
    EDUCATION _______________________________

Times New Roman 12pt, US Letter, narrow margins. ATS-friendly: one column,
real text, no tables, images or text boxes. DOCX and PDF are rendered from
the same layout model, so they always carry the same content.
"""

import html
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pymupdf
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

from resume.schemas.cover_letter import CoverLetter
from resume.schemas.tailored_resume import TailoredResume

FORMATS = ("docx", "pdf")
MAX_RESUME_PAGES = 2

DOCX_FONT = "Times New Roman"
PDF_FONT = "Times"  # MuPDF's built-in Times clone: identical on every machine
FONT_PT = 12
MARGIN_PT = 26  # ~0.36 in
LINK_COLOR = "0563C1"


# ------------------------------------------------------------ layout model

@dataclass
class Run:
    text: str
    bold: bool = False
    url: str = ""


Line = list[Run]


@dataclass
class Entry:
    header: Line
    bullets: list[str] = field(default_factory=list)


@dataclass
class Section:
    heading: str
    centered: bool = False  # centered heading without a rule (SUMMARY)
    paragraph: str = ""
    groups: list[tuple[str, str]] = field(default_factory=list)  # (category, skills)
    entries: list[Entry] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)


@dataclass
class ResumeLayout:
    name: str
    contact: list[Line]
    sections: list[Section]


def _pipe(runs: list[Run]) -> Line:
    """Join non-empty runs with ' | ' separators."""
    out: Line = []
    for run in (r for r in runs if r.text.strip()):
        if out:
            out.append(Run(" | "))
        out.append(run)
    return out


def _dates(start: str, end: str) -> str:
    return " \u2013 ".join(p.strip() for p in (start, end) if p and p.strip())


def _contact_lines(r: TailoredResume) -> list[Line]:
    line1 = _pipe([Run(r.location), Run(r.email)])
    line2 = _pipe([Run(r.phone)] + [Run(link.label or link.url, url=link.url) for link in r.links])
    return [line for line in (line1, line2) if line]


def build_resume_layout(r: TailoredResume) -> ResumeLayout:
    sections: list[Section] = []
    if r.professional_summary:
        sections.append(Section("Summary", centered=True, paragraph=r.professional_summary))

    if r.skill_groups:
        groups = [(g.category, ", ".join(g.skills)) for g in r.skill_groups if g.skills]
        sections.append(Section("Technical Skills", groups=groups))
    elif r.skills:
        sections.append(Section("Technical Skills", paragraph=", ".join(r.skills)))

    if r.work_experience:
        sections.append(Section("Experience", entries=[
            Entry(
                header=_pipe([
                    Run(w.position, bold=True), Run(w.company, bold=True),
                    Run(w.location), Run(_dates(w.start_date, w.end_date)),
                ]),
                # Achievements first: they are the strongest evidence.
                bullets=w.achievements + w.responsibilities,
            )
            for w in r.work_experience
        ]))

    if r.education:
        sections.append(Section("Education", entries=[
            Entry(header=_pipe([
                Run(e.qualification, bold=True), Run(e.institution, bold=True),
                Run(e.field_of_study if e.field_of_study.lower() not in e.qualification.lower() else ""),
                Run(e.location), Run(_dates(e.start_date, e.graduation_date)), Run(e.grade),
            ]))
            for e in r.education
        ]))
    if r.certifications:
        sections.append(Section("Certifications", bullets=r.certifications))
    if r.projects:
        sections.append(Section("Projects", bullets=r.projects))
    if r.languages:
        sections.append(Section("Languages", paragraph=", ".join(r.languages)))

    return ResumeLayout(
        name=(r.full_name or "Candidate").upper(),
        contact=_contact_lines(r),
        sections=sections,
    )


@dataclass
class LetterLayout:
    name: str
    contact: list[Line]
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
    if name.isupper():  # "JANE DOE" -> "Jane Doe" for the signature
        name = name.title()
    today = today or date.today()
    # Keep only the closing phrase ("Sincerely,") from the model; the name
    # under it always comes from the user's own profile.
    closing = next((line.strip() for line in letter.sign_off.splitlines() if line.strip()), "")
    if not closing or name.lower() in closing.lower():
        closing = "Sincerely,"
    sign_off = f"{closing}\n{name}"
    subject = letter.subject or (
        f"Application for {letter.job_title}" if letter.job_title else ""
    )
    return LetterLayout(
        name=name.upper(),
        contact=_contact_lines(resume),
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
    sec.page_width, sec.page_height = Pt(612), Pt(792)  # US Letter
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Pt(MARGIN_PT))
    for style_name in ("Normal", "List Bullet"):
        style = doc.styles[style_name]
        style.font.name, style.font.size = DOCX_FONT, Pt(FONT_PT)
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(attr), DOCX_FONT)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(0)
        style.paragraph_format.line_spacing = 1.0
    return doc


def _hyperlink(paragraph, text: str, url: str, bold: bool = False) -> None:
    r_id = paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), LINK_COLOR)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.extend([color, underline])
    if bold:
        rpr.append(OxmlElement("w:b"))
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run.extend([rpr, t])
    link.append(run)
    paragraph._p.append(link)


def _add_line(paragraph, line: Line) -> None:
    for run in line:
        if run.url:
            _hyperlink(paragraph, run.text, run.url, run.bold)
        else:
            paragraph.add_run(run.text).bold = run.bold


def _rule_below(paragraph) -> None:
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in {"w:val": "single", "w:sz": "8", "w:space": "1", "w:color": "000000"}.items():
        bottom.set(qn(k), v)
    pbdr.append(bottom)
    paragraph._p.get_or_add_pPr().append(pbdr)


def _docx_header(doc, name: str, contact: list[Line]) -> None:
    p = doc.add_paragraph()
    p.alignment = 1  # center
    p.add_run(name).bold = True
    for line in contact:
        p = doc.add_paragraph()
        p.alignment = 1
        _add_line(p, line)


def write_resume_docx(layout: ResumeLayout, path: Path) -> None:
    doc = _new_docx()
    _docx_header(doc, layout.name, layout.contact)

    for section in layout.sections:
        h = doc.add_paragraph()
        h.add_run(section.heading.upper()).bold = True
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.keep_with_next = True
        if section.centered:
            h.alignment = 1
        else:
            _rule_below(h)

        if section.paragraph:
            p = doc.add_paragraph(section.paragraph)
            p.alignment = 3  # justify, like the original
        for category, skills in section.groups:
            p = doc.add_paragraph()
            p.add_run(f"{category}: ").bold = True
            p.add_run(skills)
        for b in section.bullets:
            doc.add_paragraph(b, style="List Bullet")
        for e in section.entries:
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = bool(e.bullets)
            _add_line(p, e.header)
            for b in e.bullets:
                doc.add_paragraph(b, style="List Bullet")
    doc.save(path)


def write_letter_docx(layout: LetterLayout, path: Path) -> None:
    doc = _new_docx()
    _docx_header(doc, layout.name, layout.contact)

    def para(text: str = "", bold: bool = False, space_before: int = 12):
        p = doc.add_paragraph()
        p.add_run(text).bold = bold
        p.paragraph_format.space_before = Pt(space_before)
        return p

    if layout.subject:
        h = para(layout.subject.upper(), bold=True)
        h.paragraph_format.keep_with_next = True
        _rule_below(h)
    para(layout.date)
    if layout.recipient:
        para("\n".join(layout.recipient))
    para(layout.salutation)
    for text in layout.paragraphs:
        para(text).alignment = 3
    para(layout.sign_off)
    doc.save(path)


# -------------------------------------------------------------------- PDF

CSS = """
body { margin: 0; padding: 0; }
* { font-family: Times; font-size: 12pt; line-height: 1.15; color: #000; }
p { margin: 0; }
.center { text-align: center; }
.justify { text-align: justify; }
h2 { font-size: 12pt; font-weight: bold; margin: 12pt 0 1pt 0;
     border-bottom: 1px solid #000; }
h2.center { border-bottom: none; text-align: center; }
ul { margin: 0; padding-left: 14pt; }
li { margin: 0; }
a { color: #0563C1; text-decoration: underline; }
.gap { margin-top: 12pt; }
"""


def _e(text: str) -> str:
    return html.escape(text or "").replace("\n", "<br/>")


def _line_html(line: Line) -> str:
    out = []
    for run in line:
        text = _e(run.text)
        if run.bold:
            text = f"<b>{text}</b>"
        if run.url:
            text = f'<a href="{html.escape(run.url, quote=True)}">{text}</a>'
        out.append(text)
    return "".join(out)


def _header_html(name: str, contact: list[Line]) -> list[str]:
    parts = [f'<p class="center"><b>{_e(name)}</b></p>']
    parts += [f'<p class="center">{_line_html(line)}</p>' for line in contact]
    return parts


def _render_pdf(body: str, path: Path) -> int:
    story = pymupdf.Story(html=body, user_css=CSS)
    page = pymupdf.paper_rect("letter")
    where = page + (MARGIN_PT, MARGIN_PT, -MARGIN_PT, -MARGIN_PT)
    doc = story.write_with_links(lambda n, filled: (page, where, None))
    pages = doc.page_count
    doc.save(str(path), garbage=3, deflate=True)
    doc.close()
    return pages


def write_resume_pdf(layout: ResumeLayout, path: Path) -> int:
    parts = _header_html(layout.name, layout.contact)
    for s in layout.sections:
        cls = ' class="center"' if s.centered else ""
        parts.append(f"<h2{cls}>{_e(s.heading.upper())}</h2>")
        if s.paragraph:
            parts.append(f'<p class="justify">{_e(s.paragraph)}</p>')
        for category, skills in s.groups:
            parts.append(f"<p><b>{_e(category)}:</b> {_e(skills)}</p>")
        if s.bullets:
            parts.append("<ul>" + "".join(f"<li>{_e(b)}</li>" for b in s.bullets) + "</ul>")
        for e in s.entries:
            parts.append(f"<p>{_line_html(e.header)}</p>")
            if e.bullets:
                parts.append("<ul>" + "".join(f"<li>{_e(b)}</li>" for b in e.bullets) + "</ul>")
    return _render_pdf("".join(parts), path)


def write_letter_pdf(layout: LetterLayout, path: Path) -> int:
    parts = _header_html(layout.name, layout.contact)
    if layout.subject:
        parts.append(f"<h2>{_e(layout.subject.upper())}</h2>")
    parts.append(f'<p class="gap">{_e(layout.date)}</p>')
    if layout.recipient:
        parts.append(f'<p class="gap">{_e(chr(10).join(layout.recipient))}</p>')
    parts.append(f'<p class="gap">{_e(layout.salutation)}</p>')
    parts += [f'<p class="gap justify">{_e(p)}</p>' for p in layout.paragraphs]
    parts.append(f'<p class="gap">{_e(layout.sign_off)}</p>')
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
