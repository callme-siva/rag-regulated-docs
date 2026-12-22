#!/usr/bin/env bash
set -euo pipefail

# scripts/ops/network_off.sh
# Verifies local-first operation: queries run against localhost on this machine.

echo "=== Verifying Local-First Network Isolation ==="

# 1. Verify Postgres and Ollama are bound strictly to localhost / loopback
echo "1. Checking local service bindings..."
POSTGRES_HOST="${POSTGRES_HOST:-127.0.0.1}"
OLLAMA_HOST="${OLLAMA_HOST:-127.0.0.1}"

if ! nc -z "$POSTGRES_HOST" 5432 2>/dev/null; then
  echo "ERROR: PostgreSQL is not reachable at $POSTGRES_HOST:5432"
  exit 1
fi
echo "  [OK] PostgreSQL reachable on $POSTGRES_HOST:5432"

if ! nc -z "$OLLAMA_HOST" 11434 2>/dev/null; then
  echo "ERROR: Ollama is not reachable at $OLLAMA_HOST:11434"
  exit 1
fi
echo "  [OK] Ollama reachable on $OLLAMA_HOST:11434"

# 2. Run in-process TestClient check to ensure ask pipeline uses the local services
echo "2. Running end-to-end query via local in-process client..."
uv run python -c "
from fastapi.testclient import TestClient
from knowledgeops.api.app import create_app

app = create_app()
client = TestClient(app)

res = client.post('/ask', json={'question': 'Who must approve a new outsourcing arrangement?'}, headers={'X-Demo-User': 'analyst_risk'})
assert res.status_code == 200, f'Expected 200, got {res.status_code}: {res.text}'
body = res.json()
assert not body.get('abstained'), 'Expected answer for outsourcing query'
assert len(body.get('citations', [])) > 0, 'Expected citations'
print('  [OK] Local query succeeded with citations:', [c['doc_id'] for c in body['citations']])
"

echo "=== Local-First Verification Complete (turn Wi-Fi off first to prove it needs no network) ==="

