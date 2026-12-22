"""Output policy guardrail."""

import re
from dataclasses import dataclass

MAPPING_DISCLAIMER = (
    "\n\n[MAPPING DISCLAIMER: Mappings represent organizational interpretation, "
    "not official regulatory law.]"
)

# Regex to detect advice or compliance verdicts
COMPLIANCE_VERDICT_RE = re.compile(
    r"\b(?:you\s+are|u\s+bent|je\s+bent)\s+(?:fully\s+|geheel\s+|volledig\s+)?compliant\b",
    re.IGNORECASE,
)


@dataclass
class PolicyResult:
    text: str
    violations: list[str]


def apply_output_policy(text: str, labels: set[str]) -> PolicyResult:
    """Enforce output policy: flag advice/verdicts and append mapping disclaimers."""
    violations: list[str] = []

    if COMPLIANCE_VERDICT_RE.search(text):
        violations.append("advice_compliance_verdict")

    final_text = text
    if "MAPPING" in labels:
        final_text = final_text + MAPPING_DISCLAIMER

    return PolicyResult(text=final_text, violations=violations)
