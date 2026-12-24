"""Optional LLM adapter (Anthropic Claude). Never used by default or in the offline tests.

Enable with:  export ANTHROPIC_API_KEY=...   and   --mode llm
The adapter only classifies clauses; field extraction and the playbook stay
deterministic so every risk flag is traceable to a rule.
"""

from __future__ import annotations

import json
import os

from .classifier import HybridClassifier, Prediction
from .labels import CLAUSE_TYPES

DEFAULT_MODEL = os.environ.get("CLAUSE_ANALYZER_MODEL", "claude-sonnet-5-5")

SYSTEM_PROMPT = (
    "You are a contract analyst. Classify one contract clause into exactly one of these types: "
    + ", ".join(CLAUSE_TYPES)
    + ". Use 'other' for boilerplate (notices, definitions, force majeure, assignment, etc.). "
    "Return a confidence between 0 and 1."
)

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "clause_type": {"type": "string", "enum": CLAUSE_TYPES},
        "confidence": {"type": "number"},
    },
    "required": ["clause_type", "confidence"],
    "additionalProperties": False,
}


class ClaudeClauseClassifier:
    """Classifies clauses with Claude via structured JSON output.

    `client` can be injected (tests use a fake); otherwise the official
    `anthropic` SDK is imported lazily. Any API error, refusal or invalid output
    falls back to the offline hybrid classifier for that clause.
    """

    def __init__(self, model: str = DEFAULT_MODEL, client=None, fallback=None):
        self.model = model
        self.fallback = fallback or HybridClassifier()
        if client is None:
            import anthropic  # optional dependency: pip install anthropic

            client = anthropic.Anthropic()
        self.client = client
        self.errors = 0

    def _call(self, heading: str, text: str):
        return self.client.beta.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
            messages=[{"role": "user", "content": f"Heading: {heading}\n\nClause:\n{text}"}],
        )

    def predict_one(self, heading: str, text: str) -> Prediction:
        try:
            resp = self._call(heading, text)
            if getattr(resp, "stop_reason", None) == "refusal":
                raise ValueError("refusal")
            raw = next(b.text for b in resp.content if getattr(b, "type", "") == "text")
            data = json.loads(raw)
            label = data["clause_type"]
            if label not in CLAUSE_TYPES:
                raise ValueError(f"unknown label {label}")
            return Prediction(label, float(data.get("confidence", 0.0)), "llm")
        except Exception:  # noqa: BLE001 - any failure degrades to the offline path
            self.errors += 1
            p = self.fallback.predict_one(heading, text)
            return Prediction(p.label, p.confidence, p.method + "+fallback")


def get_classifier(mode: str = "offline"):
    """'offline' (default) -> HybridClassifier; 'llm' -> Claude if a key is set, else offline."""
    if mode == "llm":
        if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
            print("[clause-analyzer] No ANTHROPIC_API_KEY found - using offline mode.")
            return HybridClassifier()
        return ClaudeClauseClassifier()
    if mode != "offline":
        raise ValueError("mode must be 'offline' or 'llm'")
    return HybridClassifier()
