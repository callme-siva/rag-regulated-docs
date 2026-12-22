"""Unit tests for document parsing."""

import io

from docx import Document
from pypdf import PdfWriter

from knowledgeops.parsing.parser import parse_document


def test_file_too_large() -> None:
    large = b"a" * (25 * 1024 * 1024 + 1)
    res = parse_document(large, "test.txt")
    assert not res.success
    assert res.failure_reason == "file_too_large"


def test_unsupported_type() -> None:
    bin_data = b"\x00\x01\x02\x03\x04"
    res = parse_document(bin_data, "image.png")
    assert not res.success
    assert res.failure_reason == "unsupported_type"


def test_extension_content_mismatch() -> None:
    # Text file claiming to be PDF
    res = parse_document(b"Hello world, not a PDF", "doc.pdf")
    assert not res.success
    assert res.failure_reason == "extension_content_mismatch"


def test_empty_text() -> None:
    res = parse_document(b"   \n  \t  ", "empty.txt")
    assert not res.success
    assert res.failure_reason == "empty_text"


def test_scanned_pdf_without_text_layer() -> None:
    # Create a 1-page PDF with no text
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buf = io.BytesIO()
    writer.write(buf)
    pdf_bytes = buf.getvalue()

    res = parse_document(pdf_bytes, "scanned.pdf")
    assert not res.success
    assert res.failure_reason == "ocr_not_supported"


def test_valid_markdown() -> None:
    md = b"# Policy\n\n1. First rule.\n\n2. Second rule."
    res = parse_document(md, "policy.md")
    assert res.success
    assert res.detected_type == "markdown"
    assert "First rule" in res.text


def test_valid_docx() -> None:
    doc = Document()
    doc.add_heading("Internal Policy", level=1)
    doc.add_paragraph("This is paragraph 1.")
    buf = io.BytesIO()
    doc.save(buf)
    docx_bytes = buf.getvalue()

    res = parse_document(docx_bytes, "policy.docx")
    assert res.success
    assert res.detected_type == "docx"
    assert "Internal Policy" in res.text
    assert "This is paragraph 1." in res.text
