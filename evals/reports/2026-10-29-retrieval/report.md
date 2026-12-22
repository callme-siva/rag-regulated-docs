# Retrieval Experiments Report (Stage 5)

> **Note:** Smoke run on 16 seed questions; not a baseline. Baseline evaluation follows in Stage 6 on ≥ 60 questions.

- **Date:** 2026-10-29
- **Evaluated Queries:** 16
- **Embedding Model:** bge-m3
- **Run Mode:** local

## 1. Comparison Summary

| Mode | Recall@5 | Recall@10 | MRR | nDCG@10 | Version Safety | Version Recall |
|---|---|---|---|---|---|---|
| Keyword Only (OR tsquery) | 0.5625 | 0.5625 | 0.5833 | 0.5454 | 100.0% | 66.7% |
| Vector Only | 1.0000 | 1.0000 | 0.9271 | 0.9457 | 100.0% | 100.0% |
| **Hybrid RRF (k=60)** | **0.9062** | **0.9062** | **0.7333** | **0.7587** | **100.0%** | **66.7%** |
| Without As-Of Filter | 0.9375 | 0.9375 | 0.7052 | 0.7625 | 33.3% | 66.7% |

## 2. Key Findings

1. **Keyword search (OR tsquery)** matches natural language queries and exact identifiers (e.g. GDPR, DORA, article numbers).
2. **Mode Comparison (R8)**: Vector Only achieves highest reciprocal rank (0.9271) among configured modes. On this smoke run, hybrid is worse than vector-only; see R9.
3. **As-of filtering impact on version correctness (R10)**: Version safety is 100.0% under as-of filtering, but drops to 33.3% without as-of filtering because future acts and superseded policy versions displace the version in force.
4. **Structured vs Recursive Chunking**: not run. Structured chunking was selected upfront (ADR-0004) to preserve article boundaries and statutory citations; recursive comparison not run.

## 3. Reranker Decision (ADR-0009)

- **Status:** not run: deferred; PyTorch dependency weight
- **Measurement:** Dev laptop: Apple M4 16GB. Measured via `vm_stat`: available RAM 2785.2 MB (free: 81.1 MB, inactive/cached: 2704.1 MB) next to Colima and Ollama.
- **Decision:** Hybrid RRF provides strong retrieval without introducing heavy cross-encoder models into local memory.
