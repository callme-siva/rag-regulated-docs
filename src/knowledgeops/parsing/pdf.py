"""PDF parser using pypdf and pdfplumber."""

import io

from pypdf import PdfReader

from knowledgeops.parsing.types import ParsedDocument


def parse_pdf(data: bytes) -> ParsedDocument:
    """Parse PDF data into text and per-page mappings."""
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as e:
        return ParsedDocument(
            text="",
            detected_type="pdf",
            success=False,
            failure_reason=f"invalid_pdf: {e}",
        )

    if len(reader.pages) == 0:
        return ParsedDocument(
            text="",
            detected_type="pdf",
            success=False,
            failure_reason="empty_text",
        )

    pages: list[tuple[int, str]] = []
    full_text_parts: list[str] = []

    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        pages.append((idx, page_text))
        if page_text.strip():
            full_text_parts.append(page_text.strip())

    total_text = "\n\n".join(full_text_parts).strip()
    if not total_text:
        # Document has pages but no extractable text layer -> scanned PDF
        return ParsedDocument(
            text="",
            detected_type="pdf",
            pages=pages,
            success=False,
            failure_reason="ocr_not_supported",
        )

    return ParsedDocument(
        text=total_text,
        detected_type="pdf",
        pages=pages,
        success=True,
    )
