"""Clause-type classifiers: keyword rules, TF-IDF + logistic regression, and a hybrid."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .segmenter import Clause
from .training_data import generate

HEADING_PATTERNS = {
    "termination": r"terminat",
    "liability_cap": r"liabilit",
    "indemnity": r"indemn",
    "auto_renewal": r"renew|extension|evergreen",
    "payment_terms": r"\bfees?\b|payment|charges|invoic|price",
    "governing_law": r"governing law|applicable law|choice of law|jurisdiction",
    "confidentiality": r"confidential|non-disclosure|secrecy",
    "ip": r"intellectual property|proprietary rights|ownership|work product|\bip\b",
}

# (pattern, weight) pairs scored on the clause body.
BODY_PATTERNS = {
    "termination": [(r"\bterminat\w*", 1), (r"terminate (this agreement )?for convenience", 2)],
    "liability_cap": [(r"aggregate liability|total liability", 2), (r"shall not exceed", 1), (r"consequential", 1)],
    "indemnity": [(r"indemnif\w+", 2), (r"hold harmless", 1)],
    "auto_renewal": [(r"renew\w* automatically|automatically renew\w*", 3), (r"non-renewal", 2), (r"\brenew", 1)],
    "payment_terms": [(r"invoice", 1), (r"\bnet \d+", 2), (r"interest at|per month", 1), (r"\bpay\b|payable", 1)],
    "governing_law": [(r"governed by", 2), (r"laws of", 1), (r"courts of", 1)],
    "confidentiality": [(r"confidential", 2), (r"disclos", 1)],
    "ip": [(r"intellectual property", 2), (r"\bvest\w*", 1), (r"right, title and interest", 2), (r"\bowned by\b|\bowns\b", 1)],
}


@dataclass
class Prediction:
    label: str
    confidence: float
    method: str


class RuleClassifier:
    """Deterministic keyword classifier. Heading hits weigh 3, body hits 1-3."""

    heading_weight = 3
    min_score = 2

    def scores(self, heading: str, text: str) -> dict[str, int]:
        h, t = heading.lower(), text.lower()
        out = {}
        for label, pat in HEADING_PATTERNS.items():
            s = self.heading_weight if re.search(pat, h) else 0
            for bp, w in BODY_PATTERNS[label]:
                if re.search(bp, t):
                    s += w
            out[label] = s
        return out

    def predict_one(self, heading: str, text: str) -> Prediction:
        sc = self.scores(heading, text)
        ranked = sorted(sc.items(), key=lambda kv: kv[1], reverse=True)
        (best, s1), (_, s2) = ranked[0], ranked[1]
        heading_hit = bool(re.search(HEADING_PATTERNS[best], heading.lower()))
        if s1 < self.min_score or (not heading_hit and s1 < 3):
            return Prediction("other", 0.5, "rules")
        conf = round(s1 / (s1 + s2 + 1e-9), 3)
        return Prediction(best, conf, "rules")


class TfidfClassifier:
    """TF-IDF (word 1-2 grams) + logistic regression trained on synthetic snippets."""

    def __init__(self, n_per_class: int = 30, seed: int = 7):
        rows = generate(n_per_class=n_per_class, seed=seed)
        X = [r[0] for r in rows]
        y = [r[1] for r in rows]
        self.model = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1, lowercase=True)),
            ("clf", LogisticRegression(max_iter=2000, random_state=seed)),
        ])
        self.model.fit(X, y)

    def predict_one(self, heading: str, text: str) -> Prediction:
        proba = self.model.predict_proba([f"{heading}. {text}"])[0]
        idx = int(proba.argmax())
        return Prediction(str(self.model.classes_[idx]), round(float(proba[idx]), 3), "tfidf")


class HybridClassifier:
    """Rules first; TF-IDF fallback when the rules abstain.

    The TF-IDF label is accepted when its probability is >= ml_threshold. With 9
    classes chance level is ~0.11; 0.20 was chosen after the first stress-set run
    (the original 0.45 made the fallback almost never fire) - see README.
    """

    def __init__(self, rules: RuleClassifier | None = None, tfidf: TfidfClassifier | None = None,
                 ml_threshold: float = 0.20):
        self.rules = rules or RuleClassifier()
        self.tfidf = tfidf or TfidfClassifier()
        self.ml_threshold = ml_threshold

    def predict_one(self, heading: str, text: str) -> Prediction:
        rp = self.rules.predict_one(heading, text)
        if rp.label != "other":
            return Prediction(rp.label, rp.confidence, "rules")
        mp = self.tfidf.predict_one(heading, text)
        if mp.label != "other" and mp.confidence >= self.ml_threshold:
            return Prediction(mp.label, mp.confidence, "tfidf")
        conf = mp.confidence if mp.label == "other" else round(1 - mp.confidence, 3)
        return Prediction("other", conf, "tfidf" if mp.label == "other" else "hybrid")


def classify_clauses(clauses: list[Clause], classifier) -> list[Clause]:
    for c in clauses:
        p = classifier.predict_one(c.heading, c.text)
        c.clause_type, c.confidence, c.method = p.label, p.confidence, p.method
    return clauses
