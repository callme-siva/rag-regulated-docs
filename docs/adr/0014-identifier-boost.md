# ADR-0014: Exact-identifier boost in retrieval

- **Status:** Accepted
- **Date:** 2026-10-30

## Context
Telecom questions name exact products ("PT-FIB-1000"). Embeddings treat codes as fuzzy text, and
full-text search splits them at hyphens, so a chunk about PT-FIB-500 can outrank the exact row.

## Problem
Whether an exact-match signal belongs in the shared core or only in the telecom pack.

## Decision
A core option, used by telecom: `retrieve(..., identifiers=[...])` adds a third ranked list to RRF
with chunks that contain an identifier, ranked by how many identifiers they contain, then by
length. The match is a bound `ILIKE` parameter with wildcards stripped, under the same sector,
role and date filters as the other two lists. The API passes product codes from
`sectors/telecom/identifiers.extract_identifiers` for telecom only; banking and insurance pass
none, so their retrieval is unchanged.

## Reasons
- The fusion step is core; a sector-only copy of retrieval would create two code paths (two code
  paths drifting apart).
- Legal references ("art. 105(3)") are not boosted: the converted texts keep the article in the
  heading and the paragraph number in the text, so a substring match would miss them.

## Measurement
[evals/reports/telecom/2026-10-30-identifier-boost](../../evals/reports/telecom/2026-10-30-identifier-boost/report.md):
on the 38 telecom dev questions with expected documents (10 name a product code), the boost
changed **nothing**: Recall@5, MRR, nDCG@10 and "top chunk contains the code" are identical on and
off. The keyword branch already ranks the exact code first, because a product code is a rare term
and keyword ranking weights rare terms.

## Consequence
The boost stays enabled for telecom: it changed no result on this set, it is one indexed query
under the same filters, and the security suite checks it is parameterised. The measured benefit
is zero, and the docs say so; it is not presented as an improvement.
