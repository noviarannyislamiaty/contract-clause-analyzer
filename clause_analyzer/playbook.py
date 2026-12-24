"""Configurable risk playbook: load JSON rules and evaluate them on analysed clauses."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path

from .labels import SEVERITY_WEIGHT
from .segmenter import Clause

DEFAULT_PLAYBOOK = Path(__file__).resolve().parent.parent / "config" / "playbook.json"
CONDITION_TYPES = {"regex_present", "regex_absent", "field_lt", "field_gt", "field_not_in", "clause_missing"}


@dataclass
class RiskFlag:
    rule_id: str
    severity: str
    title: str
    description: str
    clause_type: str
    clause_number: str | None
    evidence: str

    def to_dict(self) -> dict:
        return asdict(self)


def load_playbook(path: str | Path | None = None) -> dict:
    data = json.loads(Path(path or DEFAULT_PLAYBOOK).read_text(encoding="utf-8"))
    validate_playbook(data)
    return data


def validate_playbook(pb: dict) -> None:
    seen = set()
    for rule in pb.get("rules", []):
        for key in ("id", "clause_type", "severity", "conditions"):
            if key not in rule:
                raise ValueError(f"Rule {rule.get('id', '?')} missing '{key}'")
        if rule["id"] in seen:
            raise ValueError(f"Duplicate rule id {rule['id']}")
        seen.add(rule["id"])
        if rule["severity"] not in SEVERITY_WEIGHT:
            raise ValueError(f"Rule {rule['id']}: unknown severity {rule['severity']}")
        for cond in rule["conditions"]:
            if cond.get("type") not in CONDITION_TYPES:
                raise ValueError(f"Rule {rule['id']}: unknown condition type {cond.get('type')}")


def _cond_ok(cond: dict, clause: Clause, pb: dict) -> bool:
    ctype = cond["type"]
    if ctype == "regex_present":
        return re.search(cond["pattern"], clause.text, re.I) is not None
    if ctype == "regex_absent":
        return re.search(cond["pattern"], clause.text, re.I) is None
    value = clause.fields.get(cond.get("field", ""))
    if value is None:
        return False
    if ctype == "field_lt":
        return value < cond["value"]
    if ctype == "field_gt":
        return value > cond["value"]
    if ctype == "field_not_in":
        allowed = cond.get("values") or pb.get(cond.get("list_ref", ""), [])
        return str(value).lower() not in {a.lower() for a in allowed}
    return False


def _evidence(clause: Clause, cond_list: list[dict]) -> str:
    for cond in cond_list:
        if cond["type"] == "regex_present":
            m = re.search(cond["pattern"], clause.text, re.I)
            if m:
                a, b = max(0, m.start() - 30), min(len(clause.text), m.end() + 50)
                return ("..." if a else "") + clause.text[a:b] + ("..." if b < len(clause.text) else "")
        if cond["type"].startswith("field_"):
            return f"{cond['field']} = {clause.fields.get(cond['field'])}"
    return clause.text[:160] + ("..." if len(clause.text) > 160 else "")


def evaluate(clauses: list[Clause], pb: dict) -> list[RiskFlag]:
    flags: list[RiskFlag] = []
    present = {c.clause_type for c in clauses}
    for rule in pb["rules"]:
        conds = rule["conditions"]
        if any(c["type"] == "clause_missing" for c in conds):
            if rule["clause_type"] not in present:
                flags.append(RiskFlag(rule["id"], rule["severity"], rule.get("title", rule["id"]),
                                      rule.get("description", ""), rule["clause_type"], None,
                                      f"No '{rule['clause_type']}' clause found in the contract."))
            continue
        for clause in clauses:
            if clause.clause_type != rule["clause_type"]:
                continue
            if all(_cond_ok(c, clause, pb) for c in conds):
                flags.append(RiskFlag(rule["id"], rule["severity"], rule.get("title", rule["id"]),
                                      rule.get("description", ""), rule["clause_type"], clause.number,
                                      _evidence(clause, conds)))
    return flags


def risk_score(flags: list[RiskFlag]) -> int:
    return sum(SEVERITY_WEIGHT[f.severity] for f in flags)


def risk_rating(score: int) -> str:
    if score >= 12:
        return "HIGH"
    if score >= 5:
        return "MEDIUM"
    return "LOW"
