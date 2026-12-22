# Retrieval Experiments Report (Stage 5)

> **Note:** Smoke run on 16 seed questions; not a baseline. Baseline evaluation follows in Stage 6 on ≥ 60 questions.

- **Date:** 2026-10-30
- **Evaluated Queries:** 16
- **Embedding Model:** bge-m3
- **Run Mode:** local

## 1. Comparison Summary

| Mode | Recall@5 | Recall@10 | MRR | nDCG@10 | Version Safety | Version Recall |
|---|---|---|---|---|---|---|
| Keyword Only (OR tsquery) | 0.8125 | 0.8125 | 0.8021 | 0.7812 | 100.0% | 83.3% |
| Vector Only | 1.0000 | 1.0000 | 0.9271 | 0.9457 | 100.0% | 100.0% |
| **Hybrid RRF (k=60)** | **1.0000** | **1.0000** | **0.8688** | **0.9015** | **100.0%** | **100.0%** |
| Without As-Of Filter | 0.9688 | 0.9688 | 0.8688 | 0.8774 | 0.0% | 100.0% |

## 2. Key Findings

1. **Keyword search (OR tsquery)** matches natural language queries and exact identifiers (e.g. GDPR, DORA, article numbers).
2. **Mode Comparison (R8)**: Vector Only achieves highest reciprocal rank (0.9271) among configured modes. Hybrid on this smoke run: Recall@5 1.0000 (equal to vector-only 1.0000); MRR 0.8688 (below vector-only 0.9271); nDCG@10 0.9015 (below vector-only 0.9457).
3. **As-of filtering impact on version correctness (R10)**: Version safety is 100.0% under as-of filtering, but drops to 0.0% without as-of filtering because future acts and superseded policy versions displace the version in force.
4. **Structured vs Recursive Chunking**: not run. Structured chunking was selected upfront (ADR-0004) to preserve article boundaries and statutory citations; recursive comparison not run.

## 3. Reranker Decision (ADR-0009)

- **Status:** not run: deferred; PyTorch dependency weight
- **Measurement:** Dev laptop: Apple M4 16GB. Measured via `vm_stat`: available RAM 2974.0 MB (free: 91.8 MB, inactive/cached: 2882.2 MB) next to Colima and Ollama.
- **Decision:** Hybrid RRF provides strong retrieval without introducing heavy cross-encoder models into local memory.
