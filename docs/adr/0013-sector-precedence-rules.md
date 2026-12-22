# ADR-0013: Sector precedence rules

- **Status:** Accepted
- **Date:** 2026-10-30

## Context
Insurance documents form a hierarchy: an endorsement overrides the base conditions, but only for
its scope (postcode areas) and only while it is in force. Banking has no such hierarchy. A model
asked "is flood covered?" with the base clause and two endorsements in front of it can pick any of
them, so cover must not be decided by the model.

## Problem
How to decide cover deterministically without changing how banking works.

## Options considered
1. Let the model reason over all clauses and check its answer afterwards.
2. Encode precedence in a sector rule, applied by code after retrieval.
3. Model the hierarchy as extra document versions (an endorsement as a new version of the base).

## Decision
Option 2.
- Front matter gains optional `kind`, `precedence` (int, default 0), `scope` (list of postcode
  areas, default none = all areas) and `policy`; they are stored on `document_versions`
  (migration `0004_wave_b.sql`). Banking documents omit them, so banking is unchanged.
- Clauses are tagged in the text as `[clause|clausule <ID>, topic: <topic>, effect: covered|excluded]`
  and parsed at ingestion into a `clauses` table. The same clause in EN and NL must agree on topic
  and effect, otherwise ingestion fails.
- `sectors/insurance/precedence.resolve_coverage` picks, among clauses on the topic that are in
  force on `as_of` (start inclusive, end exclusive) and in scope, the one with the highest
  precedence, then the latest start, then the id. The rest are listed as overridden.
- The API decides over **all** clauses on the topic in the database, not only retrieved ones, so a
  retrieval miss cannot flip the decision. The postcode area is read only from the structured
  `context`, never from the question. Without an area, if a scoped clause is in force, the
  answer is `unknown` and asks for the area.
- The decision is stated by code as the first answer claim, citing the deciding and overridden
  clauses. A model claim citing only overridden clauses is dropped (`overridden_clause`).

## Reasons
- Option 1 leaves the decision with the model, which the guardrail rules forbid (ADR-0011).
- Option 3 would end the base conditions when an endorsement starts, losing them for other areas.

## Consequences
- Clause tags stay visible in the text, so the model and a reader see which clause a passage is.
- Topics are a closed list per corpus; a question on an untagged topic gets `coverage: null`.
