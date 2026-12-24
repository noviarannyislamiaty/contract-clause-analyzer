from clause_analyzer import extractor as ex
from clause_analyzer.loader import load_text
from clause_analyzer.segmenter import segment
from conftest import CONTRACTS


def test_segment_splits_numbered_clauses_and_preamble():
    text = "MASTER AGREEMENT\nMade on 1 May 2027.\n\n1. FEES\nPay within 30 days.\nSecond line.\n\n2. Governing Law\nLaws of Delaware.\n"
    pre, clauses = segment(text)
    assert "1 May 2027" in pre
    assert [c.number for c in clauses] == ["1", "2"]
    assert clauses[0].heading == "FEES"
    assert clauses[0].text == "Pay within 30 days. Second line."
    assert clauses[1].heading == "Governing Law"


def test_segment_does_not_treat_sentences_as_headings():
    _, clauses = segment("1. TERM\n30 days' notice is required by either party to end this.\n")
    assert len(clauses) == 1


def test_all_demo_contracts_segment_to_gold_clause_count():
    expected = {"A": 11, "B": 10, "C": 10, "D": 10, "E": 9}
    for p in sorted(CONTRACTS.iterdir()):
        _, clauses = segment(load_text(p))
        assert len(clauses) == expected[p.name[0]], p.name


def test_pdf_loading_matches_source_text():
    pdf_text = load_text(CONTRACTS / "E_marigold_kestrel_marketing.pdf")
    assert "Marigold Sample Foods Pty Ltd" in pdf_text
    assert "4. TERMINATION" in pdf_text


def test_notice_period_variants():
    assert ex.termination_notice_days("upon thirty (30) days' written notice") == 30
    assert ex.termination_notice_days("on ten (10) days' notice") == 10
    assert ex.termination_notice_days("within thirty (30) days after written notice") == 30
    assert ex.termination_notice_days("by giving fifteen days written notice") == 15  # word-only number
    assert ex.renewal_notice_days("at least ninety (90) days before the end") == 90


def test_payment_and_interest():
    assert ex.payment_days("within forty-five (45) days of the invoice date") == 45
    assert ex.payment_days("Payment terms are Net 30 from the invoice date") == 30
    assert ex.late_interest_pct_month("interest at 1.25% per month") == 1.25
    assert ex.late_interest_pct_month("interest at 8% per annum") is None


def test_governing_law_normalisation():
    assert ex.governing_law("governed by the laws of England and Wales, and the courts") == "England and Wales"
    assert ex.governing_law("laws of the State of New York, without regard") == "New York"
    assert ex.governing_law("laws of Singapore and the parties submit") == "Singapore"


def test_dates_and_amounts():
    assert ex.extract_dates("made on 15 January 2027 and ends March 3, 2028") == ["2027-01-15", "2028-03-03"]
    amts = ex.extract_amounts("fee of USD 48,000 and EUR 5,000 and £12.50")
    assert amts == [{"currency": "USD", "amount": 48000.0}, {"currency": "EUR", "amount": 5000.0},
                    {"currency": "GBP", "amount": 12.5}]


def test_liability_cap_months_case_insensitive():
    t = "IN NO EVENT SHALL LIABILITY EXCEED THE AMOUNTS PAID IN THE TWELVE (12) MONTHS PRECEDING THE CLAIM."
    assert ex.liability_cap_months(t) == 12
