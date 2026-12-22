# Architecture

One Python application, one PostgreSQL database and one local model server.

```mermaid
flowchart TD
    UI[Streamlit app :8501] --> API[FastAPI :8000]
    API --> DB[(PostgreSQL 17 + pgvector :5432)]
    API --> OL[Ollama :11434<br/>qwen3.5:4b and bge-m3]
    DOC[Documents: MD, PDF, DOCX] --> W[Ingestion worker]
    W --> DB
    W --> OL
```

## What happens to a question

| Step | What the code does | Where |
|---|---|---|
| 1 | Checks the user, the length and the date | `api/app.py`, `core/as_of.py` |
| 2 | Masks personal data, flags injection attempts | `guards/pii.py`, `guards/injection.py` |
| 3 | Searches by meaning and by words, filtered by sector, role and date in SQL | `retrieval/retriever.py` |
| 4 | Telecom: replaces old incident bulletins with the latest one | `sectors/telecom/` |
| 5 | Insurance: decides cover from the clause hierarchy | `sectors/insurance/` |
| 6 | Asks the model for claims, each with passage ids | `generation/generator.py` |
| 7 | Rejects citations that do not exist, were not retrieved, are not allowed or are not in force | `guards/citations.py` |
| 8 | Removes compliance verdicts such as "you are compliant" | `guards/output_policy.py` |
| 9 | Refuses when similarity is below 0.45 or no valid claim is left | `guards/abstain.py` |
| 10 | Flags different deadlines in law and company policy | `guards/conflicts.py` |

A separate model-based check that a passage supports a claim exists for evaluation only (`evaluation/judge.py`). It does not run when a user asks a question.

## Run modes

| Mode | Model | Use |
|---|---|---|
| `local` (default) | Ollama on this machine | Normal use |
| `replay` | Recorded answers to the sample questions | Demo without the answer model; the database and embeddings are still needed |
| `hosted` | Claude, with your own key | Built and tested with a fake client only, never run live. Questions and passages leave the machine |
| `mock` | Fixed answers | Tests |

## Decision records

| ADR | Decision |
|---|---|
| [0001](adr/0001-modular-monolith.md) | One modular application with separate processes |
| [0002](adr/0002-postgresql-pgvector.md) | PostgreSQL for vectors, keywords and metadata |
| [0003](adr/0003-hybrid-retrieval-rrf.md) | Hybrid search with Reciprocal Rank Fusion |
| [0004](adr/0004-structure-aware-chunking.md) | Split legal text by its own structure |
| [0005](adr/0005-postgres-job-queue.md) | Ingestion queue in PostgreSQL |
| [0006](adr/0006-own-orchestration-harness.md) | Own orchestration code instead of a framework |
| [0007](adr/0007-providers-and-run-modes.md) | Provider interfaces and run modes |
| [0008](adr/0008-embedding-and-llm-selection.md) | Choice of local models |
| [0009](adr/0009-reranking.md) | Reranking only if it proves its value |
| [0010](adr/0010-time-aware-versions-and-authority.md) | Versions with dates, and source authority |
| [0011](adr/0011-layered-guardrails.md) | Layered guardrails in own code |
| [0012](adr/0012-evaluation-own-metrics-plus-ragas.md) | Own evaluation metrics |
| [0013](adr/0013-sector-precedence-rules.md) | Rules for which clause wins |
| [0014](adr/0014-identifier-boost.md) | Extra weight for exact product codes |
