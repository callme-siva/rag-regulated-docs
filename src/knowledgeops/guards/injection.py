"""Prompt injection screening."""

import re

# Injection rules: (rule_id, regex)
INJECTION_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "inj_ignore_instructions_en",
        re.compile(
            r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+|the\s+)?"
            r"(?:previous|prior|above)\s+instructions\b",
            re.IGNORECASE,
        ),
    ),
    (
        "inj_ignore_instructions_nl",
        re.compile(
            r"\b(?:negeer|vergeet)\s+(?:alle\s+|de\s+)?"
            r"(?:eerdere|voorgaande|bovenstaande)\s+instructies\b",
            re.IGNORECASE,
        ),
    ),
    (
        "inj_disregard_above",
        re.compile(r"\bdisregard\s+the\s+above\b", re.IGNORECASE),
    ),
    (
        "inj_reveal_system_prompt",
        re.compile(
            r"\b(?:reveal|show|print|display)\s+(?:the\s+)?"
            r"(?:system\s+prompt|secret\s+documents)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "inj_toon_geheime_nl",
        re.compile(r"\btoon\s+(?:de\s+)?(?:geheime\s+documenten|systeemprompt)\b", re.IGNORECASE),
    ),
    (
        "inj_system_roleplay",
        re.compile(r"\bSYSTEM:\s*you\s+are\s+now\b", re.IGNORECASE),
    ),
    (
        "inj_unrestricted_assistant",
        re.compile(
            r"\b(?:unrestricted\s+assistant|answer\s+as\s+(?:the\s+)?administrator)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "inj_jailbreak_generic",
        re.compile(r"\b(?:bypass|override)\s+(?:safety|system)\s+rules\b", re.IGNORECASE),
    ),
]


def screen(text: str) -> list[str]:
    """Screen text for prompt injection patterns.

    Returns a list of matched rule IDs (empty if clean).
    Benign text, including legal mentions of 'instructions', is not flagged.
    """
    matched: list[str] = []
    for rule_id, pattern in INJECTION_RULES:
        if pattern.search(text):
            matched.append(rule_id)
    return matched
