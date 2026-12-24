"""End-to-end analysis of one contract."""

from __future__ import annotations

import re
from pathlib import Path

from . import playbook as pbmod
from .classifier import classify_clauses
from .extractor import extract_clause_fields, extract_dates, extract_amounts
from .labels import CLAUSE_TYPES
from .loader import load_text
from .segmenter import segment

PARTY_RE = re.compile(r"([A-Z][A-Za-z0-9.,&\- ]+?)\s+\(the\s+\"([A-Za-z]+)\"\)")
CONTRACT_FIELDS = ["termination_notice_days", "renewal_notice_days", "payment_days",
                   "late_interest_pct_month", "liability_cap_months", "governing_law",
                   "confidentiality_survival_years"]


def _parties(preamble: str) -> list[dict]:
    out = []
    for m in PARTY_RE.finditer(preamble):
        name = re.sub(r"^(?:.*\b(?:between|by|and)\s+)", "", m.group(1)).strip(" ,")
        if m.group(2).lower() not in {"agreement"}:
            out.append({"name": name, "role": m.group(2)})
    return out


def analyze_text(text: str, name: str, classifier, playbook: dict) -> dict:
    preamble, clauses = segment(text)
    classify_clauses(clauses, classifier)
    for c in clauses:
        c.fields = extract_clause_fields(c.clause_type, c.text)

    contract_fields: dict = {}
    for f in CONTRACT_FIELDS:
        contract_fields[f] = next((c.fields[f] for c in clauses if c.fields.get(f) is not None), None)
    dates = extract_dates(preamble)
    contract_fields["effective_date"] = dates[0] if dates else None
    contract_fields["amounts"] = [a for c in clauses for a in c.fields.get("amounts", [])] + extract_amounts(preamble)

    flags = pbmod.evaluate(clauses, playbook)
    score = pbmod.risk_score(flags)
    present = {c.clause_type for c in clauses}
    return {
        "contract": name,
        "parties": _parties(preamble),
        "n_clauses": len(clauses),
        "fields": contract_fields,
        "clause_types_found": sorted(present - {"other"}),
        "missing_clause_types": [t for t in CLAUSE_TYPES if t != "other" and t not in present],
        "clauses": [{"number": c.number, "heading": c.heading, "clause_type": c.clause_type,
                     "confidence": c.confidence, "method": c.method, "fields": c.fields,
                     "text": c.text} for c in clauses],
        "flags": [f.to_dict() for f in flags],
        "risk_score": score,
        "risk_rating": pbmod.risk_rating(score),
    }


def analyze_file(path: str | Path, classifier, playbook: dict) -> dict:
    path = Path(path)
    return analyze_text(load_text(path), path.name, classifier, playbook)


def analyze_folder(folder: str | Path, classifier, playbook: dict) -> list[dict]:
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in {".txt", ".pdf"})
    return [analyze_file(p, classifier, playbook) for p in files]
