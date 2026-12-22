# Evaluation

How quality is measured, and how to read the reports in `evals/reports/`. Every number quoted
anywhere in this repository must come from a `results.json` next to a report
(`tests/acceptance/test_report_numbers.py` enforces this for report tables).

## Datasets

| Set | Path | Size | Use |
|---|---|---|---|
| Dev | `evals/datasets/dev/banking_*.jsonl` | 66 questions (EN and NL) | Baselines and fixes; may be looked at freely |
| Held-out | `evals/datasets/heldout/banking_heldout_v1.jsonl` | 40 questions | Run once per frozen pipeline; never used for tuning. Locked by `SHA256SUMS` |
| Telecom, insurance | `evals/datasets/<sector>/{dev,heldout}/` | 42 + 26, 42 + 25 | Same rules; each held-out folder has its own `SHA256SUMS` |
| Calibration | `evals/datasets/calibration/banking_calibration_v1.jsonl` | 60 claim/passage pairs | Measures the judge, not the system |

Every row names the user who asks (the user's roles decide what may be retrieved), an optional
"as of" date, the expected documents, the expected answer points and whether the system should
abstain or flag a conflict. Labels are drafts written and checked against the
source texts by an AI assistant (Claude Code). A person has not reviewed them all, and the `status`
field in each row says so.

## One code path

`src/knowledgeops/evaluation/runner.py` sends every question to the shipped API
(`POST /ask` through FastAPI's TestClient, with `include_trace`). It does not re-implement
retrieval, generation or the guards, so the numbers describe the code that ships. The trace adds
the retrieved chunk ids and the model's proposed claims; normal responses never include it.

## What is measured per question

- **Retrieval:** Recall@5, Recall@10, MRR and nDCG@10 over the ranked list of documents
  (`evaluation/metrics.py`, hand-checked unit tests).
- **Deterministic checks:** a citation is present when answering; every shown citation is inside
  the retrieved set; labels are valid; the abstain decision matches; the conflict flag matches.
  A case passes when all five hold.
- **Answer points (strict):** a case counts only if every expected point is covered. A point is
  covered when every number in it appears in the answer and at least 60% of its content words
  do (`point_covered`, hand examples in `tests/unit/test_points.py`).
- **Model-proposed citations:** how many of the model's proposed claims the validator rejected,
  by reason (`unknown_chunk`, `not_retrieved`, `not_authorised`, `version_not_in_force`,
  `output_policy`). The post-validation invariant is 100% by construction; this rate is what
  measures the model.

## Judge

A local-model judge labels claim/passage pairs as supported or not. It is calibrated against the
60 calibration pairs and reported with Cohen's kappa and accuracy per negative type. A run that
does not evaluate the judge prints "not evaluated", never a number.

## Failures

Every failing case is listed with a cause generated from the trace: where the expected documents
ranked, how many claims the model proposed, why claims were rejected, the abstain reason, and any
unexpected conflict pair. No cause is written by hand.

## Thresholds

`evals/thresholds.yaml` was written from the first baseline (`2026-10-29-baseline`) and is not
tuned afterwards. That baseline used the old evaluation path, so its numbers are
kept as history; later reports state their own numbers.

## Reports

- Baselines: `evals/reports/*-baseline/report.md`
- Held-out: `evals/reports/*-heldout/report.md` (run once)
- Telecom and insurance: `evals/reports/<sector>/*-{baseline,heldout}/report.md`
  (`uv run python -m knowledgeops.evaluation.runner --sector telecom [--heldout]`)
- Run-to-run spread: `evals/reports/banking-spread/` repeats a baseline on identical code
- Retrieval experiments: `evals/reports/*-retrieval/report.md` (16 seed questions; a smoke run)
