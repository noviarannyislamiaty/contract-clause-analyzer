"""Contract Clause Extractor & Risk Flagger.

Offline-first pipeline: load (PDF/TXT) -> segment into clauses -> classify clause
types -> extract key fields -> check against a configurable playbook -> report.
"""

from .labels import CLAUSE_TYPES

__all__ = ["CLAUSE_TYPES"]
__version__ = "1.0.0"
