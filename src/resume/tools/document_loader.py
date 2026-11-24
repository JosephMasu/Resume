"""Load a CV or job description from a file into plain text.

Supported: .pdf, .docx, .txt, .md
"""

import re
from pathlib import Path

import docx
import pymupdf

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}
BULLETS = re.compile(r"^[\s]*[•●▪◦‣∙·]\s*", re.MULTILINE)


class DocumentError(ValueError):
    pass


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    text = BULLETS.sub("- ", text)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _read_pdf(path: Path) -> str:
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise DocumentError(f"{path.name} is password-protected.")
        return "\n".join(page.get_text("text", sort=True) for page in doc)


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
    return "\n".join(parts)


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
