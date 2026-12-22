"""Plain text and Markdown parser."""

from knowledgeops.parsing.types import ParsedDocument


def parse_text(data: bytes, is_markdown: bool = False) -> ParsedDocument:
    """Parse text/markdown bytes into text."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except Exception as e:
            return ParsedDocument(
                text="",
                detected_type="markdown" if is_markdown else "text",
                success=False,
                failure_reason=f"encoding_error: {e}",
            )

    stripped = text.strip()
    if not stripped:
        return ParsedDocument(
            text="",
            detected_type="markdown" if is_markdown else "text",
            success=False,
            failure_reason="empty_text",
        )

    return ParsedDocument(
        text=text,
        detected_type="markdown" if is_markdown else "text",
        success=True,
    )
