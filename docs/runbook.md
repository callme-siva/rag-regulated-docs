# Runbook

How to start, check and repair the application. First-time setup is in the [README](../README.md#run-locally).

## Start

```bash
docker compose up -d --wait
ollama serve                                      # skip if the Ollama app is already running
uv run uvicorn knowledgeops.api.app:app           # http://127.0.0.1:8000
uv run streamlit run src/knowledgeops/ui/app.py   # http://localhost:8501
```

Keep the API on `127.0.0.1`. It has no real login, so do not start it with `--host 0.0.0.0`.

## Check

```bash
curl -s http://127.0.0.1:8000/health/ready
```

`"status": "ready"` means that the database, the answer model and the search model all respond. With `"degraded"`, look at `checks` to see which one is down.

| Check | Command |
|---|---|
| Demo questions, end to end (needs local mode) | `uv run pytest tests/gates` |
| One question using the local services | `./scripts/ops/network_off.sh` |
| Five questions at once | `uv run python scripts/ops/load_smoke.py` |

## Demo without the answer model

Recorded answers for the sample questions. The database and `bge-m3` are still needed.

```bash
RUN_MODE=replay uv run uvicorn knowledgeops.api.app:app
```

## Documents

`scripts/ingest_corpus.py` can run again safely: unchanged documents are not duplicated. The official texts are already in `corpus/`. To download the EU texts again, use `scripts/fetch_official.py`.

Delete a document with all its versions, passages and vectors:

```bash
curl -X DELETE http://127.0.0.1:8000/documents/<DOC_ID>
```

## Problems

| Problem | What to do |
|---|---|
| Port 5432 is in use | Stop the other PostgreSQL, or change the port in `compose.yaml` and `DATABASE_URL` in `.env` |
| "No relevant documents found" for every question | Run `uv run python scripts/ingest_corpus.py` |
| `403 forbidden_unknown_user` | Send an `X-Demo-User` header with a user from `config/users.yaml` |
| `403 forbidden_foreign_origin` | Call the API on `localhost` or `127.0.0.1` |
| First answer is slow | Ollama is loading the model; the next one is faster |
| Start again with an empty database | `docker compose down -v` deletes all stored data. Then migrate and ingest again |
