import copy
import json

import pytest

from clause_analyzer.classifier import RuleClassifier, TfidfClassifier
from clause_analyzer.playbook import evaluate, validate_playbook
from clause_analyzer.segmenter import Clause
from clause_analyzer.training_data import generate
from conftest import STRESS


def test_rule_classifier_uses_heading_and_body():
    r = RuleClassifier()
    assert r.predict_one("TERM AND RENEWAL", "renews automatically for 12 months").label == "auto_renewal"
    assert r.predict_one("TERM", "This Agreement shall renew automatically each year unless terminated").label == "auto_renewal"
    assert r.predict_one("NOTICES", "Notices must be sent by email.").label == "other"


def test_training_data_is_deterministic_and_balanced():
    a, b = generate(10, seed=3), generate(10, seed=3)
    assert a == b
    labels = [y for _, y in a]
    assert len(set(labels)) == 9 and all(labels.count(l) == 10 for l in set(labels))


def test_hybrid_beats_rules_on_stress_set(hybrid):
    items = json.loads(STRESS.read_text())["items"]
    acc = lambda m: sum(m.predict_one(i["heading"], i["text"]).label == i["label"] for i in items) / len(items)
    assert acc(hybrid) > acc(RuleClassifier()) + 0.3
    assert acc(TfidfClassifier()) >= 0.8


def _clause(ctype, text, **fields):
    c = Clause(number="1", heading=ctype, text=text, clause_type=ctype)
    c.fields = fields
    return c


def test_playbook_field_and_regex_rules(playbook):
    clauses = [
        _clause("payment_terms", "pay within 10 days, 2% per month", payment_days=10, late_interest_pct_month=2.0),
        _clause("liability_cap", "The Client's liability shall be unlimited."),
        _clause("confidentiality", "survives 5 years", confidentiality_survival_years=5),
    ]
    ids = {f.rule_id for f in evaluate(clauses, playbook)}
    assert {"R07", "R08", "R04"} <= ids
    assert "R10" not in ids and "R12" not in ids and "R05" not in ids


def test_missing_clause_rule_and_none_fields_do_not_flag(playbook):
    clauses = [_clause("payment_terms", "fees apply", payment_days=None)]
    ids = {f.rule_id for f in evaluate(clauses, playbook)}
    assert {"R05", "R12"} <= ids
    assert "R07" not in ids


def test_mutual_indemnity_not_flagged_as_one_sided(playbook):
    mutual = _clause("indemnity", "The Provider shall defend the Customer. The Customer shall indemnify the Provider.")
    one_sided = _clause("indemnity", "The Customer shall indemnify the Provider against all claims.")
    assert "R06" not in {f.rule_id for f in evaluate([mutual], playbook)}
    assert "R06" in {f.rule_id for f in evaluate([one_sided], playbook)}


def test_playbook_is_configurable(playbook):
    pb = copy.deepcopy(playbook)
    pb["preferred_governing_law"].append("Nevada")
    c = _clause("governing_law", "laws of the State of Nevada", governing_law="Nevada")
    assert "R09" in {f.rule_id for f in evaluate([c], playbook)}
    assert "R09" not in {f.rule_id for f in evaluate([c], pb)}


def test_invalid_playbook_rejected(playbook):
    bad = copy.deepcopy(playbook)
    bad["rules"][0]["severity"] = "catastrophic"
    with pytest.raises(ValueError):
        validate_playbook(bad)
    bad = copy.deepcopy(playbook)
    bad["rules"].append(copy.deepcopy(bad["rules"][0]))
    with pytest.raises(ValueError):
        validate_playbook(bad)
