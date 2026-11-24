"""Offline tests for the CV / job file loader."""

import docx
import pymupdf
import pytest

from resume.scripts.samples import SAMPLE_RESUME
from resume.tools.document_loader import DocumentError, load_document


def test_txt(tmp_path):
    f = tmp_path / "cv.txt"
    f.write_text(SAMPLE_RESUME)
    assert "MASU MUHINDO JOSEPH" in load_document(f)


def test_pdf(tmp_path):
    f = tmp_path / "cv.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "\n".join(SAMPLE_RESUME.splitlines()[:30]), fontsize=9)
    doc.save(f)
    text = load_document(f)
    assert "MASU MUHINDO JOSEPH" in text and "Shwary" in text


def test_docx_with_bullets_and_table(tmp_path):
    f = tmp_path / "cv.docx"
    d = docx.Document()
    d.add_paragraph("MASU MUHINDO JOSEPH")
    d.add_paragraph("• Built payment infrastructure across East Africa.")
    table = d.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Skills"
    table.cell(0, 1).text = "Python, LangGraph, PostgreSQL"
    d.save(f)
    text = load_document(f)
    assert "- Built payment infrastructure" in text
    assert "LangGraph" in text


def test_errors(tmp_path):
    with pytest.raises(DocumentError, match="not found"):
        load_document(tmp_path / "missing.pdf")
    bad = tmp_path / "cv.png"
    bad.write_bytes(b"x")
    with pytest.raises(DocumentError, match="Unsupported"):
        load_document(bad)
    empty = tmp_path / "scan.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(empty)
    with pytest.raises(DocumentError, match="scanned"):
        load_document(empty)
