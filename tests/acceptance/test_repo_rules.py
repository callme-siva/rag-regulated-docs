"""Repository rules: small core dependencies, and a held-out set that cannot change silently."""

import hashlib
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_core_dependencies_exclude_agpl_and_langchain() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    deps = " ".join(project["dependencies"]).lower()
    for banned in ("pymupdf", "fitz", "langchain", "llama-index", "llama_index", "openai"):
        assert banned not in deps


def test_heldout_sets_are_hash_locked() -> None:
    locks = sorted((ROOT / "evals/datasets").rglob("SHA256SUMS"))
    assert len(locks) == 3
    for lock in locks:
        for f in lock.parent.glob("*.jsonl"):
            assert f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}" in lock.read_text()
