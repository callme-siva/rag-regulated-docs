"""Integration tests for ingestion pipeline, worker, and document API."""

import io
import json
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app
from knowledgeops.config import Settings
from knowledgeops.db.health import database_ok
from knowledgeops.ingestion.metadata import DocumentMetadata
from knowledgeops.ingestion.worker import claim_job, process_single_job, run_worker_once
from knowledgeops.providers.mock import MockEmbedder

pytestmark = pytest.mark.integration
URL = Settings().database_url


@pytest.fixture
def client() -> TestClient:
    settings = Settings()
    app = create_app(settings)
    return TestClient(app, headers={"X-Demo-User": "document_manager"})


def test_metadata_validation_official_requires_fields() -> None:
    # OFFICIAL requires source_url, celex, retrieved_on, effective_from
    with pytest.raises(ValueError, match="OFFICIAL documents require"):
        DocumentMetadata(
            doc_id="OFF-TEST",
            version="1.0",
            content_label="OFFICIAL",
            title="Test Official",
            effective_from=date(2025, 1, 1),
            source_url=None,  # Missing
            celex=None,  # Missing
        )


def test_document_api_upload_job_and_delete(client: TestClient) -> None:
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    doc_id = "SYN-TEST-TEMP"
    metadata = {
        "doc_id": doc_id,
        "version": "1.0",
        "content_label": "SYNTHETIC",
        "title": "Temporary Test Policy",
        "sector": "banking",
        "language": "en",
        "effective_from": "2025-01-01",
        "allowed_roles": ["employee"],
    }

    content = b"# Temporary Test Policy\n\n1. This is a temporary rule for testing."
    files = {"file": ("temp.md", io.BytesIO(content), "text/markdown")}
    data = {"metadata": json.dumps(metadata)}

    # 1. POST /documents -> 202
    resp = client.post("/documents", files=files, data=data)
    assert resp.status_code == 202
    job_info = resp.json()
    assert "job_id" in job_info
    job_id = job_info["job_id"]

    # 2. GET /jobs/{id}
    resp_job = client.get(f"/jobs/{job_id}")
    assert resp_job.status_code == 200
    assert resp_job.json()["status"] in {"queued", "running"}

    # 3. Process job with mock embedder
    mock_emb = MockEmbedder(dim=1024)
    run_worker_once(db_url=URL, embedder=mock_emb)

    # 4. Check job done and raw text cleared from payload (F2)
    resp_job_after = client.get(f"/jobs/{job_id}")
    assert resp_job_after.status_code == 200
    assert resp_job_after.json()["status"] == "done"
    with psycopg.connect(URL) as conn:
        payload_row = conn.execute(
            "SELECT payload FROM jobs WHERE job_id = %s", (job_id,)
        ).fetchone()[0]
        assert "raw_content" not in payload_row
        assert "text" not in payload_row

    # 5. Check database has chunks
    with psycopg.connect(URL) as conn:
        chunk_count = conn.execute(
            "SELECT count(*) FROM chunks WHERE chunk_id LIKE %s", (f"{doc_id}%",)
        ).fetchone()[0]
        assert chunk_count > 0

    # 6. DELETE /documents/{doc_id}
    resp_del = client.delete(f"/documents/{doc_id}")
    assert resp_del.status_code == 200
    assert resp_del.json()["deleted"] == doc_id

    # 7. Check database has 0 chunks, 0 documents, and 0 jobs for doc_id
    with psycopg.connect(URL) as conn:
        doc_count = conn.execute(
            "SELECT count(*) FROM documents WHERE doc_id = %s", (doc_id,)
        ).fetchone()[0]
        assert doc_count == 0
        chunk_count_after = conn.execute(
            "SELECT count(*) FROM chunks WHERE chunk_id LIKE %s", (f"{doc_id}%",)
        ).fetchone()[0]
        assert chunk_count_after == 0
        # verify no surviving job payloads reference doc_id
        surviving_jobs = conn.execute(
            "SELECT count(*) FROM jobs WHERE payload->'metadata'->>'doc_id' = %s", (doc_id,)
        ).fetchone()[0]
        assert surviving_jobs == 0


