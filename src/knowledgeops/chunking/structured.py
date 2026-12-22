"""Structure-aware chunking for legal and policy documents (ADR-0004)."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ChunkDraft:
    chunk_id: str
    ordinal: int
    heading_path: tuple[str, ...]
    content: str


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
NUMBERED_PARA_RE = re.compile(r"^(\d+)\.\s+(.*)$", re.DOTALL)


def _split_into_max_chars(text: str, max_chars: int) -> list[str]:
    """Split text into pieces of at most max_chars on word boundaries."""
    if len(text) <= max_chars:
        return [text]

    words = text.split(" ")
    pieces: list[str] = []
    current_words: list[str] = []
    current_len = 0

    for word in words:
        # word + space
        word_len = len(word)
        added_len = word_len + (1 if current_words else 0)
        if current_len + added_len <= max_chars:
            current_words.append(word)
            current_len += added_len
        else:
            if current_words:
                pieces.append(" ".join(current_words))
            current_words = [word]
            current_len = word_len

    if current_words:
        pieces.append(" ".join(current_words))

    return pieces


def chunk_structured(
    text: str, doc_id: str, version: str, max_chars: int = 1500
) -> list[ChunkDraft]:
    """Chunk legal/policy text based on Markdown headings and numbered paragraphs."""
    # Check if document has headings or numbered paragraphs
    lines = text.splitlines()
    has_headings = any(HEADING_RE.match(line) for line in lines)
    has_numbered_paras = any(NUMBERED_PARA_RE.match(line) for line in lines)

    if not has_headings and not has_numbered_paras:
        # Fall back to recursive split with path ()
        pieces = _split_into_max_chars(text, max_chars)
        # If pieces are still > max_chars (e.g. single long token), handle them
        chunks: list[ChunkDraft] = []
        for i, piece in enumerate(pieces):
            chunk_id = f"{doc_id}@{version}#{i:04d}"
            chunks.append(ChunkDraft(chunk_id=chunk_id, ordinal=i, heading_path=(), content=piece))
        return chunks

    # Process structured text
    heading_stack: list[tuple[int, str]] = []  # [(level, title)]
    sections: list[tuple[tuple[str, ...], str]] = []

    current_para_num: str | None = None
    current_para_lines: list[str] = []

    def flush_para() -> None:
        nonlocal current_para_num, current_para_lines
        if not current_para_lines:
            return
        content = "\n".join(current_para_lines).strip()
        if not content:
            current_para_lines = []
            current_para_num = None
            return

        base_path = [title for _, title in heading_stack]
        if current_para_num is not None:
            path = tuple([*base_path, current_para_num])
        else:
            path = tuple(base_path)

        sections.append((path, content))
        current_para_lines = []
        current_para_num = None

    for line in lines:
        stripped = line.strip()

        h_match = HEADING_RE.match(line)
        if h_match:
            flush_para()
            level = len(h_match.group(1))
            title = h_match.group(2).strip()
            # Pop headings with greater or equal level
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            continue

        p_match = NUMBERED_PARA_RE.match(line)
        if p_match:
            flush_para()
            current_para_num = p_match.group(1)
            current_para_lines = [line]
            continue

        if not stripped:
            # Blank line might separate unnumbered paragraphs
            if current_para_num is None and current_para_lines:
                flush_para()
            elif current_para_num is not None:
                # Within a numbered paragraph, blank line could be inside it
                current_para_lines.append(line)
            continue

        # Continuing line
        current_para_lines.append(line)

    flush_para()

    # Now create chunks from sections, splitting long sections if needed
    chunks = []
    ordinal = 0
    for path, content in sections:
        if len(content) <= max_chars:
            chunks.append(
                ChunkDraft(
                    chunk_id=f"{doc_id}@{version}#{ordinal:04d}",
                    ordinal=ordinal,
                    heading_path=path,
                    content=content,
                )
            )
            ordinal += 1
        else:
            sub_pieces = _split_into_max_chars(content, max_chars)
            for piece in sub_pieces:
                chunks.append(
                    ChunkDraft(
                        chunk_id=f"{doc_id}@{version}#{ordinal:04d}",
                        ordinal=ordinal,
                        heading_path=path,
                        content=piece,
                    )
                )
                ordinal += 1

    return chunks
