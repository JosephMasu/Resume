"""Load a CV or job description from a file into plain text.

Supported: .pdf, .docx, .txt, .md

Clickable text in PDFs and Word files (e.g. "LinkedIn") hides its URL, so
the URLs are appended in a LINKS section for the parser to see.
"""

import re
from pathlib import Path

import docx
import pymupdf
from docx.oxml.ns import qn

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}
BULLETS = re.compile("^[ \\t]*[\u2022\u25cf\u25aa\u25e6\u2023\u2219\u00b7\uf0b7\uf0a7][ \\t]*", re.MULTILINE)
ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")


class DocumentError(ValueError):
    pass


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = ZERO_WIDTH.sub("", text)
    text = BULLETS.sub("- ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _links_section(links: list[tuple[str, str]]) -> str:
    seen, lines = set(), []
    for label, url in links:
        label = re.sub(r"\s+", " ", ZERO_WIDTH.sub("", label or "")).strip() or url
        if url and url not in seen:
            seen.add(url)
            lines.append(f"{label}: {url}")
    return "\n\nLINKS\n" + "\n".join(lines) if lines else ""


def _read_pdf(path: Path) -> str:
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise DocumentError(f"{path.name} is password-protected.")
        text = "\n".join(page.get_text("text", sort=True) for page in doc)
        links = [
            (page.get_textbox(link["from"]), link["uri"])
            for page in doc
            for link in page.get_links()
            if link.get("uri", "").startswith(("http", "mailto:"))
        ]
    return text + _links_section(links)


def _read_docx(path: Path) -> str:
    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs]
    # Many CV templates put content in tables (e.g. two-column layouts).
    for table in document.tables:
        for row in table.rows:
            seen = []
            for cell in row.cells:
                if cell.text not in seen:  # merged cells repeat their text
                    seen.append(cell.text)
            parts.append("\n".join(seen))

    links = []
    rels = document.part.rels
    for p in document.paragraphs:
        for h in p._p.iter(qn("w:hyperlink")):
            rel = rels.get(h.get(qn("r:id")))
            if rel is not None and rel.is_external:
                label = "".join(t.text or "" for t in h.iter(qn("w:t")))
                links.append((label, rel.target_ref))
    return "\n".join(parts) + _links_section(links)


def load_document(path: str | Path) -> str:
    path = Path(path).expanduser()
    if not path.is_file():
        raise DocumentError(f"File not found: {path}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise DocumentError(
            f"Unsupported file type {suffix!r}. Use one of: {sorted(SUPPORTED)}"
        )

    if suffix == ".pdf":
        raw = _read_pdf(path)
    elif suffix == ".docx":
        raw = _read_docx(path)
    else:
        raw = path.read_text(encoding="utf-8", errors="replace")

    text = _clean(raw)
    if len(text) < 50:
        hint = (
            " It may be a scanned image - export it as a text PDF or DOCX."
            if suffix == ".pdf" else ""
        )
        raise DocumentError(f"Could not extract enough text from {path.name}.{hint}")
    return text
