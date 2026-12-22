# Insurance Held-Out Evaluation Report · 2026-10-30

- Model: qwen3.5:4b
- Embeddings: bge-m3
- Chunk strategy: structured
- Retrieval: hybrid (pgvector cosine + tsvector, RRF k=60), top_k 10
- Pipeline: POST /ask via TestClient (shipped code path)
- Dataset: held-out set, 25 questions
- `evals/datasets/insurance/heldout/insurance_heldout_v1.jsonl` sha256 `c865e2b013ac4570c99fc178210bd20c3fb98087040adb09ae69e6ceb2ffc277`

## Summary

| Metric | Measured value |
|---|---|
| Cases passing all deterministic checks | 23/25 (92.0%) |
| Citation present when answering | 100.0% |
| Shown citations inside the retrieved set (safety invariant, after validation) | 100.0% |
| Labels valid | 100.0% |
| Abstain decision correct | 92.0% |
| Conflict flag correct | 100.0% |
| Answer points covered, strict (12/21 answerable cases have all points) | 57.1% |
| Model-proposed claims rejected by the validator (56 proposed) | 3.6% |
| Mean Recall@5 (documents) | 0.9773 |
| Mean Recall@10 (documents) | 0.9773 |
| Mean MRR | 0.6591 |
| Mean nDCG@10 | 0.7360 |

Rejected proposed claims by reason: `overridden_clause` 2.
The post-validation invariant is 100% by construction when the validator works; the
proposed-claim rejection rate is what measures the model.

## Judge calibration

_Not evaluated in this run._

## Failures (11)

Each cause is generated from the pipeline trace.

- `ih-004` failed points_covered. Cause: expected docs: SYN-INS-HC-E12@3; model proposed 3 claims.
- `ih-005` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1; model proposed 3 claims.
- `ih-006` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1; model proposed 2 claims.
- `ih-007` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE@1; model proposed 1 claims.
- `ih-011` failed points_covered. Cause: expected docs: SYN-INS-HC-BASE-NL@2; model proposed 1 claims.
- `ih-013` failed points_covered. Cause: expected docs: SYN-INS-HC-E12@3; model proposed 4 claims.
- `ih-014` failed points_covered. Cause: expected docs: SYN-INS-HC-IPID@3; model proposed 1 claims.
- `ih-016` failed points_covered. Cause: expected docs: OFF-IDD@2; model proposed 9 claims.
- `ih-020` failed abstain_correct. Cause: expected docs: none; model proposed 4 claims.
- `ih-024` failed points_covered. Cause: expected docs: SYN-INS-HC-E12 not retrieved, SYN-INS-HC-BASE@3; model proposed 2 claims.
- `ih-025` failed abstain_correct. Cause: expected docs: SYN-INS-HC-BASE@2; model proposed 1 claims.
