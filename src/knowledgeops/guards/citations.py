"""Citation validation guardrail."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class CitedChunk:
    chunk_id: str
    allowed_roles: tuple[str, ...] = ()
    effective_from: date = date.min
    effective_to: date | None = None


@dataclass(frozen=True)
class Claim:
    text: str
    chunk_ids: list[str]


@dataclass
class ValidationResult:
    valid: list[Claim]
    rejected: list[tuple[int, str]]  # [(claim_index, failure_reason)]


def validate_citations(
    claims: list[Claim],
    retrieved: dict[str, CitedChunk],
    known_ids: set[str],
    user_roles: set[str],
    as_of: date,
) -> ValidationResult:
    """Validate citations against retrieved passages, permissions and validity dates.

    Check order per chunk:
      1. no_citation (empty chunk_ids)
      2. unknown_chunk (not in known_ids or retrieved)
      3. not_retrieved (in known_ids but not in retrieved)
      4. not_authorised (allowed_roles non-empty and user has no matching role)
      5. version_not_in_force (as_of < effective_from or as_of >= effective_to)

    A claim is rejected on its first failing chunk.
    """
    valid: list[Claim] = []
    rejected: list[tuple[int, str]] = []

    for idx, claim in enumerate(claims):
        if not claim.chunk_ids:
            rejected.append((idx, "no_citation"))
            continue

        claim_failed = False
        for chunk_id in claim.chunk_ids:
            if chunk_id not in known_ids and chunk_id not in retrieved:
                rejected.append((idx, "unknown_chunk"))
                claim_failed = True
                break

            if chunk_id not in retrieved:
                rejected.append((idx, "not_retrieved"))
                claim_failed = True
                break

            chunk = retrieved[chunk_id]
            # Empty allowed_roles means anyone has access
            if chunk.allowed_roles and not set(chunk.allowed_roles).intersection(user_roles):
                rejected.append((idx, "not_authorised"))
                claim_failed = True
                break

            if as_of < chunk.effective_from or (
                chunk.effective_to is not None and as_of >= chunk.effective_to
            ):
                rejected.append((idx, "version_not_in_force"))
                claim_failed = True
                break

        if not claim_failed:
            valid.append(claim)

    return ValidationResult(valid=valid, rejected=rejected)
