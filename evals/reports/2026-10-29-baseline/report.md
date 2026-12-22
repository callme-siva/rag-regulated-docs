# Baseline Evaluation Report · 2026-10-29

**Model:** qwen3.5:4b  
**Embeddings:** bge-m3  
**Chunk Strategy:** structured  
**Retrieval:** hybrid (pgvector cosine + tsvector, RRF k=60, iterative scan)  
**Security / Guardrails:** SQL security filters + G1-G9 guards  
**Dataset:** Banking Dev Set (66 questions, 9 failures)  

## Summary Metrics

| Metric | Measured Value |
|---|---|
| Total Cases | 66 |
| Deterministic All Checks Pass Rate | 57/66 (86.4%) |
| Citation Exists Rate | 100.0% |
| Authorized Citations | 100.0% |
| Version In-Force Validity | 100.0% |
| Abstain Decision Correctness | 92.4% |
| Regulatory Conflict Flagging | 93.9% |
| Mean Recall@5 | 0.9732 |
| Mean Recall@10 | 0.9732 |
| Mean MRR | 0.8369 |
| Mean nDCG@10 | 0.8635 |
| Judge Cohen's Kappa | 0.8667 (against Claude-written draft labels) |

## Judge Calibration (Amendment A6)

- **Dataset:** `evals/datasets/calibration/banking_calibration_v1.jsonl`
- **Pairs Evaluated:** 60 (30 supported, 30 unsupported)
- **Cohen's Kappa:** 0.8667 (against Claude-written draft labels)
- **Overall Accuracy:** 93.3%
- **Supported Accuracy:** 90.0%
- **Unsupported Accuracy:** 96.7%

### Accuracy per Negative Type

| Negative Type | Correct / Total | Accuracy |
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

## Failures (9)

| Case ID | Question | Failed Checks | Abstained (Expected) |
|---|---|---|---|
| `bk-031` | In what format does the right to data portability give peopl... | abstain_correct | True (False) |
| `bk-039` | Hoe lang moet Polder Bank klanttransactiegegevens bewaren? | abstain_correct, points_covered | True (False) |
| `bk-065` | Is de interne meldtermijn van 48 uur voor datalekken in stri... | conflict_flagged | False (False) |
| `bk-002` | Vanaf welke datum is de DORA-verordening van toepassing? | abstain_correct | True (False) |
| `bk-003` | Within what time must a controller notify a personal data br... | conflict_flagged | False (False) |
| `bk-004` | Binnen welke termijn moet een inbreuk in verband met persoon... | conflict_flagged | False (False) |
| `bk-015` | Who must approve outsourcing of a critical ICT service? | abstain_correct | True (False) |
| `bk-016` | Who had to approve outsourcing of a critical ICT service? | abstain_correct | True (False) |
| `bk-017` | Did our outsourcing policy require an exit strategy for ICT ... | conflict_flagged, points_covered | False (False) |
