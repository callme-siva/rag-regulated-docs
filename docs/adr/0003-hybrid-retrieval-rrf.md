# ADR-0003: Hybrid retrieval with Reciprocal Rank Fusion

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Questions mix meaning ("who approves outsourcing?") and exact terms ("DORA Art. 28", "CTRL-PRIV-07", equipment codes in telecom).

## Problem
Neither dense nor keyword search alone handles both.

## Options considered
1. Dense vector search only.
2. Keyword (full-text) search only.
3. Both, combined by weighted score sum.
4. Both, combined by Reciprocal Rank Fusion (RRF).

## Decision
Option 4: run keyword and vector search (both inside the security filter, ADR-0002), fuse with RRF.

## Reasons
- Dense search handles paraphrase and cross-language queries (spot check: bge-m3 found Dutch passages from English questions, 5/5 top-1 on a small spot check).
- Keyword search catches exact identifiers that embeddings blur.
- RRF uses ranks, so the different score scales of cosine similarity and `ts_rank` need no calibration.

## Trade-offs
- Two searches per query.
- Published research (2026) shows that higher recall from fusion does not always improve end-to-end answers, because reranking and context limits can drop the extra candidates.

## Evidence plan
Measured: dense vs keyword vs hybrid on the development set; decision by end-to-end metrics, not recall alone.

## Revisit when
Experiments show one method alone is as good end-to-end.
