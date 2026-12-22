"""Concurrency smoke test for KnowledgeOps API.

Sends 5 concurrent requests using ThreadPoolExecutor to verify thread safety,
connection pool stability, and measure latency.
"""

import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import httpx
from fastapi.testclient import TestClient

from knowledgeops.api.app import create_app


def get_client() -> tuple[Any, bool]:
    try:
        r = httpx.get("http://127.0.0.1:8000/health/ready", timeout=1.0)
        if r.status_code == 200:
            return httpx.Client(base_url="http://127.0.0.1:8000", timeout=120.0), True
    except Exception:  # noqa: S110
        pass
    return TestClient(create_app()), False


def single_request(client: Any, q_idx: int) -> dict[str, Any]:
    payload = {"question": "Who must approve a new outsourcing arrangement?"}
    t0 = time.perf_counter()
    res = client.post("/ask", json=payload, headers={"X-Demo-User": "analyst_risk"})
    elapsed = time.perf_counter() - t0
    return {
        "index": q_idx,
        "status_code": res.status_code,
        "latency_s": round(elapsed, 3),
        "ok": res.status_code == 200,
    }


def percentile(sorted_vals: list[float], pct: float) -> float:
    """Nearest-rank percentile: the smallest value with at least pct% of values at or below it."""
    rank = max(1, math.ceil(pct / 100 * len(sorted_vals)))
    return sorted_vals[rank - 1]


def run_load_smoke(concurrency: int = 5, requests: int = 20) -> bool:
    client, is_live = get_client()
    target_str = "Live Server (http://127.0.0.1:8000)" if is_live else "In-process TestClient"
    print(f"=== Running Concurrency Load Smoke Test ({concurrency} workers) ===")
    print(f"Target: {target_str}\n")

    t_start = time.perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(single_request, client, i + 1) for i in range(requests)]
        for f in as_completed(futures):
            results.append(f.result())

    total_time = time.perf_counter() - t_start
    latencies = [r["latency_s"] for r in results]
    latencies.sort()

    all_ok = all(r["ok"] for r in results)

    print("Results:")
    for r in sorted(results, key=lambda x: x["index"]):
        print(f"  Req {r['index']}: Status {r['status_code']}, Latency {r['latency_s']}s")

    print("\nSummary:")
    print(f"  Total Wall Clock: {round(total_time, 2)}s")
    print(f"  Requests: {requests} with {concurrency} workers")
    print(f"  Throughput: {round(requests / total_time, 3)} req/s")
    print(f"  Min Latency: {latencies[0]}s")
    print(f"  p50 Latency: {percentile(latencies, 50)}s")
    print(f"  p95 Latency: {percentile(latencies, 95)}s")
    print(f"  Max Latency: {latencies[-1]}s")
    print(f"  Overall: {'PASS' if all_ok else 'FAIL'}")

    return all_ok


if __name__ == "__main__":
    success = run_load_smoke(5)
    raise SystemExit(0 if success else 1)
