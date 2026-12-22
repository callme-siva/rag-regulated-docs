"""Language detection using Dutch stopword frequency ratio."""

import re

DUTCH_STOPWORDS = {
    "de",
    "het",
    "een",
    "en",
    "van",
    "ik",
    "te",
    "dat",
    "die",
    "in",
    "is",
    "op",
    "maar",
    "voor",
    "met",
    "zijn",
    "was",
    "aan",
    "als",
    "naar",
    "dan",
    "niet",
    "om",
    "wie",
    "wat",
    "welke",
    "welk",
    "waar",
    "wanneer",
    "hoe",
    "u",
    "je",
    "over",
    "worden",
    "wordt",
    "werd",
    "door",
    "bij",
    "ook",
    "uit",
    "nog",
    "er",
    "binnen",
    "moet",
    "moeten",
    "gold",
    "regel",
    "volgens",
    "beleid",
    "procedure",
    "verordening",
    "termijn",
    "gemeld",
}


def detect_language(text: str) -> str:
    """Deterministic language detection (English vs Dutch) without heavy models."""
    words = re.findall(r"\b[a-zA-ZÀ-ÿ]+\b", text.lower())
    if not words:
        return "en"

    dutch_count = sum(1 for w in words if w in DUTCH_STOPWORDS)
    ratio = dutch_count / len(words)

    # If at least 15% of words or >= 2 distinctive stopwords are Dutch
    if ratio >= 0.15 or (dutch_count >= 2 and len(words) <= 10):
        return "nl"

    return "en"
