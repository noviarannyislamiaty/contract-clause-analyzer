"""Split contract text into numbered clauses."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# A heading line: "4. TERMINATION" or "4. Term and Termination" (no trailing period).
HEADING_RE = re.compile(r"^\s*(\d{1,2})[.)]\s+([A-Z][A-Za-z0-9 &,'/()\-]{1,80}?)\s*$")


@dataclass
class Clause:
    number: str
    heading: str
    text: str
    clause_type: str = "other"
    confidence: float = 0.0
    method: str = ""
    fields: dict = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        return f"{self.heading}. {self.text}".strip()


def _is_heading(line: str) -> re.Match | None:
    m = HEADING_RE.match(line)
    if not m:
        return None
    title = m.group(2)
    # Headings are short and either upper case or title case.
    words = title.split()
    if len(words) > 10:
        return None
    if title.isupper() or sum(w[0].isupper() for w in words if w[0].isalpha()) >= max(1, len(words) // 2):
        return m
    return None


def segment(text: str) -> tuple[str, list[Clause]]:
    """Return (preamble, clauses). Body lines are joined with single spaces."""
    preamble_lines: list[str] = []
    clauses: list[Clause] = []
    current: Clause | None = None
    body: list[str] = []

    def flush():
        if current is not None:
            current.text = re.sub(r"\s+", " ", " ".join(body)).strip()
            clauses.append(current)

    for raw in text.split("\n"):
        line = raw.strip()
        m = _is_heading(line) if line else None
        if m:
            flush()
            current = Clause(number=m.group(1), heading=m.group(2).strip(), text="")
            body = []
        elif current is None:
            preamble_lines.append(line)
        else:
            body.append(line)
    flush()
    preamble = re.sub(r"\s+", " ", " ".join(preamble_lines)).strip()
    return preamble, clauses
