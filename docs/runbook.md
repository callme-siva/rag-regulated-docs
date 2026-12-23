# Runbook

How to start, check and repair the application. First-time setup is in the [README](../README.md#run-locally).

## Start

```bash
docker compose up -d --wait
ollama serve                                      # skip if the Ollama app is already running
uv run uvicorn knowledgeops.api.app:app           # http://127.0.0.1:8000
uv run streamlit run src/knowledgeops/ui/app.py   # http://localhost:8501
```

Keep the API on `127.0.0.1`. Started like this it has no real login, so do not start it with `--host 0.0.0.0`. To let others use it, see [Behind a login](#behind-a-login).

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
curl -X DELETE -H "X-Demo-User: document_manager" http://127.0.0.1:8000/documents/<DOC_ID>
```

## Behind a login

The project has no login page of its own. A login gateway in front of it (for example a reverse proxy with single sign-on) checks the person and passes the name on.

| Setting | Meaning |
|---|---|
| `AUTH_MODE=gateway` | Accept only requests that come through the gateway. Set it for the API and the app |
| `GATEWAY_SECRET` | At least 32 random characters, for example from `openssl rand -hex 32`. Use the same value for the API, the app and the gateway, and nowhere else |
| `API_URL` | Where the app finds the API |

The gateway must:

1. remove `X-Forwarded-User` and `X-Gateway-Secret` from every incoming request;
2. add both itself, after the login: the user name from `config/users.yaml`, and the secret;
3. use HTTPS, and be the only way to reach the app and the API.

`config/users.yaml` gives each name its roles. A person who logs in but is not in the file gets no access.

## Problems

| Problem | What to do |
|---|---|
| Port 5432 is in use | Stop the other PostgreSQL, or change the port in `compose.yaml` and `DATABASE_URL` in `.env` |
| "No relevant documents found" for every question | Run `uv run python scripts/ingest_corpus.py` |
| `401 gateway_required` | The request did not come through the login gateway, or the secret is different |
| `403 forbidden_not_document_manager` | Use a user with the `document_manager` role |
| `403 forbidden_unknown_user` | Send an `X-Demo-User` header with a user from `config/users.yaml` |
| `403 forbidden_foreign_origin` | Call the API on `localhost` or `127.0.0.1` |
| First answer is slow | Ollama is loading the model; the next one is faster |
| Start again with an empty database | `docker compose down -v` deletes all stored data. Then migrate and ingest again |