def test_worker_claim_atomic_two_connections() -> None:
    """F1: Ensure two concurrent connections cannot claim the same job."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    # Insert a single test job
    payload = {"test": "atomic_claim"}
    with psycopg.connect(URL, autocommit=True) as conn:
        cur = conn.execute(
            """INSERT INTO jobs (kind, payload, status)
               VALUES ('test_claim', %s, 'queued')
               RETURNING job_id""",
            (json.dumps(payload),),
        )
        test_job_id = cur.fetchone()[0]

    try:
        # Open two separate connections
        with (
            psycopg.connect(URL, autocommit=True) as conn_a,
            psycopg.connect(URL, autocommit=True) as conn_b,
        ):
            claim_a = claim_job(conn_a)
            claim_b = claim_job(conn_b)

            assert claim_a is not None, "Connection A should have claimed the queued job"
            assert claim_a[0] == test_job_id
            # Connection B should get None because the job is locked / running
            assert claim_b is None, "Connection B should not be able to claim the same job"
    finally:
        with psycopg.connect(URL, autocommit=True) as conn:
            conn.execute("DELETE FROM jobs WHERE job_id = %s", (test_job_id,))


def test_reingest_fewer_chunks_deletes_stale_chunks() -> None:
    """F3: Re-ingesting a version with fewer chunks deletes stale chunks."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    doc_id = "SYN-TEST-F3"
    version = "1.0"
    mock_emb = MockEmbedder(dim=1024)

    # 1. Ingest document with 3 paragraphs -> 3 chunks
    text_3 = "# F3 Policy\n\n1. First paragraph.\n\n2. Second paragraph.\n\n3. Third paragraph."
    payload_1 = {
        "metadata": {
            "doc_id": doc_id,
            "version": version,
            "content_label": "SYNTHETIC",
            "title": "F3 Test Policy",
            "sector": "banking",
            "language": "en",
            "effective_from": "2025-01-01",
            "allowed_roles": ["employee"],
        },
        "text": text_3,
        "filename": "f3_test.md",
        "chunk_strategy": "structured",
    }

    with psycopg.connect(URL, autocommit=True) as conn:
        process_single_job(conn, 999901, payload_1, embedder=mock_emb)

        # Verify 3 chunks exist
        count_1 = conn.execute(
            "SELECT count(*) FROM chunks WHERE chunk_id LIKE %s", (f"{doc_id}@{version}%",)
        ).fetchone()[0]
        assert count_1 == 3

    # 2. Re-ingest same doc and version with only 2 paragraphs -> 2 chunks
    text_2 = "# F3 Policy\n\n1. First paragraph.\n\n2. Second paragraph modified."
    payload_2 = {
        "metadata": {
            "doc_id": doc_id,
            "version": version,
            "content_label": "SYNTHETIC",
            "title": "F3 Test Policy",
            "sector": "banking",
            "language": "en",
            "effective_from": "2025-01-01",
            "allowed_roles": ["employee"],
        },
        "text": text_2,
        "filename": "f3_test.md",
        "chunk_strategy": "structured",
    }

    with psycopg.connect(URL, autocommit=True) as conn:
        process_single_job(conn, 999902, payload_2, embedder=mock_emb)

        # Verify exactly 2 chunks exist (stale chunk 3 deleted)
        count_2 = conn.execute(
            "SELECT count(*) FROM chunks WHERE chunk_id LIKE %s", (f"{doc_id}@{version}%",)
        ).fetchone()[0]
        assert count_2 == 2

        # Clean up test document
        conn.execute(
            """DELETE FROM chunks WHERE version_id IN (
                 SELECT version_id FROM document_versions WHERE doc_id = %s
               )""",
            (doc_id,),
        )
        conn.execute("DELETE FROM document_versions WHERE doc_id = %s", (doc_id,))
        conn.execute("DELETE FROM documents WHERE doc_id = %s", (doc_id,))
        conn.execute("DELETE FROM audit_log WHERE doc_id = %s", (doc_id,))


def test_retry_backoff_honors_next_attempt_at() -> None:
    """F4: Jobs with next_attempt_at in the future are not claimed."""
    if not database_ok(URL):
        pytest.skip("Postgres not running")

    payload = {"test": "backoff"}
    with psycopg.connect(URL, autocommit=True) as conn:
        # Insert a job scheduled 1 hour in the future
        cur = conn.execute(
            """INSERT INTO jobs (kind, payload, status, next_attempt_at)
               VALUES ('test_backoff', %s, 'queued', now() + interval '1 hour')
               RETURNING job_id""",
            (json.dumps(payload),),
        )
        job_id = cur.fetchone()[0]

    try:
        with psycopg.connect(URL, autocommit=True) as conn:
            claimed = claim_job(conn)
            # The job should not be claimed because next_attempt_at > now()
            if claimed:
                assert claimed[0] != job_id
    finally:
        with psycopg.connect(URL, autocommit=True) as conn:
            conn.execute("DELETE FROM jobs WHERE job_id = %s", (job_id,))
