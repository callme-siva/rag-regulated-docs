# Data Flow and Storage Architecture

This document describes all storage locations, data lifecycles, and the exact reach of deletion operations across `rag-regulated-docs`.

## 1. Data Flow Overview

```mermaid
flowchart TD
    User([User / API Client]) -->|POST /ask| API[FastAPI Gateway]
    API -->|1. Validate & Redact PII| PII[PII Redactor G2]
    PII -->|2. Injection Screen| Screen[Injection Screener G3]
    Screen -->|3. Embed Query| Embedder[Ollama bge-m3]
    Embedder -->|Vector| DB[(PostgreSQL 17 + pgvector)]
    DB -->|4. SQL Filtered Search| DB
    DB -->|Candidate Chunks| Retriever[Retriever RRF Fusion]
    Retriever -->|Top Passages| Generator[Generator Context Builder]
    Generator -->|Wrapped Prompt| LLM[Ollama qwen3.5:4b]
    LLM -->|Structured JSON Claims| Citations[Citation Validator G6]
    Citations -->|Valid Claims| Policy[Output Policy G9]
    Policy -->|Final Response| User

    Admin([Admin / Ingest]) -->|POST /documents| Ingest[Ingestion Pipeline]
    Ingest -->|Raw File| Store[(data/)]
    Ingest -->|Record Job| Jobs[(jobs Table)]
    Ingest -->|Chunks & Embeddings| DB
```

## 2. Storage Locations

| Storage component | Medium | Contents | Retention (as implemented) |
|---|---|---|---|
| PostgreSQL `documents` | table | Document metadata (`doc_id`, `sector`, `authority`, `language`) | Until `DELETE /documents/{doc_id}` |
| PostgreSQL `document_versions` | table | Versions, validity dates (`effective_from`, `effective_to`, `applies_from`), `allowed_roles` | Until document deletion |
| PostgreSQL `chunks` | table | Chunk text, heading path, page, `tsv_en`, `tsv_nl` | Until document deletion |
| PostgreSQL `chunks.embedding` | pgvector column | 1024-dimensional `bge-m3` vectors | Deleted with its chunk row |
| PostgreSQL `jobs` | table | Ingestion jobs: status and payload metadata (`payload.metadata.doc_id`) | Until document deletion. Payloads are not scrubbed when a job completes (see Known gaps) |
| PostgreSQL `audit_log` | table | Events such as `document_deleted` with the deleted row count | Kept; holds ids and counts, no document text |
| Application logs | stdout, JSON lines (`logging_setup.py`) | Message text, ids and counts | Whatever the process manager keeps; the app writes no log files. Questions are redacted before logging (`test_pii_never_reaches_the_model_or_the_logs`) |
| Local files `data/official/` | disk | Cached EUR-Lex texts | Permanent local cache (public texts) |
| Process memory | RAM | Prompts, embeddings and answers during a request | Dropped when the request or process ends |

## 3. What deletion reaches

`DELETE /documents/{doc_id}` (`src/knowledgeops/api/app.py`) runs one transaction that deletes the
document's `chunks` (with their embeddings and tsvectors), its `document_versions`, its `documents`
row and its ingestion `jobs` (`payload->'metadata'->>'doc_id'`), and writes a `document_deleted`
row to `audit_log`. Index entries go with the deleted rows.

This is tested, not assumed: `test_deleted_document_is_gone_everywhere` ingests a document,
deletes it, checks that `documents`, `document_versions`, `chunks` and `jobs` hold no row for it,
and checks that a model citing one of its old chunk ids gets an empty answer.

## 4. Known gaps

- Job payloads stay in `jobs` after a job completes; they are removed only when the document is
  deleted.
- Log retention is outside the application (stdout); a deployment must set it.
- `audit_log` keeps deletion events (ids and counts) after the document is gone, by design.
