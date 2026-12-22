# ADR-0001: Modular monolith with separate processes

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
One developer builds and explains the whole system. The work splits into ingestion (slow, bursty), queries (latency-sensitive) and a UI.

## Problem
How to keep clear boundaries and independent scaling without the cost of a distributed system.

## Options considered
1. Microservices per responsibility.
2. One process doing everything.
3. One codebase with module boundaries, run as separate processes (api, worker, ui).

## Decision
Option 3. Modules: `api`, `ingestion`, `parsing`, `chunking`, `retrieval`, `generation`, `guards`, `providers`, `db`, `evaluation`, `observability`, `sectors/*`. Processes: `api`, `worker`, `ui`.

## Reasons
- Ingestion and queries scale separately without network contracts between services.
- One repository, one test suite, one deployment to explain.
- Module boundaries keep the option to split later.

## Trade-offs
- Shared database means shared failure domain.
- Discipline needed to keep imports one-directional (checked by an import-lint test).

## Security and operational consequences
One deployment unit to secure. Worker failure does not stop queries.

## Revisit when
A module needs scaling or isolation that separate processes cannot provide, shown by measurement.
