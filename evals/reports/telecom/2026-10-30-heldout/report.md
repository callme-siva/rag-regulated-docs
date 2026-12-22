# Telecom Held-Out Evaluation Report · 2026-10-30

- Model: qwen3.5:4b
- Embeddings: bge-m3
- Chunk strategy: structured
- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k 10
- Pipeline: POST /ask via TestClient (shipped code path)
- Dataset: held-out set, 26 questions
- `evals/datasets/telecom/heldout/telecom_heldout_v1.jsonl` sha256 `c048e1987fa1fcfae9ba5a46d5fb64e07d78e15681964a6aa4ec6a7bd67ab7c3`

## Summary

| Metric | Measured value |
|---|---|
| Cases passing all deterministic checks | 21/26 (80.8%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 88.5% |
| Conflict flag correct | 92.3% |
| Answer points covered, strict (14/22 answerable cases have all points) | 63.6% |
| Model-proposed claims rejected by the validator (32 proposed) | 3.1% |
| Mean Recall@5 (documents) | 0.9773 |
| Mean Recall@10 (documents) | 0.9773 |
| Mean MRR | 0.8788 |
| Mean nDCG@10 | 0.8991 |

Rejected proposed claims by reason: `no_citation` 1.
The post-validation invariant is 100% by construction when the validator works; the
proposed-claim rejection rate is what measures the model.

## Judge calibration

_Not evaluated in this run._

## Failures (10)

Each cause is generated from the pipeline trace.

- `th-004` failed abstain_correct, points_covered. Cause: expected docs: SYN-TEL-TARIFF@1; model proposed 0 claims; abstain reason: no_supported_claims.
- `th-009` failed points_covered. Cause: expected docs: SYN-TEL-KLANT@2, OFF-TW not retrieved; model proposed 3 claims.
- `th-010` failed conflict_flagged. Cause: expected docs: SYN-TEL-KLANT@1; model proposed 3 claims; unexpected conflict: OFF-TW~SYN-TEL-KLANT, OFF-TW~SYN-TEL-TARIFF.
- `th-013` failed abstain_correct, points_covered. Cause: expected docs: SYN-TEL-BUL-2@1; model proposed 1 claims; abstain reason: low_evidence.
- `th-014` failed points_covered. Cause: expected docs: SYN-TEL-BUL-4@1; model proposed 1 claims.
- `th-015` failed points_covered. Cause: expected docs: SYN-TEL-BUL-3@1; model proposed 1 claims.
- `th-018` failed points_covered. Cause: expected docs: OFF-ROAM@1; model proposed 3 claims.
- `th-020` failed conflict_flagged, points_covered. Cause: expected docs: OFF-TW@2; model proposed 2 claims; unexpected conflict: OFF-EECC~SYN-TEL-KLANT, OFF-TW~SYN-TEL-KLANT.
- `th-022` failed abstain_correct. Cause: expected docs: none; model proposed 2 claims; rejected: no_citation x1.
- `th-024` failed points_covered. Cause: expected docs: SYN-TEL-PORT@3; model proposed 1 claims.
