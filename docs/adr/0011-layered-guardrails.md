# ADR-0011: Layered guardrails in own code

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Banking content needs protection against leaks, invented citations, prompt injection and unsupported claims.

## Problem
Where safety decisions are made and how each is proven.

## Options considered
1. Rely on the model's instructions.
2. A guardrail framework (NeMo Guardrails, Guardrails AI) as the main mechanism.
3. Layers G1-G9 in own code, each with tests; libraries only as helpers (e.g. Presidio candidate for PII).

## Decision
Option 3. Security boundaries (G4 permissions, G5 versions, G6 citation validity) are code and SQL. Model-based checks (G7 support) are quality layers, not security boundaries.

## Reasons
- **Evidence:** the model's own `abstain` flag is unreliable. qwen3.5:9b wrote "the passages do not say who" but set `abstain: false`. gemma3:4b set `abstain: true` while answering, and cited the injection passage as a source. Abstention and citation acceptance must therefore be decided by code.
- Each layer is small enough to test and explain.

## Trade-offs
- Pattern-based PII and injection detection can miss cases or over-redact (documented as known limits).
- More own code.

## Security and operational consequences
"100%" on the safety suite means the defined tests passed, with coverage and known gaps reported; it never means "secure".

## Revisit when
A test category repeatedly fails and a maintained library would close the gap.
