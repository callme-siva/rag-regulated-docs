# ADR-0010: Time-aware versions and source authority

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Policies and laws change. "What applies now?" and "What applied on 1 March 2025?" can have different correct answers. Official law, internal policy and our own mappings carry different authority.

## Problem
How to make the system select the right version and the right authority every time.

## Options considered
1. Always use the newest version.
2. Let the model pick between versions in the context.
3. Deterministic SQL filter on validity dates plus a fixed authority label.

## Decision
Option 3.
- Validity: `effective_from <= as_of AND (effective_to IS NULL OR effective_to > as_of)`.
- `as_of` = explicit field, else a date detected in the question, else today.
- Authority: OFFICIAL > SYNTHETIC policy > MAPPING. A policy stricter than the law is not a conflict. Weaker or contradicting policy is flagged with both sources shown.
- Missing or contradictory dates are flagged, never guessed.

## Reasons
- **Evidence:** for "who approves outsourcing?", bge-m3 ranked the outdated v1.0 policy above the current v2.1 for both Dutch and English queries. Near-identical versions can't be separated by similarity, so a date filter must decide.
- Real case available: Regulation (EU) 2026/1744 amended the AI Act's application dates from 27 July 2026. The same question has different correct answers before and after that date.
- The model explains conflicts; it never decides which source wins.

## Trade-offs
Requires reliable date metadata; ingestion rejects OFFICIAL documents without it.

## Revisit when
A sector needs authority rules that a fixed ranking cannot express.
