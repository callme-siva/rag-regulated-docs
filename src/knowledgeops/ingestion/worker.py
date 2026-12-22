"""Ingestion worker with FOR UPDATE SKIP LOCKED and idempotent chunk writes."""

import hashlib
import json
import logging
from typing import Any

import psycopg

from knowledgeops.chunking.recursive import chunk_recursive
from knowledgeops.chunking.structured import chunk_structured
from knowledgeops.config import get_settings
from knowledgeops.ingestion.clauses import parse_clause_tags
from knowledgeops.ingestion.metadata import DocumentMetadata
from knowledgeops.parsing.parser import parse_document
from knowledgeops.providers.base import EmbeddingProvider, ProviderError
from knowledgeops.providers.registry import get_embedder

logger = logging.getLogger(__name__)


def _embedding_text(heading_path: tuple[str, ...], content: str) -> str:
    path = " > ".join(h for h in heading_path if not h.isdigit())
    return f"{path}\n\n{content}" if path else content


def process_single_job(
    conn: psycopg.Connection,
    job_id: int,
    payload: dict[str, Any],
    embedder: EmbeddingProvider | None = None,
) -> bool:
    """Process a single claimed ingestion job. Returns True if succeeded, False if failed."""
    if embedder is None:
        embedder = get_embedder()

    metadata_raw = payload.get("metadata", {})
    text_content = payload.get("text")
    raw_content = payload.get("raw_content")  # hex-encoded or string
    filename = payload.get("filename", "document.txt")
    chunk_strategy = payload.get("chunk_strategy", "structured")

    # 1. Parse content if text is not already provided
    if text_content is None and raw_content is not None:
        raw_bytes = bytes.fromhex(raw_content) if isinstance(raw_content, str) else raw_content
        parsed = parse_document(raw_bytes, filename)
        if not parsed.success:
            conn.execute(
                """UPDATE jobs SET status = 'failed', last_error = %s, updated_at = now()
                   WHERE job_id = %s""",
                (parsed.failure_reason or "parse_failed", job_id),
            )
            conn.execute(
                """INSERT INTO audit_log (event_type, details)
                   VALUES ('ingestion_failed', %s)""",
                (json.dumps({"job_id": job_id, "reason": parsed.failure_reason}),),
            )
            conn.commit()
            return False
        text_content = parsed.text

    if not text_content or not text_content.strip():
        conn.execute(
            """UPDATE jobs SET status = 'failed', last_error = 'empty_text', updated_at = now()
               WHERE job_id = %s""",
            (job_id,),
        )
        conn.commit()
        return False

    # 2. Validate metadata
    try:
        meta = DocumentMetadata(**metadata_raw)
    except Exception as e:
        conn.execute(
            """UPDATE jobs SET status = 'failed', last_error = %s, updated_at = now()
               WHERE job_id = %s""",
            (f"metadata_validation_error: {e}", job_id),
        )
        conn.commit()
        return False

    # 3. Chunk text
    if chunk_strategy == "recursive":
        chunks = chunk_recursive(text_content, meta.doc_id, meta.version)
    else:
        chunks = chunk_structured(text_content, meta.doc_id, meta.version)

    # 4. Generate embeddings in batches of 16
    # The heading path goes in front of the text that is embedded (not of the stored text):
    # a list under "What is not insured?" must be findable as "exclusions".
    chunk_contents = [_embedding_text(c.heading_path, c.content) for c in chunks]
    embeddings: list[list[float]] = []
    batch_size = 16

    try:
        for i in range(0, len(chunk_contents), batch_size):
            batch = chunk_contents[i : i + batch_size]
            embeddings.extend(embedder.embed(batch))
    except ProviderError as e:
        raise e  # Will be caught as transient error by runner

    # 5. Calculate sha256
    content_sha256 = hashlib.sha256(text_content.encode("utf-8")).hexdigest()

    # 6. Database transaction for document, version, chunks, superseding, and audit_log
    with conn.transaction():
        # Upsert document
        conn.execute(
            """
            INSERT INTO documents (
                doc_id, sector, title, authority, language, source_url, content_label
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (doc_id) DO UPDATE SET
                sector = EXCLUDED.sector,
                title = EXCLUDED.title,
                authority = EXCLUDED.authority,
                language = EXCLUDED.language,
                source_url = EXCLUDED.source_url,
                content_label = EXCLUDED.content_label
            """,
            (
                meta.doc_id,
                meta.sector,
                meta.title,
                meta.content_label,
                meta.language,
                meta.source_url,
                meta.content_label,
            ),
        )

        # Upsert document_versions
        cur = conn.execute(
            """
            INSERT INTO document_versions (
                doc_id, version_label, effective_from, effective_to, applies_from,
                content_sha256, allowed_roles, publication_date, supersedes, status,
                kind, precedence, scope, policy, incident, published
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'READY', %s, %s, %s, %s, %s, %s)
            ON CONFLICT (doc_id, version_label) DO UPDATE SET
                effective_from = EXCLUDED.effective_from,
                effective_to = EXCLUDED.effective_to,
                applies_from = EXCLUDED.applies_from,
                content_sha256 = EXCLUDED.content_sha256,
                allowed_roles = EXCLUDED.allowed_roles,
                publication_date = EXCLUDED.publication_date,
                supersedes = EXCLUDED.supersedes,
                status = 'READY',
                kind = EXCLUDED.kind,
                precedence = EXCLUDED.precedence,
                scope = EXCLUDED.scope,
                policy = EXCLUDED.policy,
                incident = EXCLUDED.incident,
                published = EXCLUDED.published
            RETURNING version_id
            """,
            (
                meta.doc_id,
                meta.version,
                meta.effective_from,
                meta.effective_to,
                meta.applies_from,
                content_sha256,
                meta.allowed_roles,
                meta.publication_date,
                meta.supersedes,
                meta.kind,
                meta.precedence,
                meta.scope,
                meta.policy,
                meta.incident,
                meta.published,
            ),
        )
        row = cur.fetchone()
        assert row is not None
        version_id = row[0]

        # Handle superseding previous versions if effective_to is not set
        conn.execute(
            """
            UPDATE document_versions
            SET effective_to = %s
            WHERE doc_id = %s
              AND version_label != %s
              AND effective_to IS NULL
              AND effective_from < %s
            """,
            (meta.effective_from, meta.doc_id, meta.version, meta.effective_from),
        )

        # Insert chunks (idempotent ON CONFLICT)
        for chunk, emb in zip(chunks, embeddings, strict=True):
            # Format vector as string for pgvector '[0.1, 0.2, ...]'
            emb_str = f"[{','.join(str(x) for x in emb)}]"
            conn.execute(
                """
                INSERT INTO chunks (
                    chunk_id, version_id, ordinal, heading_path,
                    content, embedding, embedding_model, page
                )
                VALUES (%s, %s, %s, %s, %s, %s::vector, %s, %s)
                ON CONFLICT (chunk_id) DO UPDATE SET
                    heading_path = EXCLUDED.heading_path,
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    embedding_model = EXCLUDED.embedding_model,
                    page = EXCLUDED.page
                """,
                (
                    chunk.chunk_id,
                    version_id,
                    chunk.ordinal,
                    list(chunk.heading_path),
                    chunk.content,
                    emb_str,
                    embedder.model,
                    None,
                ),
            )

        # Delete stale chunks for this version not in the new ID list (F3: idempotency)
        new_chunk_ids = [c.chunk_id for c in chunks]
        if new_chunk_ids:
            conn.execute(
                """
                DELETE FROM chunks
                WHERE version_id = %s AND chunk_id <> ALL(%s)
                """,
                (version_id, new_chunk_ids),
            )
        else:
            conn.execute(
                "DELETE FROM chunks WHERE version_id = %s",
                (version_id,),
            )

        # Clause tags: one row per clause, pointing at the chunk that carries it.
        # A clause id shared across documents (EN and NL) must keep its topic and effect.
        conn.execute("DELETE FROM clauses WHERE version_id = %s", (version_id,))
        for clause_id, topic, effect in parse_clause_tags(text_content):
            holder = next(
                (c for c in chunks if any(t[0] == clause_id for t in parse_clause_tags(c.content))),
                None,
            )
            if holder is None:
                raise ValueError(f"clause {clause_id} not found in any chunk")
            clash = conn.execute(
                """SELECT topic, effect FROM clauses
                   WHERE clause_id = %s AND (topic <> %s OR effect <> %s)""",
                (clause_id, topic, effect),
            ).fetchone()
            if clash:
                raise ValueError(f"clause {clause_id} disagrees across documents: {clash}")
            conn.execute(
                """INSERT INTO clauses (clause_id, version_id, chunk_id, topic, effect)
                   VALUES (%s, %s, %s, %s, %s)""",
                (clause_id, version_id, holder.chunk_id, topic, effect),
            )

        # Record audit log
        conn.execute(
            """
            INSERT INTO audit_log (event_type, doc_id, version_id, details)
            VALUES ('document_ingested', %s, %s, %s)
            """,
            (
                meta.doc_id,
                version_id,
                json.dumps(
                    {
                        "job_id": job_id,
                        "version": meta.version,
                        "n_chunks": len(chunks),
                        "model": embedder.model,
                    }
                ),
            ),
        )

        # Mark job done and strip raw_content/text from payload to minimize retention (F2)
        conn.execute(
            """
            UPDATE jobs
            SET status = 'done',
                payload = payload - 'raw_content' - 'text',
                updated_at = now()
            WHERE job_id = %s
            """,
            (job_id,),
        )

    return True


