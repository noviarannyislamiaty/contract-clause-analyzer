"""Evaluate classifiers, field extraction and risk flags against the hand-written gold set."""

from __future__ import annotations

import json
from pathlib import Path

from sklearn.metrics import accuracy_score, f1_score

from .classifier import HybridClassifier, RuleClassifier, TfidfClassifier
from .loader import load_text
from .pipeline import analyze_text
from .segmenter import segment

FIELD_KEYS = ["effective_date", "termination_notice_days", "renewal_notice_days", "payment_days",
              "late_interest_pct_month", "liability_cap_months", "governing_law",
              "confidentiality_survival_years"]


def load_gold(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def classification_report(contract_dir: Path, gold: dict) -> dict:
    tfidf = TfidfClassifier()
    models = {"rules": RuleClassifier(), "tfidf": tfidf, "hybrid": HybridClassifier(tfidf=tfidf)}
    y_true: list[str] = []
    preds: dict[str, list[str]] = {m: [] for m in models}
    errors: list[dict] = []
    for fname, g in gold.items():
        _, clauses = segment(load_text(contract_dir / fname))
        for c in clauses:
            if c.number not in g["clauses"]:
                continue
            y_true.append(g["clauses"][c.number])
            for name, m in models.items():
                p = m.predict_one(c.heading, c.text).label
                preds[name].append(p)
                if name == "hybrid" and p != g["clauses"][c.number]:
                    errors.append({"contract": fname, "clause": c.number, "heading": c.heading,
                                   "gold": g["clauses"][c.number], "pred": p})
    out = {"n_clauses": len(y_true), "errors_hybrid": errors}
    for name, p in preds.items():
        out[name] = {"accuracy": round(accuracy_score(y_true, p), 4),
                     "macro_f1": round(f1_score(y_true, p, average="macro", zero_division=0), 4)}
    return out


def stress_report(stress_path: str | Path) -> dict:
    items = json.loads(Path(stress_path).read_text(encoding="utf-8"))["items"]
    tfidf = TfidfClassifier()
    models = {"rules": RuleClassifier(), "tfidf": tfidf, "hybrid": HybridClassifier(tfidf=tfidf)}
    y = [i["label"] for i in items]
    out = {"n_clauses": len(items)}
    for name, m in models.items():
        p = [m.predict_one(i["heading"], i["text"]).label for i in items]
        out[name] = {"accuracy": round(accuracy_score(y, p), 4),
                     "macro_f1": round(f1_score(y, p, average="macro", zero_division=0), 4)}
        if name == "hybrid":
            out["errors_hybrid"] = [{"heading": i["heading"], "gold": i["label"], "pred": q}
                                    for i, q in zip(items, p) if q != i["label"]]
    return out


def field_and_flag_report(results: list[dict], gold: dict) -> dict:
    correct = total = 0
    field_errors = []
    tp = fp = fn = 0
    per_contract = []
    for r in results:
        g = gold.get(r["contract"])
        if not g:
            continue
        for k in FIELD_KEYS:
            total += 1
            if r["fields"].get(k) == g["fields"][k]:
                correct += 1
            else:
                field_errors.append({"contract": r["contract"], "field": k,
                                     "gold": g["fields"][k], "pred": r["fields"].get(k)})
        pred = {f["rule_id"] for f in r["flags"]}
        gold_flags = set(g["flags"])
        tp += len(pred & gold_flags)
        fp += len(pred - gold_flags)
        fn += len(gold_flags - pred)
        per_contract.append({"contract": r["contract"], "gold": sorted(gold_flags), "pred": sorted(pred)})
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "field_accuracy": round(correct / total, 4) if total else 0.0,
        "fields_correct": correct, "fields_total": total, "field_errors": field_errors,
        "flag_tp": tp, "flag_fp": fp, "flag_fn": fn,
        "flag_precision": round(precision, 4), "flag_recall": round(recall, 4),
        "flags_per_contract": per_contract,
    }


def run_evaluation(contract_dir: str | Path, gold_path: str | Path, playbook: dict,
                   stress_path: str | Path | None = None) -> dict:
    contract_dir = Path(contract_dir)
    gold = load_gold(gold_path)
    clf = classification_report(contract_dir, gold)
    hybrid = HybridClassifier()
    results = [analyze_text(load_text(contract_dir / f), f, hybrid, playbook) for f in gold]
    out = {"classification": clf, "extraction_and_flags": field_and_flag_report(results, gold)}
    if stress_path:
        out["stress_classification"] = stress_report(stress_path)
    return out
