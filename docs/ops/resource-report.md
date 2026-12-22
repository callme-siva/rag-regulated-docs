# Operational Resource Report

Real measurements collected by `scripts/ops/resource_report.py`.

## 1. System Memory (macOS Unified Memory)
- **Total RAM:** 16384.0 MB
- **Available Memory (free + inactive + purgeable):** 1878.0 MB

## 2. Disk Storage
- **Total Volume:** 228.27 GB
- **Used Volume:** 212.5 GB
- **Free Disk Space:** 15.77 GB

## 3. Database Statistics (PostgreSQL + pgvector)
- **Database Name:** `knowledgeops`
- **Database Disk Footprint:** 52 MB (54602899 bytes)
- **Documents Count:** 21
- **Document Versions Count:** 23
- **Total Stored Chunks:** 2140

## 4. Installed Local LLM / Embedding Models
| Model Name | ID | Size |
|---|---|---|
| `qwen3.5:4b` | `7f3251fa6878` | 4.0 GB |
| `bge-m3:latest` | `790764642607` | 1.2 GB |

## 5. Request latency (measured on the dev laptop, 2026-10-30)

Measured on the dev laptop (Apple M4, 16 GB) with `uv run python scripts/ops/load_smoke.py`:
20 requests to `POST /ask` ("Who must approve a new outsourcing arrangement?", user `analyst_risk`),
5 at a time, in-process TestClient, qwen3.5:4b and bge-m3 already loaded in Ollama.

| Measure | Value |
|---|---|
| p50 latency | 24.915 s |
| p95 latency (nearest rank) | 28.196 s |
| min / max | 13.481 s / 33.241 s |
| throughput | 0.183 requests/s (109.07 s wall clock) |
| errors | 0 of 20 |

Requests queue behind one local model, so latency under 5 concurrent users is mostly waiting time.
A single request takes roughly the minimum above. These are dev-laptop numbers, not a capacity claim.
Memory figures in §1 come from `vm_stat` (via `scripts/ops/resource_report.py`).