def claim_job(conn: psycopg.Connection) -> tuple[int, dict[str, Any], int] | None:
    """Atomically claim a queued job with FOR UPDATE SKIP LOCKED in a single statement (F1).

    Honors next_attempt_at for retry backoff (F4).
    """
    cur = conn.execute(
        """
        UPDATE jobs
        SET status = 'running',
            attempts = attempts + 1,
            updated_at = now()
        WHERE job_id = (
            SELECT job_id
            FROM jobs
            WHERE status = 'queued'
              AND (next_attempt_at IS NULL OR next_attempt_at <= now())
            ORDER BY created_at
            FOR UPDATE SKIP LOCKED
            LIMIT 1
        )
        RETURNING job_id, payload, attempts
        """
    )
    row = cur.fetchone()
    if not row:
        return None
    return row[0], row[1], row[2]


def run_worker_once(db_url: str | None = None, embedder: EmbeddingProvider | None = None) -> bool:
    """Claim and process one queued job using atomic claim with FOR UPDATE SKIP LOCKED.

    Returns True if a job was found and processed, False if queue was empty.
    """
    url = db_url or get_settings().database_url
    with psycopg.connect(url, autocommit=True) as conn:
        claimed = claim_job(conn)
        if not claimed:
            return False

        job_id, payload, attempts = claimed

        # Process outside the claim cursor
        try:
            process_single_job(conn, job_id, payload, embedder=embedder)
        except ProviderError as e:
            # Transient error: retry with backoff if attempts < 3 (F4)
            if attempts < 3:
                backoff_seconds = (2**attempts) * 5
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'queued',
                        last_error = %s,
                        next_attempt_at = now() + (%s * interval '1 second'),
                        updated_at = now()
                    WHERE job_id = %s
                    """,
                    (f"transient_error: {type(e).__name__}", backoff_seconds, job_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'failed',
                        last_error = %s,
                        updated_at = now()
                    WHERE job_id = %s
                    """,
                    (f"FAILED_TRANSIENT_EXCEEDED: {type(e).__name__}", job_id),
                )
        except Exception as e:
            conn.execute(
                """
                UPDATE jobs
                SET status = 'failed',
                    last_error = %s,
                    updated_at = now()
                WHERE job_id = %s
                """,
                (f"FAILED_PERMANENT: {type(e).__name__}", job_id),
            )

        return True


def run_worker_until_empty(
    db_url: str | None = None, embedder: EmbeddingProvider | None = None
) -> int:
    """Run worker until all queued jobs are processed. Returns count of processed jobs."""
    count = 0
    while run_worker_once(db_url=db_url, embedder=embedder):
        count += 1
    return count
