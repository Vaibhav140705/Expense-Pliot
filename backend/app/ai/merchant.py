from __future__ import annotations

import re
import unicodedata


_ALIASES = (
    (re.compile(r"^(?:AMZN\s+MKTP(?:\s+US)?(?:\s+[A-Z0-9*]+)?|AMZN\s+DIGITAL|AMAZON(?:\.COM)?(?:\s+PAY)?|AMAZON\s+MARKETPLACE)$", re.I), "Amazon"),
    (re.compile(r"^UBER\s*EATS$", re.I), "Uber Eats"),
    (re.compile(r"^(?:UBER\s*TRIP|UBER)$", re.I), "Uber"),
    (re.compile(r"^(?:THE\s+)?HOME\s+DEPOT(?:\s|$).*$", re.I), "The Home Depot"),
    (re.compile(r"^STARBUCKS(?:\s|$).*$", re.I), "Starbucks"),
)


def clean_merchant(value: str | None) -> str | None:
    if value is None:
        return None
    collapsed = " ".join(unicodedata.normalize("NFKC", value).split())
    if not collapsed:
        return None
    for pattern, canonical in _ALIASES:
        if pattern.fullmatch(collapsed):
            return canonical
    return collapsed[:255]


def merchant_key(value: str | None) -> str | None:
    cleaned = clean_merchant(value)
    return cleaned.casefold() if cleaned else None

