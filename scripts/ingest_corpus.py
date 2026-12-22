"""Idempotent ingestion script for every sector corpus."""

import json
from datetime import date
from pathlib import Path

import psycopg
import yaml

from knowledgeops.config import get_settings
from knowledgeops.ingestion.worker import run_worker_until_empty
from knowledgeops.providers.registry import get_embedder

ROOT = Path(__file__).resolve().parents[1]
CORPUS_ROOT = ROOT / "corpus"
SECTORS = ("banking", "telecom", "insurance")


def parse_front_matter(content: str) -> tuple[dict, str]:
    """Parse YAML front matter from a Markdown document."""
    if not content.startswith("---"):
        return {}, content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content

    front_raw = parts[1].strip()
    body = parts[2].strip()
    meta = yaml.safe_load(front_raw) or {}
    return meta, body


def ingest_corpus(db_url: str | None = None, sectors: tuple[str, ...] = SECTORS) -> int:
    url = db_url or get_settings().database_url
    embedder = get_embedder()

    md_files: list[tuple[str, Path]] = []
    for sector in sectors:
        for sub in ("official", "synthetic", "mapping"):
            d = CORPUS_ROOT / sector / sub
            if d.exists():
                md_files.extend((sector, p) for p in sorted(d.glob("*.md")))

    print(f"Found {len(md_files)} markdown files across corpus directories.")

    enqueued = 0
    with psycopg.connect(url, autocommit=True) as conn:
        for sector, md_path in md_files:
            content = md_path.read_text(encoding="utf-8")
            meta, body = parse_front_matter(content)
            if not meta:
                print(f"Skipping {md_path.name}: no front matter")
                continue
            if meta.setdefault("sector", sector) != sector:
                raise ValueError(f"{md_path}: front matter sector {meta['sector']} != {sector}")

            # Ensure required types in meta
            if "effective_from" in meta and isinstance(meta["effective_from"], str):
                meta["effective_from"] = date.fromisoformat(meta["effective_from"]).isoformat()
            if (
                "effective_to" in meta
                and meta["effective_to"]
                and isinstance(meta["effective_to"], str)
            ):
                meta["effective_to"] = date.fromisoformat(meta["effective_to"]).isoformat()
            if (
                "applies_from" in meta
                and meta["applies_from"]
                and isinstance(meta["applies_from"], str)
            ):
                meta["applies_from"] = date.fromisoformat(meta["applies_from"]).isoformat()
            if "retrieved_on" in meta and isinstance(meta["retrieved_on"], str):
                meta["retrieved_on"] = date.fromisoformat(meta["retrieved_on"]).isoformat()

            payload = {
                "metadata": meta,
                "text": body,
                "filename": md_path.name,
                "chunk_strategy": "structured",
            }

            conn.execute(
                """INSERT INTO jobs (kind, payload, status)
                   VALUES ('ingest', %s, 'queued')""",
                (json.dumps(payload),),
            )
            enqueued += 1

    print(f"Enqueued {enqueued} ingestion jobs. Running worker...")
    processed = run_worker_until_empty(db_url=url, embedder=embedder)
    print(f"Ingestion complete. Processed {processed} jobs.")
    return processed


if __name__ == "__main__":
    import sys

    ingest_corpus(sectors=tuple(sys.argv[1:]) or SECTORS)
