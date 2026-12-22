# ADR-0008: Local embedding and LLM selection

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Hardware: Apple M4, 16 GB unified memory, about 13-15 GB free disk. English and Dutch documents.

## Problem
Which local models to start with, chosen by measurement rather than parameter count.

## Options considered (spot check, 10 Dutch grounded-JSON questions, temperature 0)
| Model | Licence | Memory in use | Tokens/s | Passed |
|---|---|---|---|---|
| qwen3.5:4b | Apache-2.0 | 5.4 GB | 23.9 | 9/10 |
| qwen3.5:9b | (not kept) | 9.0 GB | 27.2 | 8/10 |
| llama3.1:8b | (not kept) | 5.3 GB | 20.7 | 7/10 |
| gemma3:4b | (not kept) | 2.3 GB | 29.0 | 3/10 |

Embeddings: bge-m3 (MIT, 1024 dimensions, 0.7 GB in use), 5/5 top-1 on a Dutch/English cross-language spot check.

## Decision
- LLM: **qwen3.5:4b** via Ollama as the starting local model.
- Embeddings: **bge-m3 via Ollama**, not sentence-transformers, so the core needs no PyTorch dependency and one runtime serves both models.
- Both stored per `index_version` (embedding) and per eval run (LLM).

## Reasons
- Highest pass rate, resisted the prompt injection, abstained correctly on the "plausible but not in sources" case where Llama 3.1 8B invented an answer.
- 4B and 9B scored about the same; 9B used 9 GB and left 17% system memory free. Both models together (qwen3.5:4b + bge-m3) left 48% free.

## Limits of this evidence
Ten questions on four synthetic passages is a spot check, not a benchmark. Strict scoring: qwen3.5:4b's one fail resisted the injection but omitted who approves. The decision is re-tested on the development set in Stage 5-6.

## Trade-offs
Smaller model: weaker on long, complex reasoning; may need tighter prompts and the code-level checks in ADR-0011.

## Revisit when
Development-set results show another model is better, or hardware changes. Changing the embedding model is an explicit re-index migration.
