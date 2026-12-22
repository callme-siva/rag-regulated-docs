# ADR-0005: Ingestion queue in PostgreSQL, not Celery

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Ingestion must be durable, retryable and must not run inside API requests. v1 runs on one laptop.

## Problem
Which job mechanism gives durability and safe concurrency with the least infrastructure.

## Options considered
1. Process inside the upload request.
2. Celery with Redis or RabbitMQ.
3. A Postgres `ingestion_job` table; workers claim jobs with `SELECT ... FOR UPDATE SKIP LOCKED`.

## Decision
Option 3.

## Reasons
- Job state and document state change in the same transaction, so no job is lost between "row committed" and "message published" (no outbox needed).
- `SKIP LOCKED` lets several workers run safely without a broker.
- One fewer service to run, secure and explain.

## Trade-offs
- Polling adds small latency; no built-in scheduling, routing or rate limiting.
- Throughput is limited by the database, which is acceptable at v1 scale.

## Revisit when
Measured ingestion throughput needs more than a few workers, or scheduling features are required.
