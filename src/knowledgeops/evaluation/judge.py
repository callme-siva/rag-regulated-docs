"""Judge calibration and evaluation support using local LLM.

Follows ADR-0012: Own judge prompt on local model with Cohen's kappa
measured against human-labelled calibration pairs.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from knowledgeops.evaluation.metrics import cohens_kappa
from knowledgeops.providers.base import ChatMessage, LLMProvider
from knowledgeops.providers.registry import get_llm

JUDGE_PROMPT = """You are an objective evaluation judge assessing factual claim support.
Given a CLAIM and a supporting PASSAGE, determine whether the claim is fully supported.
A claim is supported ONLY IF every fact, number, deadline, or requirement in the claim
is directly stated in or logically entailed by the passage.
If the claim asserts information not present, contradicts the passage, or exaggerates,
it is NOT supported.

Respond ONLY with valid JSON in this exact format:
{{"supported": true, "reason": "one brief sentence"}}
or {{"supported": false, "reason": "one brief sentence"}}

CLAIM:
{claim}

PASSAGE:
{passage}
"""


JUDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "supported": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["supported"],
}


def judge_claim_support(
    claim: str, passage: str, llm: LLMProvider | None = None
) -> tuple[bool, str]:
    """Judge whether a claim is supported by a passage using the local LLM."""
    llm = llm or get_llm()
    prompt = JUDGE_PROMPT.format(claim=claim, passage=passage)

    try:
        res = llm.chat(
            messages=[ChatMessage(role="user", content=prompt)],
            json_schema=JUDGE_SCHEMA,
            temperature=0.0,
        )
        if res.data:
            data = res.data
        else:
            data = json.loads(res.text)
        supported = bool(data.get("supported", False))
        reason = str(data.get("reason", ""))
        return supported, reason
    except Exception as e:
        return False, f"judge_error: {e}"


def calibrate_judge(
    calibration_file: Path | str,
    llm: LLMProvider | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    """Run calibration against calibration pairs and compute Cohen's kappa.

    Report Cohen's kappa of the judge against these labels,
    plus accuracy per negative_type (shows which errors the judge misses),
    stated as 'against Claude-written draft labels'.
    """
    llm = llm or get_llm()
    path = Path(calibration_file)

    cache_path = path.with_suffix(".cache.json")
    file_bytes = path.read_bytes()
    current_hash = hashlib.sha256(file_bytes).hexdigest()
    if cache_path.exists() and limit is None:
        try:
            cached_data = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached_data.get("hash") == current_hash:
                return cached_data["result"]  # type: ignore[no-any-return]
        except Exception:  # noqa: S110
            pass

    items: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))

    if limit is not None:
        items = items[:limit]

    human_labels: list[int] = []
    judge_preds: list[int] = []
    results: list[dict[str, Any]] = []
    negative_type_stats: dict[str, dict[str, int]] = {}

    for item in items:
        claim = item["claim"]
        passage = item["passage"]
        if "label" in item:
            expected_supported = item["label"] == "supported"
        else:
            expected_supported = bool(item.get("supported", False))

        human_labels.append(1 if expected_supported else 0)

        pred_supported, reason = judge_claim_support(claim, passage, llm=llm)
        judge_preds.append(1 if pred_supported else 0)

        match = pred_supported == expected_supported
        neg_type = item.get("negative_type")
        if not expected_supported and neg_type:
            if neg_type not in negative_type_stats:
                negative_type_stats[neg_type] = {"total": 0, "correct": 0}
            negative_type_stats[neg_type]["total"] += 1
            if match:
                negative_type_stats[neg_type]["correct"] += 1

        results.append(
            {
                "id": item.get("id"),
                "claim": claim,
                "expected": expected_supported,
                "predicted": pred_supported,
                "match": match,
                "negative_type": neg_type,
                "reason": reason,
            }
        )

    kappa = cohens_kappa(human_labels, judge_preds)
    accuracy = sum(1 for r in results if r["match"]) / len(results) if results else 0.0

    acc_by_neg = {
        nt: {
            "total": s["total"],
            "correct": s["correct"],
            "accuracy": s["correct"] / s["total"] if s["total"] > 0 else 0.0,
        }
        for nt, s in sorted(negative_type_stats.items())
    }

    supported_items = [r for r in results if r["expected"]]
    unsupported_items = [r for r in results if not r["expected"]]

    res_data = {
        "dataset_path": str(path),
        "total_pairs": len(items),
        "accuracy": accuracy,
        "cohens_kappa": kappa,
        "supported_accuracy": (
            sum(1 for r in supported_items if r["match"]) / len(supported_items)
            if supported_items
            else 0.0
        ),
        "unsupported_accuracy": (
            sum(1 for r in unsupported_items if r["match"]) / len(unsupported_items)
            if unsupported_items
            else 0.0
        ),
        "accuracy_by_negative_type": acc_by_neg,
        "note": "against Claude-written draft labels",
        "results": results,
    }

    if limit is None:
        try:
            cache_path.write_text(
                json.dumps({"hash": current_hash, "result": res_data}, indent=2),
                encoding="utf-8",
            )
        except Exception:  # noqa: S110
            pass

    return res_data
