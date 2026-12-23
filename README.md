# RAG for Regulated Docs

Ask questions about policies, laws and contracts, and get answers with exact citations for the date you ask about.

[![CI](https://github.com/callme-siva/rag-regulated-docs/actions/workflows/ci.yml/badge.svg)](https://github.com/callme-siva/rag-regulated-docs/actions/workflows/ci.yml)
[![Licence: Apache 2.0](https://img.shields.io/badge/Licence-Apache_2.0-blue.svg)](LICENSE)

## The problem

In a bank, telecom company or insurer, a wrong answer about a policy can be expensive. A normal document chatbot has three weak spots:

- It quotes an **old version** of a policy, because old and new versions look almost the same.
- It answers **even when the evidence is weak**.
- It can show people text **they are not allowed to see**.

This project handles all three in code, not in the prompt. It runs on a laptop with a local model, so no document leaves the machine and no API key is needed.

![The same question gives a different answer in 2024 and today, because the policy changed](docs/images/as-of-versions.png)

## What you can ask

| Example | What it shows |
|---|---|
| "Who must approve a new outsourcing arrangement?" | Every claim cites the exact policy article |
| "What did this subscription cost on 1 March 2026?" | The price list that was in force on that date |
| "Welke opzegtermijn geldt, en is dat toegestaan?" | A Dutch question, and a flagged conflict between company policy and Dutch law |
| "Is flood damage covered under policy HC-2026?" | Code decides the cover from the clause hierarchy; the model only explains it |

![An answer in Dutch with a citation under each claim, and a warning that the company policy is weaker than the law](docs/images/conflict-answer.png)

*A real screenshot of the third example, using a recorded model answer. "SYNTHETIC" marks a fictional document.*

The companies (Polder Bank, Polder Telecom and Polder Verzekeringen) and their documents are fictional. The laws are real public texts, such as the EU AI Act, DORA and GDPR.

## How it works

```mermaid
flowchart LR
    Q[Question, user and date] --> G1[Mask personal data<br/>flag injection attempts]
    G1 --> R[Search in PostgreSQL<br/>only allowed documents<br/>in force on that date]
    R --> M[Local model writes claims<br/>each with passage ids]
    M --> C[Code checks every citation]
    C --> D{Enough evidence?}
    D -->|yes| A[Answer with citations]
    D -->|no| N[Refuses and says what is missing]
```

- **Search** combines meaning (vectors) and exact words (full text, English and Dutch).
- **Access rights and dates** are filters inside the same database query, so the model never receives a passage the user may not see.
- **Code makes the decisions** on access, versions, citations and refusals. The model only writes text.

More: [architecture](docs/architecture.md), [guardrails](docs/security-and-guardrails.md) and the [14 decision records](docs/adr).

## Run locally

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), Docker and [Ollama](https://ollama.com), about 6 GB of disk space for the models and 16 GB of memory.

```bash
git clone https://github.com/callme-siva/rag-regulated-docs.git
cd rag-regulated-docs
uv sync

ollama pull qwen3.5:4b                    # answers
ollama pull bge-m3                        # search

docker compose up -d --wait               # PostgreSQL with pgvector
uv run python db/migrate.py
uv run python scripts/ingest_corpus.py    # loads the documents, takes several minutes
```

Then start the API and, in a second terminal, the app:

```bash
uv run uvicorn knowledgeops.api.app:app
uv run streamlit run src/knowledgeops/ui/app.py
```

Open http://localhost:8501 and try a sample question. On an Apple M4 with 16 GB, one answer takes roughly 10 to 60 seconds. Help with problems: [runbook](docs/runbook.md).

## Results

Measured on 2026-10-30 through the real API with the local 4B model. Each number links to a report made from the raw results.

| Test set | Questions | Pass all automatic checks | Right document in the top 5 |
|---|---|---|---|
| [Banking, development](evals/reports/2026-10-30-baseline-wave-b/report.md) | 66 | 64 | 99.1% |
| [Banking, held-out](evals/reports/2026-10-30-heldout/report.md) | 40 | 38 | 100% |
| [Telecom, held-out](evals/reports/telecom/2026-10-30-heldout/report.md) | 26 | 21 | 97.7% |
| [Insurance, held-out](evals/reports/insurance/2026-10-30-heldout/report.md) | 25 | 23 | 97.7% |

**Read these with care.** "Automatic checks" means citations, refusals and conflict flags behave as expected. It does not mean every answer is complete: on the banking development set, only 36 of 58 scored answers covered every expected point. Held-out questions were never used for tuning. The expected answers were drafted and checked against the source texts with an AI assistant (Claude Code). No legal expert has reviewed them.

How this is measured: [evaluation](docs/evaluation.md).

## Tests

```bash
uv run pytest -m "not integration"    # fast, no services needed
uv run pytest                         # everything, with the real database and model
```

One end-to-end test is marked as a known gap: the answer is correct, but it cites the policy conditions instead of the product sheet.

## Limitations

- **Not legal advice** and not a compliance tool. It shows evidence; people decide.
- **Demo login by default.** The user is chosen in the app without a password, so the API accepts local requests only. For real use, put it [behind a login gateway](docs/runbook.md#behind-a-login). Only the document manager role can add or delete documents.
- **The model can misread a correct source.** Code checks that a citation exists, is allowed and is in force. It does not prove that the passage supports the claim.
- **Personal data and injection checks use patterns** and will miss some cases.
- **One question at a time.** With five users at once, answers took about 25 seconds in the middle case.

Full list: [known limitations](docs/known-limitations.md).

## Author and licence

Built by **Sivakumar Periasamy** ([@callme-siva](https://github.com/callme-siva)), an Agile Coach who builds with AI.

Code and fictional documents: [Apache-2.0](LICENSE), © 2026 Sivakumar Periasamy. The official legal texts have their own terms: see the [corpus notice](corpus/NOTICE.md).
