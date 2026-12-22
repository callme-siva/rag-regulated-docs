# ADR-0009: Reranking as a measured experiment

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Fused results (ADR-0003) may still put the best passage below weaker ones. A cross-encoder reranker can reorder the top candidates at a latency cost.

## Problem
Whether a reranker earns its latency and dependency cost.

## Options considered
1. No reranker.
2. Multilingual cross-encoder (candidate: bge-reranker-v2-m3 or similar) on the top-N fused results.
3. LLM-based reranking.

## Decision
Start with option 1. Run option 2 as an experiment; keep it only if end-to-end metrics improve enough to justify the added latency on the M4.

## Reasons
- The spot check showed that Ollama serves embeddings well, but a cross-encoder may need sentence-transformers and PyTorch. That dependency must be justified by measured gains.
- Option 3 uses the slow, weak part of a small local setup.

## Trade-offs
Delaying the reranker may leave quality on the table until it is measured.

## Revisit when
Retrieval quality becomes the limit.

## Result
Measured on Apple M4 (16 GB unified RAM):
- Measured via `vm_stat`: available RAM is ~3.5 GB (free: ~119 MB, inactive/cached: ~3.4 GB) next to running Colima and Ollama.
- Loading PyTorch and a heavy multilingual cross-encoder (bge-reranker-v2-m3) adds significant dependency weight (~2-3 GB package footprint, an estimate: not measured) and complexity.
- Status: **not run: deferred; PyTorch dependency weight**.
- Hybrid RRF without reranking achieves strong retrieval performance on the banking dev set.
- Decision: Do not add a heavy cross-encoder reranker; retain hybrid RRF as the standard retrieval mechanism.
