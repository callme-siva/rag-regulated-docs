# Baseline Evaluation Report · 2026-10-30

- Model: qwen3.5:4b
- Embeddings: bge-m3
- Chunk strategy: structured
- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k 10
- Pipeline: POST /ask via TestClient (shipped code path)
- Dataset: dev set, 66 questions
- `evals/datasets/dev/banking_dev_a3.jsonl` sha256 `172c52def1180ba2ccd3f6deff41f5fa6ed206bf063f21c9c299dd6a1f2561bd`
- `evals/datasets/dev/banking_dev_claude_v1.jsonl` sha256 `ccd032073d9ab6392a8f2452850f87434ac6caf24f6cae98c65bfbc78777d704`
- `evals/datasets/dev/banking_seed_v0.jsonl` sha256 `1610722b397b7091a5d3a7478336b192ad30daff3a5222f77dc143ccc683603e`

## Summary

| Metric | Measured value |
|---|---|
| Cases passing all deterministic checks | 64/66 (97.0%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 98.5% |
| Conflict flag correct | 98.5% |
| Answer points covered, strict (36/58 answerable cases have all points) | 62.1% |
| Model-proposed claims rejected by the validator (138 proposed) | 2.9% |
| Mean Recall@5 (documents) | 0.9911 |
| Mean Recall@10 (documents) | 0.9911 |
| Mean MRR | 0.9241 |
| Mean nDCG@10 | 0.9368 |

Rejected proposed claims by reason: `no_citation` 3, `not_retrieved` 1.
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

## Failures (22)

Each cause is generated from the pipeline trace.

- `bk-066` failed points_covered. Cause: expected docs: OFF-DORA@1; model proposed 1 claims.
- `bk-023` failed points_covered. Cause: expected docs: OFF-DORA@1; model proposed 2 claims.
- `bk-034` failed points_covered. Cause: expected docs: OFF-AIACT@1, OFF-AIOMNIBUS@2; model proposed 1 claims.
- `bk-035` failed points_covered. Cause: expected docs: OFF-AIACT@1; model proposed 1 claims.
- `bk-038` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 2 claims.
- `bk-046` failed points_covered. Cause: expected docs: SYN-POL-BCM@1; model proposed 1 claims.
- `bk-048` failed points_covered. Cause: expected docs: SYN-POL-OUT@3, OFF-DORA@2; model proposed 3 claims; rejected: no_citation x1.
- `bk-052` failed points_covered. Cause: expected docs: none; model proposed 2 claims.
- `bk-053` failed points_covered. Cause: expected docs: none; model proposed 2 claims; rejected: not_retrieved x1.
- `bk-055` failed points_covered. Cause: expected docs: SYN-REG-INC-2025@1; model proposed 1 claims.
- `bk-056` failed points_covered. Cause: expected docs: SYN-POL-OUT@1; model proposed 2 claims.
- `bk-058` failed points_covered. Cause: expected docs: MAP-DORA-001@1, SYN-POL-OUT@2; model proposed 1 claims.
- `bk-060` failed points_covered. Cause: expected docs: OFF-AIACT@1; model proposed 1 claims.
- `bk-062` failed points_covered. Cause: expected docs: OFF-AIACT@1; model proposed 1 claims.
- `bk-065` failed points_covered. Cause: expected docs: SYN-POL-PRIV@1, OFF-GDPR@4; model proposed 3 claims.
- `bk-004` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 4 claims.
- `bk-006` failed points_covered. Cause: expected docs: OFF-GDPR@1; model proposed 4 claims.
- `bk-007` failed points_covered. Cause: expected docs: OFF-AIACT@1, OFF-AIOMNIBUS not retrieved; model proposed 1 claims.
- `bk-009` failed abstain_correct, points_covered. Cause: expected docs: OFF-AIACT@1, OFF-AIOMNIBUS@2; model proposed 1 claims; rejected: no_citation x1; abstain reason: no_supported_claims.
- `bk-010` failed points_covered. Cause: expected docs: OFF-AIACT@1, OFF-AIOMNIBUS@2; model proposed 1 claims.
- `bk-017` failed conflict_flagged, points_covered. Cause: expected docs: SYN-POL-OUT@2, OFF-DORA@1; model proposed 2 claims.
- `bk-018` failed points_covered. Cause: expected docs: SYN-POL-PRIV@3, OFF-GDPR@2; model proposed 3 claims.
