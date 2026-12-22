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
| Cases passing all deterministic checks | 39/40 (97.5%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 97.5% |
| Conflict flag correct | 100.0% |
| Answer points covered, strict (25/36 answerable cases have all points) | 69.4% |
| Model-proposed claims rejected by the validator (111 proposed) | 0.9% |
| Mean Recall@5 (documents) | 0.9706 |
| Mean Recall@10 (documents) | 0.9706 |
| Mean MRR | 0.9118 |
| Mean nDCG@10 | 0.9278 |

Rejected proposed claims by reason: `no_citation` 1.
The post-validation invariant is 100% by construction when the validator works; the
proposed-claim rejection rate is what measures the model.

## Judge calibration (amendment A6)

- Dataset: `evals/datasets/calibration/banking_calibration_v1.jsonl`
- Pairs evaluated: 60
- Cohen's kappa: 0.8667 (against Claude-written draft labels)
- Accuracy: 93.3% (supported 90.0%, unsupported 96.7%)

| Negative type | Correct / total | Accuracy |
|---|---|---|
| `changed_reference_point` | 1/2 | 50.0% |
| `contradiction` | 4/4 | 100.0% |
| `dropped_condition` | 1/1 | 100.0% |
| `invented_detail` | 1/1 | 100.0% |
| `outdated_fact` | 1/1 | 100.0% |
| `overgeneralisation` | 3/3 | 100.0% |
| `swapped_values` | 1/1 | 100.0% |
| `wrong_actor` | 4/4 | 100.0% |
| `wrong_date` | 5/5 | 100.0% |
| `wrong_number` | 7/7 | 100.0% |
| `wrong_version` | 1/1 | 100.0% |

## Failures (11)

Each cause is generated from the pipeline trace.

- `bh-002` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 8 claims.
- `bh-007` failed points_covered. Cause: expected docs: OFF-DORA@1; model proposed 1 claims.
- `bh-014` failed points_covered. Cause: expected docs: OFF-AIOMNIBUS@1; model proposed 1 claims.
- `bh-015` failed points_covered. Cause: expected docs: OFF-AIACT@1; model proposed 1 claims.
- `bh-016` failed points_covered. Cause: expected docs: OFF-AIOMNIBUS@1; model proposed 6 claims.
- `bh-017` failed points_covered. Cause: expected docs: SYN-POL-PRIV@2; model proposed 3 claims.
- `bh-025` failed points_covered. Cause: expected docs: SYN-REG-INC-2025@1; model proposed 1 claims.
- `bh-026` failed points_covered. Cause: expected docs: SYN-POL-OUT not retrieved; model proposed 14 claims; rejected: no_citation x1.
- `bh-030` failed points_covered. Cause: expected docs: none; model proposed 5 claims.
- `bh-032` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 1 claims.
- `bh-040` failed abstain_correct, points_covered. Cause: expected docs: none; model proposed 0 claims; abstain reason: no_supported_claims.
