"""Conservative, transparent extraction of common receipt fields from OCR text."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


CONFIDENCE_THRESHOLD = 0.70
MONEY = re.compile(r"(?<!\w)(?:[$€£]\s*)?(-?\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})(?!\w)")
DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")
CURRENCY_SYMBOLS = ("$", "€", "£")


def extract_fields(raw_text: str, line_confidences: tuple[float | None, ...] | None = None) -> tuple[dict[str, str | None], dict[str, float]]:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    merchant = next((line[:255] for line in lines[:5] if any(ch.isalpha() for ch in line)), None)
    values: dict[str, str | None] = {
        "merchant": merchant,
        "date": None,
        "subtotal": None,
        "tax": None,
        "total": None,
        "currency": None,
    }
    confidence: dict[str, float] = {}
    for index, line in enumerate(lines):
        match = MONEY.search(line)
        if not match:
            continue
        try:
            amount = Decimal(match.group(1).replace(",", ""))
        except InvalidOperation:
            continue
        lower = line.casefold()
        field = "subtotal" if "subtotal" in lower else "total" if re.search(r"\btotal\b|amount due|balance due", lower) else "tax" if "tax" in lower else None
        if field and values[field] is None:
            values[field] = str(amount.quantize(Decimal("0.01")))
            if line_confidences and index < len(line_confidences) and line_confidences[index] is not None:
                confidence[field] = line_confidences[index]
        if values["currency"] is None:
            symbol = next((symbol for symbol in CURRENCY_SYMBOLS if symbol in line), None)
            code = re.search(r"\b(USD|EUR|GBP|CAD|AUD|INR)\b", line.upper())
            if symbol:
                # Keep currency symbols as evidence; '$' alone cannot establish
                # USD versus CAD/AUD/etc. Do not silently convert it to a code.
                values["currency"] = symbol
                if line_confidences and index < len(line_confidences) and line_confidences[index] is not None:
                    confidence["currency"] = line_confidences[index]
            elif code:
                values["currency"] = code.group(1)
                if line_confidences and index < len(line_confidences) and line_confidences[index] is not None:
                    confidence["currency"] = line_confidences[index]
    for index, line in enumerate(lines):
        date_match = DATE.search(line)
        if date_match:
            values["date"] = date_match.group(1)
            if line_confidences and index < len(line_confidences) and line_confidences[index] is not None:
                confidence["date"] = line_confidences[index]
            break
    if merchant:
        merchant_index = next((index for index, line in enumerate(lines[:5]) if line[:255] == merchant), None)
        if merchant_index is not None and line_confidences and merchant_index < len(line_confidences) and line_confidences[merchant_index] is not None:
            confidence["merchant"] = line_confidences[merchant_index]
    return values, confidence


def requires_review(confidence: dict[str, float], threshold: float = CONFIDENCE_THRESHOLD) -> bool:
    required = ("merchant", "date", "total")
    return any(confidence.get(field, 0.0) < threshold for field in required)
