from pathlib import Path

import pytest

from clause_analyzer.classifier import HybridClassifier
from clause_analyzer.playbook import load_playbook

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = ROOT / "data" / "contracts"
GOLD = ROOT / "data" / "gold" / "gold.json"
STRESS = ROOT / "data" / "gold" / "stress_clauses.json"


@pytest.fixture(scope="session")
def playbook():
    return load_playbook()


@pytest.fixture(scope="session")
def hybrid():
    return HybridClassifier()
