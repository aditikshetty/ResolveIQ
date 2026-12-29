"""Extract structured entities (IDs, amounts, emails, error codes, timeframes) from conversations."""

from __future__ import annotations

import re
from typing import Any

PATTERNS: dict[str, re.Pattern[str]] = {
    "order_ids": re.compile(
        r"\b(?:ORD[-_ ]?\d{4,10}|#\d{5,10})\b|(?<=\border\s)(?:#|no\.?\s*|id\s*|number\s*)?:?\s*([A-Z0-9-]{5,12})",
        re.IGNORECASE,
    ),
    "invoice_ids": re.compile(
        r"\b(?:INV|TXN|REC|REF|TKT|CASE)[-_ ]?\d{3,10}(?:[-_]\d{2,6})?\b",
        re.IGNORECASE,
    ),
    "amounts": re.compile(
        r"(?:[$€£₹]\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\b\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?\s?(?:USD|EUR|GBP|INR)\b)",
        re.IGNORECASE,
    ),
    "emails": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phones": re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"),
    "error_codes": re.compile(
        r"\b(?:ERR[-_ ]?[A-Z0-9_]{2,12}|HTTP\s?\d{3}|(?:error|code)\s+(?:code\s+)?\d{3,4}|0x[0-9A-Fa-f]{4,8})\b",
        re.IGNORECASE,
    ),
    "timeframes": re.compile(
        r"\b(?:\d+\s+(?:minute|minutes|hour|hours|day|days|week|weeks|month|months)\s*(?:ago|late|past|pending)?|"
        r"today|yesterday|tonight|this morning|last night|last week|last month|immediately|right away)\b",
        re.IGNORECASE,
    ),
}


def _dedupe(items: list[str], limit: int = 8) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = re.sub(r"\s+", " ", item).strip(" .,;:")
        key = clean.lower()
        if clean and key not in seen:
            seen.add(key)
            out.append(clean)
        if len(out) >= limit:
            break
    return out


def extract_entities(text: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for key, pattern in PATTERNS.items():
        matches = [
            (m.group(1) if m.lastindex and m.group(1) else m.group(0))
            for m in pattern.finditer(text or "")
        ]
        cleaned = _dedupe(matches)
        if cleaned:
            result[key] = cleaned

    # Clean noisy "order is" accidental matches
    if "order_ids" in result:
        result["order_ids"] = [
            o for o in result["order_ids"] if any(ch.isdigit() for ch in o)
        ]
        if not result["order_ids"]:
            del result["order_ids"]

    return result


def summarize_entities_count(entities: dict[str, Any]) -> int:
    return sum(len(v) for v in entities.values() if isinstance(v, list))
