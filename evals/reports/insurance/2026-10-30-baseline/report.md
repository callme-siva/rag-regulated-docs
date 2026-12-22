# Insurance Baseline Evaluation Report · 2026-10-30

- Model: qwen3.5:4b
- Embeddings: bge-m3
- Chunk strategy: structured
- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k 10
- Pipeline: POST /ask via TestClient (shipped code path)
- Dataset: dev set, 42 questions
- `evals/datasets/insurance/dev/insurance_dev_v1.jsonl` sha256 `a1b4b19fae46e17337d7e5db76014e1a3b8a9261cf7df494f6002ab3730a5275`

## Summary

| Metric | Measured value |
|---|---|
| Cases passing all deterministic checks | 39/42 (92.9%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 95.2% |
| Conflict flag correct | 97.6% |
| Answer points covered, strict (21/38 answerable cases have all points) | 55.3% |
| Model-proposed claims rejected by the validator (72 proposed) | 6.9% |
| Mean Recall@5 (documents) | 0.9231 |
| Mean Recall@10 (documents) | 0.9231 |
| Mean MRR | 0.7466 |
| Mean nDCG@10 | 0.7791 |

Rejected proposed claims by reason: `no_citation` 1, `overridden_clause` 2, `unknown_chunk` 2.
The post-validation invariant is 100% by construction when the validator works; the
proposed-claim rejection rate is what measures the model.

## Judge calibration

_Not evaluated in this run._

## Failures (18)

Each cause is generated from the pipeline trace.

- `ik-002` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1; model proposed 1 claims.
- `ik-003` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1, SYN-INS-HC-E12@3; model proposed 1 claims.
- `ik-005` failed points_covered. Cause: expected docs: SYN-INS-HC-E12@3, SYN-INS-HC-E15 not retrieved; model proposed 3 claims.
- `ik-006` failed points_covered. Cause: expected docs: SYN-INS-HC-E12@3; model proposed 3 claims.
- `ik-007` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1; model proposed 1 claims.
- `ik-009` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1; model proposed 1 claims.
- `ik-014` failed points_covered. Cause: expected docs: SYN-INS-HC-E12@3, SYN-INS-HC-BASE-NL@2; model proposed 2 claims.
- `ik-015` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE-NL@2; model proposed 2 claims.
- `ik-021` failed points_covered. Cause: expected docs: SYN-INS-HC-IPID@1; model proposed 2 claims.
- `ik-023` failed points_covered. Cause: expected docs: SYN-INS-HC-IPID not retrieved; model proposed 2 claims.
- `ik-031` failed points_covered. Cause: expected docs: OFF-SOLV2-AMD@1; model proposed 3 claims.
- `ik-032` failed points_covered. Cause: expected docs: OFF-SOLV2-AMD@1; model proposed 3 claims.
- `ik-033` failed points_covered. Cause: expected docs: OFF-SOLV2-AMD@1; model proposed 1 claims.
- `ik-034` failed abstain_correct. Cause: expected docs: none; model proposed 1 claims.
- `ik-039` failed points_covered. Cause: expected docs: SYN-INS-HC-E15@4; model proposed 1 claims.
- `ik-040` failed abstain_correct, points_covered. Cause: expected docs: SYN-INS-HC-BASE-NL@1; model proposed 0 claims; abstain reason: no_supported_claims.
- `ik-041` failed conflict_flagged, points_covered. Cause: expected docs: SYN-INS-LEAFLET not retrieved, OFF-IDD@1; model proposed 2 claims; rejected: no_citation x1.
- `ik-042` failed points_covered. Cause: expected docs: SYN-INS-HC-IPID not retrieved, OFF-IDD not retrieved; model proposed 5 claims.
