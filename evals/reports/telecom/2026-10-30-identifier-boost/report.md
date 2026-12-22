# Telecom identifier boost on/off · 2026-10-30

- Dataset: `evals/datasets/telecom/dev/telecom_dev_v1.jsonl`, 38 questions with expected documents, 10 of them name a product code
- Retrieval only, hybrid RRF k=60, top_k 10; the same `retrieve()` the API calls

| Metric | Boost off | Boost on |
|---|---|---|
| Recall@5 | 0.9737 | 0.9737 |
| MRR | 0.9167 | 0.9167 |
| nDCG@10 | 0.9314 | 0.9314 |
| Top chunk contains the named code (code questions only) | 1.0000 | 1.0000 |

## Finding

With the boost, document MRR is unchanged (0.9167), Recall@5 is unchanged (0.9737), and the share of code questions whose top chunk contains the code is unchanged (1.0000). The top 5 documents changed for 0 of 10 questions with a product code.
