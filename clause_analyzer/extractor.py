"""Regex-based extraction of key contract fields (dates, notice periods, amounts...)."""

from __future__ import annotations

import re
from datetime import date

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], start=1)}

_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14, "fifteen": 15,
    "twenty": 20, "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90,
}
_WORD_NUM_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")(?![\w-])(?!\s*\()", re.I)

CURRENCY_RE = re.compile(r"(USD|EUR|GBP|AUD|SGD|\$|€|£)\s?(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)")
DATE_DMY_RE = re.compile(r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b", re.I)
DATE_MDY_RE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s*(\d{4})\b", re.I)
DATE_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

NUM = r"(?:[a-z][a-z\- ]*?\s)?\(?(\d+)\)?"


def words_to_digits(text: str) -> str:
    """Turn bare number words ("fifteen days") into digits; keeps "fifteen (15)" as-is."""
    return _WORD_NUM_RE.sub(lambda m: str(_WORDS[m.group(1).lower()]), text)


def extract_dates(text: str) -> list[str]:
    found: list[tuple[int, str]] = []
    for m in DATE_DMY_RE.finditer(text):
        d = date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        found.append((m.start(), d.isoformat()))
    for m in DATE_MDY_RE.finditer(text):
        d = date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
        found.append((m.start(), d.isoformat()))
    for m in DATE_ISO_RE.finditer(text):
        try:
            found.append((m.start(), date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()))
        except ValueError:
            pass
    return [d for _, d in sorted(found)]


def extract_amounts(text: str) -> list[dict]:
    out = []
    for m in CURRENCY_RE.finditer(text):
        cur = {"$": "USD", "€": "EUR", "£": "GBP"}.get(m.group(1), m.group(1))
        out.append({"currency": cur, "amount": float(m.group(2).replace(",", ""))})
    return out


def _first_int(pattern: str, text: str) -> int | None:
    m = re.search(pattern, text, re.I)
    return int(m.group(1)) if m else None


def termination_notice_days(text: str) -> int | None:
    t = words_to_digits(text)
    return _first_int(r"\(?(\d+)\)?\s*days'?\s*(?:prior\s+)?(?:written\s+)?(?:after\s+written\s+)?notice", t)


def renewal_notice_days(text: str) -> int | None:
    t = words_to_digits(text)
    return _first_int(r"\(?(\d+)\)?\s*days'?\s*(?:prior\s+)?(?:written\s+)?(?:notice|prior|before)", t)


def payment_days(text: str) -> int | None:
    t = words_to_digits(text)
    v = _first_int(r"within\s+" + NUM + r"\s*(?:calendar\s+|business\s+)?days", t)
    if v is None:
        v = _first_int(r"\bnet\s*(\d+)\b", t)
    return v


def late_interest_pct_month(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:per\s+month|a\s+month|monthly)", text, re.I)
    return float(m.group(1)) if m else None


def liability_cap_months(text: str) -> int | None:
    t = words_to_digits(text)
    return _first_int(r"(?:in|during)\s+the\s+" + NUM + r"\s*months?\s+(?:preceding|prior|before)", t)


_LAW_RE = re.compile(
    r"(?i:laws?)\s+(?i:of)\s+(?:(?i:the)\s+)?(?:(?i:state|commonwealth|province)\s+(?i:of)\s+)?"
    r"([A-Z][A-Za-z]*(?:\s+(?:and\s+)?[A-Z][A-Za-z]*)*)")


def governing_law(text: str) -> str | None:
    m = _LAW_RE.search(text)
    return m.group(1).strip() if m else None


def survival_years(text: str) -> int | None:
    t = words_to_digits(text)
    return _first_int(r"\(?(\d+)\)?\s*years?", t)


FIELD_EXTRACTORS = {
    "termination": {"termination_notice_days": termination_notice_days},
    "auto_renewal": {"renewal_notice_days": renewal_notice_days},
    "payment_terms": {"payment_days": payment_days, "late_interest_pct_month": late_interest_pct_month},
    "liability_cap": {"liability_cap_months": liability_cap_months},
    "governing_law": {"governing_law": governing_law},
    "confidentiality": {"confidentiality_survival_years": survival_years},
}


def extract_clause_fields(clause_type: str, text: str) -> dict:
    fields = {name: fn(text) for name, fn in FIELD_EXTRACTORS.get(clause_type, {}).items()}
    amounts = extract_amounts(text)
    if amounts:
        fields["amounts"] = amounts
    dates = extract_dates(text)
    if dates:
        fields["dates"] = dates
    return fields
