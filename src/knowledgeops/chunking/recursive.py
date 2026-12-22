"""Recursive character chunking baseline (ADR-0004)."""

from knowledgeops.chunking.structured import ChunkDraft


def chunk_recursive(
    text: str,
    doc_id: str,
    version: str,
    chunk_size: int = 1000,
    overlap: int = 100,
) -> list[ChunkDraft]:
    """Recursive chunking baseline with overlap."""
    if not text.strip():
        return []

    chunks: list[ChunkDraft] = []
    ordinal = 0
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        # If not at the end of text, find nearest space/newline to break cleanly
        if end < text_len:
            last_space = text.rfind(" ", start, end)
            last_nl = text.rfind("\n", start, end)
            split_point = max(last_space, last_nl)
            if split_point > start:
                end = split_point

        chunk_text = text[start:end].strip()
        if chunk_text:
            chunks.append(
                ChunkDraft(
                    chunk_id=f"{doc_id}@{version}#{ordinal:04d}",
                    ordinal=ordinal,
                    heading_path=(),
                    content=chunk_text,
                )
            )
            ordinal += 1

        if end >= text_len:
            break
        start = max(start + 1, end - overlap)

    return chunks
