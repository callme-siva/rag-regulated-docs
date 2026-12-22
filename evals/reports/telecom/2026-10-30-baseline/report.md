# Telecom Baseline Evaluation Report · 2026-10-30

- Model: qwen3.5:4b
- Embeddings: bge-m3
- Chunk strategy: structured
- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k 10
- Pipeline: POST /ask via TestClient (shipped code path)
- Dataset: dev set, 42 questions
- `evals/datasets/telecom/dev/telecom_dev_v1.jsonl` sha256 `b3f3bde3ff73c699e6b2e04f72ad15e3af3397300d70946cf6171813ff5c985e`

## Summary

| Metric | Measured value |
|---|---|
| Cases passing all deterministic checks | 39/42 (92.9%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 97.6% |
| Conflict flag correct | 95.2% |
| Answer points covered, strict (21/38 answerable cases have all points) | 55.3% |
| Model-proposed claims rejected by the validator (51 proposed) | 5.9% |
| Mean Recall@5 (documents) | 0.9737 |
| Mean Recall@10 (documents) | 0.9737 |
| Mean MRR | 0.9605 |
| Mean nDCG@10 | 0.9640 |

Rejected proposed claims by reason: `no_citation` 3.
The post-validation invariant is 100% by construction when the validator works; the
proposed-claim rejection rate is what measures the model.

## Judge calibration

_Not evaluated in this run._

## Failures (18)

Each cause is generated from the pipeline trace.

- `tk-004` failed points_covered. Cause: expected docs: SYN-TEL-TARIFF@1; model proposed 1 claims.
- `tk-006` failed points_covered. Cause: expected docs: SYN-TEL-TARIFF@1; model proposed 2 claims.
- `tk-009` failed points_covered. Cause: expected docs: SYN-TEL-TARIFF@1; model proposed 1 claims.
- `tk-013` failed points_covered. Cause: expected docs: SYN-TEL-KLANT@1, OFF-TW@2; model proposed 3 claims.
- `tk-014` failed conflict_flagged, points_covered. Cause: expected docs: SYN-TEL-KLANT@2, OFF-EECC@1; model proposed 2 claims; rejected: no_citation x1.
- `tk-015` failed conflict_flagged. Cause: expected docs: SYN-TEL-KLANT@1; model proposed 2 claims; unexpected conflict: OFF-TW~SYN-TEL-KLANT.
- `tk-017` failed points_covered. Cause: expected docs: SYN-TEL-PORT@1; model proposed 1 claims.
- `tk-019` failed points_covered. Cause: expected docs: SYN-TEL-PORT@1; model proposed 1 claims.
- `tk-020` failed points_covered. Cause: expected docs: SYN-TEL-BUL-2@1; model proposed 1 claims.
- `tk-021` failed points_covered. Cause: expected docs: SYN-TEL-BUL-4@1; model proposed 1 claims.
- `tk-022` failed points_covered. Cause: expected docs: SYN-TEL-BUL-3@1; model proposed 1 claims.
- `tk-023` failed points_covered. Cause: expected docs: SYN-TEL-BUL-4@1; model proposed 1 claims.
- `tk-026` failed points_covered. Cause: expected docs: OFF-EECC@1; model proposed 2 claims.
- `tk-032` failed abstain_correct, points_covered. Cause: expected docs: OFF-ROAM not retrieved; model proposed 1 claims; rejected: no_citation x1; abstain reason: no_supported_claims.
- `tk-034` failed points_covered. Cause: expected docs: OFF-ROAM@1; model proposed 1 claims.
- `tk-038` failed points_covered. Cause: expected docs: SYN-TEL-TARIFF@1; model proposed 1 claims.
- `tk-039` failed points_covered. Cause: expected docs: SYN-TEL-KLANT@2, OFF-TW@1; model proposed 1 claims.
- `tk-040` failed points_covered. Cause: expected docs: SYN-TEL-TARIFF@1; model proposed 2 claims; rejected: no_citation x1.
