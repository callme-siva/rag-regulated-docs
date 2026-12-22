# ADR-0007: Provider interfaces and run modes

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
The system must work with no API key, optionally use a hosted model, and never turn a provider failure into a fake answer.

## Problem
How to support local and hosted models behind one contract.

## Options considered
1. Hard-code one provider.
2. Mock provider for no-key mode.
3. Separate `LLMProvider` and `EmbeddingProvider` interfaces with Ollama (default), Claude (optional) and mock (tests only).

## Decision
Option 3.
- **Local private mode:** LLM and embeddings via Ollama on `127.0.0.1`.
- **Hosted mode:** Claude for generation when explicitly configured; embeddings stay local.
- **Mock:** automated tests only, never presented as a model.
- Free hosted provider: deferred.

## Reasons
- Real local answers make the no-key demo meaningful; a mock cannot show retrieval or grounding quality.
- Embeddings stay local in both modes, so switching the LLM never needs re-indexing.
- Claude gives a quality reference to measure what local mode costs.

## Evidence
Ollama 0.40.13 installed from the official release (checksum verified), listening on 127.0.0.1 only. See `docs/model-measurements.md`.

## Trade-offs
Three adapters to keep in contract; Ollama API changes must be tracked (pinned version).

## Security and operational consequences
Hosted mode sends prompt context to the provider; documented in `data-flow-and-storage.md`. Failure rules as listed above.0 §7.5.

## Revisit when
A clear need for a cheap hosted demo appears (then SYNTHETIC documents only, explicit opt-in).
