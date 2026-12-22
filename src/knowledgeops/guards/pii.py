"""PII redaction guardrail."""

import re
from dataclasses import dataclass


@dataclass
class RedactionResult:
    text: str
    counts: dict[str, int]


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")

# Dutch and international IBANs (allowing space-separated blocks)
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:\s+[A-Z0-9]{4}){2,6}(?:\s+[A-Z0-9]{1,4})?\b")

# Phone numbers: +31 format or Dutch 06 / 010 / 020 etc.
PHONE_RE = re.compile(
    r"(?:\+31[\s.-]?(?:\(0\))?[\s.-]?\d{1,3}[\s.-]?\d{3,4}[\s.-]?\d{3,4}|\b0[1-9]\d?[\s.-]?\d{3,4}[\s.-]?\d{3,4}\b)"
)

# 8 or 9 digit number candidate for BSN
BSN_CANDIDATE_RE = re.compile(r"\b\d{8,9}\b")

# Dates: YYYY-MM-DD or DD-MM-YYYY
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{2}-\d{2}-\d{4}\b")


def is_valid_bsn(bsn_str: str) -> bool:
    """Validate 11-proof for Dutch Burgerservicenummer (BSN)."""
    if len(bsn_str) == 8:
        bsn_str = "0" + bsn_str
    elif len(bsn_str) != 9:
        return False

    digits = [int(c) for c in bsn_str]
    total = sum((9 - i) * digits[i] for i in range(8)) - digits[8]
    return total > 0 and (total % 11 == 0)


def redact(text: str) -> RedactionResult:
    """Redact email, iban, bsn, and phone numbers from text."""
    counts: dict[str, int] = {}
    result = text

    # Protect dates first by temporarily substituting them if needed,
    # or ensure BSN / phone patterns don't match dates.
    # Notice: 2025-01-17 has dashes, so \b\d{8,9}\b will not match.
    # But phone regex could potentially match if not careful.

    # 1. Emails
    emails = EMAIL_RE.findall(result)
    if emails:
        counts["email"] = len(emails)
        for email in emails:
            result = result.replace(email, "[REDACTED:email]")

    # 2. IBANs
    ibans = IBAN_RE.findall(result)
    if ibans:
        counts["iban"] = len(ibans)
        for iban in ibans:
            result = result.replace(iban, "[REDACTED:iban]")

    # 3. Phones
    # Avoid matching dates or article numbers
    phones = []
    for match in PHONE_RE.finditer(result):
        matched_str = match.group()
        # Verify it's not part of an already redacted tag or date
        if "[REDACTED" in matched_str:
            continue
        # Also ensure it has enough digits to be a phone number (at least 9 digits)
        digits_only = re.sub(r"\D", "", matched_str)
        if len(digits_only) >= 9:
            phones.append(matched_str)

    if phones:
        counts["phone"] = len(phones)
        for phone in phones:
            result = result.replace(phone, "[REDACTED:phone]")

    # 4. BSN with 11-proof
    bsn_matches = []
    for match in BSN_CANDIDATE_RE.finditer(result):
        cand = match.group()
        if is_valid_bsn(cand):
            bsn_matches.append(cand)

    if bsn_matches:
        counts["bsn"] = len(bsn_matches)
        for bsn in bsn_matches:
            result = result.replace(bsn, "[REDACTED:bsn]")

    return RedactionResult(text=result, counts=counts)
