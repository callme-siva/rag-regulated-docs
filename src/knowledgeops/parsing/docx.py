"""DOCX parser using python-docx."""

import io

from docx import Document

from knowledgeops.parsing.types import ParsedDocument


def parse_docx(data: bytes) -> ParsedDocument:
    """Parse DOCX data into text."""
    try:
        doc = Document(io.BytesIO(data))
    except Exception as e:
        return ParsedDocument(
            text="",
            detected_type="docx",
            success=False,
            failure_reason=f"invalid_docx: {e}",
        )

    parts: list[str] = []

    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            parts.append(t)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    text = "\n\n".join(parts).strip()
    if not text:
        return ParsedDocument(
            text="",
            detected_type="docx",
            success=False,
            failure_reason="empty_text",
        )

    return ParsedDocument(
        text=text,
        detected_type="docx",
        success=True,
    )
