"""Abstention guardrail."""

from dataclasses import dataclass


@dataclass
class AbstainDecision:
    abstain: bool
    reason: str | None


def decide_abstention(
    top_score: float | None, n_valid_claims: int, threshold: float = 0.5
) -> AbstainDecision:
    """Decide whether to abstain based on retrieval score and valid claim count.

    Never relies on the model's self-reported abstain flag.
    Reasons:
      - 'no_evidence': top_score is None
      - 'low_evidence': top_score < threshold
      - 'no_supported_claims': top_score >= threshold but n_valid_claims == 0
    """
    if top_score is None:
        return AbstainDecision(abstain=True, reason="no_evidence")

    if top_score < threshold:
        return AbstainDecision(abstain=True, reason="low_evidence")

    if n_valid_claims == 0:
        return AbstainDecision(abstain=True, reason="no_supported_claims")

    return AbstainDecision(abstain=False, reason=None)
