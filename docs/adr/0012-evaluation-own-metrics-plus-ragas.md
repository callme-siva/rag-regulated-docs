# ADR-0012: Evaluation with own metrics plus Ragas

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Quality claims must be measured. Some checks are deterministic; faithfulness needs a judge.

## Problem
Which evaluation tooling gives reproducible, honest numbers.

## Options considered
1. Own code only.
2. Ragas.
3. DeepEval.
4. Own deterministic metrics + Ragas for faithfulness, with a calibrated local judge.

## Decision
Option 4.
- Own code: Recall@5/10, MRR, nDCG@5/10, citation exists / retrieved / authorised / version-valid / label-correct, abstention correctness.
- Ragas (pinned) for faithfulness and correctness, judged by a local model, with Cohen's kappa against ~50 human-labelled calibration items.
- Three separate sets: calibration, development, held-out (locked by hash).

## Reasons
- Deterministic checks cannot be fooled by a judge's mistakes.
- Ragas saves building a faithfulness metric, but its judge must be calibrated before its numbers are reported.

## Dependency consequence
Ragas 0.4.3 pulls in LangChain packages including `langchain-openai`. It is installed only as an optional `eval` extra, never imported by the core (ADR-0006), and configured to use the local judge so no data leaves the machine by default.

## Trade-offs
Library API changes between versions; pinned and wrapped.

## Revisit when
Judge agreement with humans is low, or Ragas makes local-only use difficult.

## Result
Ragas was not added. The project uses its own metrics and its own local judge, calibrated on 60
claim and passage pairs whose labels were drafted by an AI assistant, not by a person.
