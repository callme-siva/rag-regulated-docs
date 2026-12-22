# ADR-0002: PostgreSQL + pgvector for vectors, keywords and metadata

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Every query must filter by permission, sector and "as of" date before ranking. The v1 corpus is thousands of chunks, not millions.

## Problem
Where to store vectors, keyword indexes, metadata and permissions so that security filters cannot be skipped.

## Options considered
1. PostgreSQL + pgvector + Postgres full-text search.
2. Qdrant (dedicated vector DB) + Postgres for metadata.
3. Elasticsearch / OpenSearch.
4. Embedded store (Chroma, LanceDB).

## Decision
Option 1.

## Reasons
- Permission, version and as-of filters are relational. Running them in the same SQL query as the vector and keyword search means no code path can return unfiltered results.
- One system to back up, delete from and explain.
- Postgres ships `english` and `dutch` text-search configurations with stemming.
- v1 scale is far below where pgvector needs tuning.
- pgvector Python client is MIT licensed; psycopg 3 is LGPL-3.0 (used as an unmodified library dependency, acceptable).

## Trade-offs
- Fewer built-in hybrid and filtering features than dedicated engines.
- Approximate-index tuning (HNSW parameters) is our responsibility.

## Security and operational consequences
Single store makes deletion propagation and permission checks testable in one place.

## Revisit when
Measured latency or filtering limits appear. One Qdrant comparison on the same eval set is planned.
