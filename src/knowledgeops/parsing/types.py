"""Document parsing types."""

from dataclasses import dataclass


@dataclass
class ParsedDocument:
    text: str
    detected_type: str
    pages: list[tuple[int, str]] | None = None  # (page_number, text)
    success: bool = True
    failure_reason: str | None = None
