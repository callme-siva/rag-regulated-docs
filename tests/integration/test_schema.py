"""Schema behaviour against real Postgres. Each test rolls back."""

from collections.abc import Iterator

import psycopg
import pytest

from knowledgeops.config import Settings
from knowledgeops.db.health import database_ok

pytestmark = pytest.mark.integration
URL = Settings().database_url

AS_OF = """SELECT version_label FROM document_versions
 WHERE doc_id = 'SYN-POL-OUT' AND effective_from <= %s
   AND (effective_to IS NULL OR effective_to > %s)"""


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    if not database_ok(URL):
        pytest.skip("Postgres not running")
    with psycopg.connect(URL) as c:
        c.execute(
            """DELETE FROM chunks WHERE version_id IN (
                 SELECT version_id FROM document_versions WHERE doc_id = 'SYN-POL-OUT'
               )"""
        )
        c.execute("DELETE FROM document_versions WHERE doc_id = 'SYN-POL-OUT'")
        c.execute("DELETE FROM documents WHERE doc_id = 'SYN-POL-OUT'")
        c.execute(
            "INSERT INTO documents (doc_id, sector, title, authority, language, source_url) VALUES "
            "('SYN-POL-OUT','banking','Outsourcing policy','SYNTHETIC','en',NULL)"
        )
        c.execute(
            "INSERT INTO document_versions "
            "(doc_id, version_label, effective_from, effective_to, content_sha256) VALUES "
            "('SYN-POL-OUT','1.0','2022-03-01','2025-01-01','a'),"
            "('SYN-POL-OUT','2.1','2025-01-01',NULL,'b')"
        )
        yield c
        c.rollback()


@pytest.mark.parametrize(
    ("as_of", "expected"), [("2024-06-01", "1.0"), ("2025-01-01", "2.1"), ("2026-10-29", "2.1")]
)
def test_as_of_returns_exactly_one_version(
    conn: psycopg.Connection, as_of: str, expected: str
) -> None:
    rows = conn.execute(AS_OF, (as_of, as_of)).fetchall()
    assert rows == [(expected,)]


def test_version_cannot_end_before_it_starts(conn: psycopg.Connection) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute(
            "INSERT INTO document_versions "
            "(doc_id, version_label, effective_from, effective_to, content_sha256) "
            "VALUES ('SYN-POL-OUT','9','2025-01-01','2024-01-01','z')"
        )


def test_dutch_full_text_uses_stemming(conn: psycopg.Connection) -> None:
    conn.execute(
        "INSERT INTO chunks (chunk_id, version_id, ordinal, content) SELECT 'c1', "
        "version_id, 0, 'De uitbestedingen worden beoordeeld' FROM document_versions "
        "WHERE version_label = '2.1'"
    )
    row = conn.execute(
        "SELECT tsv_nl @@ to_tsquery('dutch', 'uitbesteding') FROM chunks WHERE chunk_id = 'c1'"
    ).fetchone()
    assert row == (True,)
