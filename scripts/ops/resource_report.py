"""Resource measurement script for KnowledgeOps.

Collects real system telemetry: RAM available, disk usage, Postgres corpus size,
and model sizes. Every value is measured, none is typed in.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import psycopg

ROOT = Path(__file__).resolve().parents[2]


def measure_ram() -> dict[str, Any]:
    """Measure macOS unified memory via vm_stat and sysctl."""
    res: dict[str, Any] = {"available_mb": None, "total_mb": None}
    try:
        # Total RAM
        total_out = subprocess.check_output(["sysctl", "-n", "hw.memsize"]).decode().strip()
        res["total_mb"] = round(int(total_out) / (1024 * 1024), 1)

        # Available RAM from vm_stat
        out = subprocess.check_output(["vm_stat"]).decode()
        page_size = 16384  # default Apple Silicon page size
        pages_free = 0
        pages_inactive = 0
        pages_purgeable = 0
        for line in out.splitlines():
            line = line.strip()
            if "page size of" in line:
                parts = line.split()
                for p in parts:
                    if p.isdigit():
                        page_size = int(p)
            elif line.startswith("Pages free:"):
                pages_free = int(line.split(":")[1].strip().rstrip("."))
            elif line.startswith("Pages inactive:"):
                pages_inactive = int(line.split(":")[1].strip().rstrip("."))
            elif line.startswith("Pages purgeable:"):
                pages_purgeable = int(line.split(":")[1].strip().rstrip("."))

        avail_bytes = (pages_free + pages_inactive + pages_purgeable) * page_size
        res["available_mb"] = round(avail_bytes / (1024 * 1024), 1)
    except Exception as e:
        res["error"] = str(e)
    return res


def measure_disk() -> dict[str, Any]:
    """Measure filesystem disk capacity and free space."""
    usage = shutil.disk_usage(ROOT)
    return {
        "total_gb": round(usage.total / (1024**3), 2),
        "used_gb": round(usage.used / (1024**3), 2),
        "free_gb": round(usage.free / (1024**3), 2),
    }


def measure_database(
    db_url: str = "postgresql://app:app@127.0.0.1:5432/knowledgeops",
) -> dict[str, Any]:
    """Measure PostgreSQL database size, chunk counts, and table sizes."""
    res: dict[str, Any] = {}
    try:
        with psycopg.connect(db_url) as conn:
            cur = conn.execute(
                "SELECT pg_size_pretty(pg_database_size('knowledgeops')), pg_database_size('knowledgeops');"
            )
            pretty, bytes_size = cur.fetchone()
            res["database_size_pretty"] = pretty
            res["database_size_bytes"] = bytes_size

            cur = conn.execute("SELECT count(*) FROM documents;")
            res["documents_count"] = cur.fetchone()[0]

            cur = conn.execute("SELECT count(*) FROM document_versions;")
            res["document_versions_count"] = cur.fetchone()[0]

            cur = conn.execute("SELECT count(*) FROM chunks;")
            res["chunks_count"] = cur.fetchone()[0]
    except Exception as e:
        res["error"] = str(e)
    return res


def measure_models() -> list[dict[str, Any]]:
    """List local Ollama models and their parameters."""
    models: list[dict[str, Any]] = []
    ollama_bin = shutil.which("ollama") or str(Path.home() / ".local" / "ollama" / "ollama")
    try:
        out = subprocess.check_output([ollama_bin, "list"]).decode()
        lines = out.strip().splitlines()
        if len(lines) > 1:
            for line in lines[1:]:
                parts = line.split()
                if len(parts) >= 4:
                    models.append(
                        {
                            "name": parts[0],
                            "id": parts[1],
                            "size": f"{parts[2]} {parts[3]}",
                        }
                    )
    except Exception as e:
        models.append({"error": str(e)})
    return models


def generate_report() -> None:
    ram = measure_ram()
    disk = measure_disk()
    db = measure_database()
    models = measure_models()

    report_data = {
        "ram": ram,
        "disk": disk,
        "database": db,
        "models": models,
    }

    out_json = ROOT / "docs" / "ops" / "resource-report.json"
    out_md = ROOT / "docs" / "ops" / "resource-report.md"

    out_json.write_text(json.dumps(report_data, indent=2), encoding="utf-8")

    md_lines = [
        "# Operational Resource Report",
        "",
        "Real measurements collected by `scripts/ops/resource_report.py`.",
        "",
        "## 1. System Memory (macOS Unified Memory)",
        f"- **Total RAM:** {ram.get('total_mb', 'N/A')} MB",
        f"- **Available Memory (free + inactive + purgeable):** {ram.get('available_mb', 'N/A')} MB",
        "",
        "## 2. Disk Storage",
        f"- **Total Volume:** {disk.get('total_gb', 'N/A')} GB",
        f"- **Used Volume:** {disk.get('used_gb', 'N/A')} GB",
        f"- **Free Disk Space:** {disk.get('free_gb', 'N/A')} GB",
        "",
        "## 3. Database Statistics (PostgreSQL + pgvector)",
        "- **Database Name:** `knowledgeops`",
        f"- **Database Disk Footprint:** {db.get('database_size_pretty', 'N/A')} ({db.get('database_size_bytes', 'N/A')} bytes)",
        f"- **Documents Count:** {db.get('documents_count', 'N/A')}",
        f"- **Document Versions Count:** {db.get('document_versions_count', 'N/A')}",
        f"- **Total Stored Chunks:** {db.get('chunks_count', 'N/A')}",
        "",
        "## 4. Installed Local LLM / Embedding Models",
        "| Model Name | ID | Size |",
        "|---|---|---|",
    ]
    for m in models:
        md_lines.append(
            f"| `{m.get('name', 'N/A')}` | `{m.get('id', 'N/A')}` | {m.get('size', 'N/A')} |"
        )

    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Report generated:\n  - {out_json}\n  - {out_md}")


if __name__ == "__main__":
    generate_report()
