"""Structure-aware chunking (ADR-0004)."""

from knowledgeops.chunking.structured import chunk_structured

LEGAL = """# Regulation (EU) 2022/2554

## Article 28 General principles

1. Financial entities shall manage ICT third-party risk.

2. Financial entities shall adopt a strategy on ICT third-party risk.

8. Financial entities shall put in place exit strategies.

## Article 29 Preliminary assessment

1. Financial entities shall assess concentration risk.
"""


def test_heading_path_and_paragraphs() -> None:
    chunks = chunk_structured(LEGAL, doc_id="OFF-DORA", version="2022")
    paths = [c.heading_path for c in chunks]
    assert ("Regulation (EU) 2022/2554", "Article 28 General principles", "8") in paths
    assert ("Regulation (EU) 2022/2554", "Article 29 Preliminary assessment", "1") in paths
    exit_chunk = next(
        c for c in chunks if c.heading_path[-1] == "8" and "Article 28" in c.heading_path[1]
    )
    assert "exit strategies" in exit_chunk.content
    assert "concentration" not in exit_chunk.content  # never crosses an article
    assert "adopt a strategy" not in exit_chunk.content  # one numbered paragraph per chunk


def test_stable_ids_and_ordinals() -> None:
    a = chunk_structured(LEGAL, doc_id="OFF-DORA", version="2022")
    b = chunk_structured(LEGAL, doc_id="OFF-DORA", version="2022")
    assert [c.chunk_id for c in a] == [c.chunk_id for c in b]
    assert [c.ordinal for c in a] == list(range(len(a)))
    assert a[0].chunk_id == "OFF-DORA@2022#0000"
    assert len({c.chunk_id for c in a}) == len(a)


def test_long_paragraph_split_under_limit_keeps_path() -> None:
    long = "## Article 5 Long\n\n1. " + " ".join(["word"] * 900) + "\n"
    chunks = chunk_structured(long, doc_id="X", version="1", max_chars=1500)
    assert len(chunks) >= 3
    assert all(len(c.content) <= 1500 for c in chunks)
    assert all(c.heading_path == ("Article 5 Long", "1") for c in chunks)
    assert "".join(c.content.replace(" ", "") for c in chunks).count("word") == 900


def test_no_structure_falls_back_to_recursive() -> None:
    chunks = chunk_structured("plain text " * 400, doc_id="P", version="1", max_chars=1000)
    assert len(chunks) >= 4 and all(c.heading_path == () for c in chunks)
