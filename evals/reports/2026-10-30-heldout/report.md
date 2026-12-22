# Held-Out Evaluation Report · 2026-10-30

- Model: qwen3.5:4b
- Embeddings: bge-m3
- Chunk strategy: structured
- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k 10
- Pipeline: POST /ask via TestClient (shipped code path)
- Dataset: held-out set, 40 questions
- `evals/datasets/heldout/banking_heldout_v1.jsonl` sha256 `e601b02139bc3a86a47fead91e08083ee41ed28d0ef307abe2aa4766b4d7515f`

## Summary

| Metric | Measured value |
|---|---|
| Cases passing all deterministic checks | 38/40 (95.0%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 95.0% |
| Conflict flag correct | 100.0% |
| Answer points covered, strict (23/36 answerable cases have all points) | 63.9% |
| Model-proposed claims rejected by the validator (90 proposed) | 1.1% |
| Mean Recall@5 (documents) | 1.0000 |
| Mean Recall@10 (documents) | 1.0000 |
| Mean MRR | 0.8922 |
| Mean nDCG@10 | 0.9200 |

Rejected proposed claims by reason: `not_retrieved` 1.
The post-validation invariant is 100% by construction when the validator works; the
proposed-claim rejection rate is what measures the model.

## Judge calibration

_Not evaluated in this run._

## Failures (13)

Each cause is generated from the pipeline trace.

- `bh-002` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 7 claims.
- `bh-007` failed points_covered. Cause: expected docs: OFF-DORA@1; model proposed 1 claims.
- `bh-011` failed points_covered. Cause: expected docs: OFF-AIACT@1; model proposed 1 claims.
- `bh-014` failed points_covered. Cause: expected docs: OFF-AIOMNIBUS@2; model proposed 1 claims.
- `bh-015` failed points_covered. Cause: expected docs: OFF-AIACT@1; model proposed 1 claims.
- `bh-016` failed points_covered. Cause: expected docs: OFF-AIOMNIBUS@1; model proposed 5 claims; rejected: not_retrieved x1.
- `bh-017` failed points_covered. Cause: expected docs: SYN-POL-PRIV@2; model proposed 2 claims.
- `bh-019` failed abstain_correct, points_covered. Cause: expected docs: SYN-POL-BCM@2; model proposed 0 claims; abstain reason: no_supported_claims.
- `bh-025` failed points_covered. Cause: expected docs: SYN-REG-INC-2025@1; model proposed 1 claims.
- `bh-030` failed points_covered. Cause: expected docs: none; model proposed 4 claims.
- `bh-031` failed points_covered. Cause: expected docs: SYN-POL-OUT@2, OFF-DORA@5; model proposed 1 claims.
- `bh-032` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 1 claims.
- `bh-040` failed abstain_correct, points_covered. Cause: expected docs: none; model proposed 0 claims; abstain reason: no_supported_claims.
