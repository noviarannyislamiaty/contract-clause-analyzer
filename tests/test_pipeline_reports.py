import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from clause_analyzer import report
from clause_analyzer.evaluate import run_evaluation
from clause_analyzer.llm import ClaudeClauseClassifier, get_classifier
from clause_analyzer.classifier import HybridClassifier
from clause_analyzer.pipeline import analyze_file, analyze_folder
from conftest import CONTRACTS, GOLD, STRESS


def test_end_to_end_evaluation_meets_targets(playbook):
    ev = run_evaluation(CONTRACTS, GOLD, playbook, STRESS)
    assert ev["classification"]["n_clauses"] == 50
    assert ev["classification"]["hybrid"]["accuracy"] >= 0.95
    e = ev["extraction_and_flags"]
    assert e["field_accuracy"] >= 0.95
    assert e["flag_precision"] >= 0.9 and e["flag_recall"] >= 0.9


def test_risky_contract_rated_high_and_clean_contract_low(playbook, hybrid):
    risky = analyze_file(CONTRACTS / "B_larkspur_copperfield_data.txt", hybrid, playbook)
    clean = analyze_file(CONTRACTS / "C_quillmere_harborlight_consulting.txt", hybrid, playbook)
    assert risky["risk_rating"] == "HIGH" and clean["risk_rating"] == "LOW"
    assert {p["role"] for p in risky["parties"]} == {"Supplier", "Client"}
    assert risky["fields"]["effective_date"] == "2027-04-01"
    assert "confidentiality" in risky["missing_clause_types"]


def test_reports_written(tmp_path, playbook, hybrid):
    results = analyze_folder(CONTRACTS, hybrid, playbook)
    report.write_json(results, tmp_path / "a.json")
    report.write_html(results, tmp_path / "r.html")
    report.write_excel(results, tmp_path / "r.xlsx")
    report.render_dashboard_png(results, tmp_path / "d.png")
    data = json.loads((tmp_path / "a.json").read_text())
    assert len(data["summary"]) == 5
    html = (tmp_path / "r.html").read_text()
    assert "Unlimited liability" in html and "<script" not in html
    wb = load_workbook(tmp_path / "r.xlsx")
    assert wb.sheetnames == ["Summary", "Flags", "Clauses"]
    n_flags = sum(len(r["flags"]) for r in results)
    assert wb["Flags"].max_row == n_flags + 1
    assert (tmp_path / "d.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_html_escapes_contract_text(tmp_path, playbook, hybrid):
    from clause_analyzer.pipeline import analyze_text
    r = analyze_text("1. GOVERNING LAW\nGoverned by the laws of <b>Atlantis</b>.\n", "x<y>.txt", hybrid, playbook)
    report.write_html([r], tmp_path / "r.html")
    html = (tmp_path / "r.html").read_text()
    assert "x&lt;y&gt;.txt" in html and "<b>Atlantis" not in html


class _FakeClient:
    """Stands in for anthropic.Anthropic(); records calls, returns canned JSON."""

    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        p = self.payloads.pop(0)
        if isinstance(p, Exception):
            raise p
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=p)])


def test_llm_adapter_parses_structured_output(hybrid):
    fake = _FakeClient(['{"clause_type": "indemnity", "confidence": 0.93}'])
    clf = ClaudeClauseClassifier(client=fake, fallback=hybrid)
    p = clf.predict_one("Section 7", "Each party shall hold the other harmless.")
    assert (p.label, p.method) == ("indemnity", "llm")
    call = fake.calls[0]
    assert call["model"] == "claude-sonnet-5-5"
    assert call["output_config"]["format"]["type"] == "json_schema"


def test_llm_adapter_falls_back_offline_on_bad_output_or_error(hybrid):
    fake = _FakeClient(['{"clause_type": "made_up"}', RuntimeError("network down")])
    clf = ClaudeClauseClassifier(client=fake, fallback=hybrid)
    p1 = clf.predict_one("GOVERNING LAW", "governed by the laws of Delaware")
    p2 = clf.predict_one("FEES", "Invoices are payable within 30 days.")
    assert p1.label == "governing_law" and p1.method.endswith("+fallback")
    assert p2.label == "payment_terms" and clf.errors == 2


def test_llm_mode_without_key_uses_offline(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert isinstance(get_classifier("llm"), HybridClassifier)


def test_api_endpoints():
    from clause_analyzer.api import app
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    text = (CONTRACTS / "A_northwind_bluepeak_saas.txt").read_text()
    r = client.post("/analyze/text", json={"name": "a.txt", "text": text})
    assert r.status_code == 200 and [f["rule_id"] for f in r.json()["flags"]] == ["R03"]
    with open(CONTRACTS / "E_marigold_kestrel_marketing.pdf", "rb") as fh:
        r = client.post("/analyze/file", files={"file": ("e.pdf", fh, "application/pdf")})
    assert r.status_code == 200 and r.json()["risk_rating"] == "HIGH"
    assert client.post("/analyze/file", files={"file": ("x.docx", b"abc")}).status_code == 400
