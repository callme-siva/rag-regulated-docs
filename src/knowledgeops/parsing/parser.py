"""Document parser with content-based type detection and validation."""

import io
import zipfile
from pathlib import Path

from knowledgeops.parsing.docx import parse_docx
from knowledgeops.parsing.pdf import parse_pdf
from knowledgeops.parsing.text import parse_text
from knowledgeops.parsing.types import ParsedDocument

MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB


def detect_content_type(data: bytes) -> str:
    """Detect content type from byte signature (magic bytes)."""
    if data.startswith(b"%PDF-"):
        return "pdf"

    if data.startswith(b"PK\x03\x04"):
        # Check if it's a docx
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                namelist = zf.namelist()
                has_word = any(name.startswith("word/") for name in namelist)
                if has_word or "[Content_Types].xml" in namelist:
                    return "docx"
        except Exception:
            return "unsupported"

    # Check for text or binary
    # If file contains null bytes in first 1024 bytes, likely binary
    sample = data[:1024]
    if b"\x00" in sample:
        return "unsupported"

    try:
        data.decode("utf-8")
        return "text"
    except UnicodeDecodeError:
        try:
            data.decode("latin-1")
            return "text"
        except Exception:
            return "unsupported"


def parse_document(content: bytes, filename: str) -> ParsedDocument:
    """Parse document with size, extension, and content type validation."""
    if len(content) > MAX_FILE_SIZE:
        return ParsedDocument(
            text="",
            detected_type="unknown",
            success=False,
            failure_reason="file_too_large",
        )

    ext = Path(filename).suffix.lower()
    detected_type = detect_content_type(content)

    if detected_type == "unsupported":
        return ParsedDocument(
            text="",
            detected_type="unsupported",
            success=False,
            failure_reason="unsupported_type",
        )

    # Validate extension against detected content
    if ext == ".pdf":
        if detected_type != "pdf":
            return ParsedDocument(
                text="",
                detected_type=detected_type,
                success=False,
                failure_reason="extension_content_mismatch",
            )
        return parse_pdf(content)

    if ext == ".docx":
        if detected_type != "docx":
            return ParsedDocument(
                text="",
                detected_type=detected_type,
                success=False,
                failure_reason="extension_content_mismatch",
            )
        return parse_docx(content)

    if ext in {".txt", ".text"}:
        if detected_type not in {"text", "markdown"}:
            return ParsedDocument(
                text="",
                detected_type=detected_type,
                success=False,
                failure_reason="extension_content_mismatch",
            )
        return parse_text(content, is_markdown=False)

    if ext in {".md", ".markdown"}:
        if detected_type not in {"text", "markdown"}:
            return ParsedDocument(
                text="",
                detected_type=detected_type,
                success=False,
                failure_reason="extension_content_mismatch",
            )
        return parse_text(content, is_markdown=True)

    # Any other extension
    return ParsedDocument(
        text="",
        detected_type=detected_type,
        success=False,
        failure_reason="unsupported_type",
    )
