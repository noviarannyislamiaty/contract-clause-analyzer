# Contract Clause Extractor & Risk Flagger

Turn a folder of contracts (PDF or TXT) into a clause map, key commercial terms and a
prioritised list of risky terms, checked against a playbook you can edit. Runs fully
offline by default (rules + TF-IDF + regex); an optional Claude adapter can take over
clause classification.

> All contracts in `data/` are **synthetic**, written for this demo. Every company name
> (Northwind Fictional Ltd, Bluepeak Example Software Inc., Larkspur Demo Logistics LLC, ...)
> is invented. Output is decision support, not legal advice.

## The client problem

A legal-ops or procurement team receives dozens of supplier agreements a month. Before
anyone signs, someone has to answer the same questions every time: *Does it auto-renew,
and how early must we opt out? Is liability capped? Who indemnifies whom? How fast must we
pay? Which law applies?* Doing this by hand is slow, inconsistent between reviewers and
hard to audit.

## The solution

```
contract.pdf / .txt
      |
      v
 [loader]      pypdf / plain text, quote normalisation
      |
      v
 [segmenter]   numbered headings -> preamble + clauses
      |
      v
 [classifier]  offline: keyword rules --(abstain)--> TF-IDF + logistic regression
               optional: Claude adapter (structured JSON), falls back to offline per clause
      |
      v
 [extractor]   regex: notice periods, renewal opt-out, payment days, late interest,
               liability-cap months, governing law, confidentiality survival, dates, amounts
      |
      v
 [playbook]    config/playbook.json: 13 rules (regex_present / regex_absent / field_lt /
               field_gt / field_not_in / clause_missing), severity high/medium/low
      |
      v
 [report]      outputs/analysis.json, risk_report.html, risk_report.xlsx, docs/*.png
               + FastAPI service (/analyze/text, /analyze/file)
```

Design choices:

- **Every flag is traceable.** The LLM (if enabled) only labels clause types. Field
  extraction and risk rules stay deterministic, and each flag carries the rule id, the
  clause number and an evidence snippet or extracted value.
- **The playbook is data, not code.** Change thresholds, preferred jurisdictions or
  required clauses in `config/playbook.json`; the schema is validated on load.
- **Offline first.** No API key, network or GPU is needed for the demo or the tests.

## Quick start

```bash
python3 -m pip install -r requirements.txt

# full demo: analyse data/contracts, evaluate against gold labels, render charts
python3 -m clause_analyzer.cli demo

# analyse your own file or folder
python3 -m clause_analyzer.cli analyze path/to/contracts --out outputs
python3 -m clause_analyzer.cli analyze contract.pdf --playbook my_playbook.json

# evaluation only
python3 -m clause_analyzer.cli evaluate

# REST API
uvicorn clause_analyzer.api:app --reload    # POST /analyze/text  or  /analyze/file

# tests
python3 -m pytest -q
```

Optional LLM mode (clause classification by Claude, everything else unchanged):

```bash
python3 -m pip install anthropic
export ANTHROPIC_API_KEY=...            # or: ant auth login
python3 -m clause_analyzer.cli analyze data/contracts --mode llm
```

The adapter (`clause_analyzer/llm.py`) uses model `claude-sonnet-5-5` (override with
`CLAUSE_ANALYZER_MODEL`), JSON-schema structured output, low effort and the server-side
refusal fallback. Any API error, refusal or invalid label falls back to the offline
classifier for that clause. Without a key, `--mode llm` prints a notice and runs offline.

## Demo data

| File | Parties (fictional) | Format |
|---|---|---|
| `A_northwind_bluepeak_saas.txt` | Bluepeak Example Software Inc. / Northwind Fictional Ltd | TXT |
| `B_larkspur_copperfield_data.txt` | Copperfield Sample Analytics GmbH / Larkspur Demo Logistics LLC | TXT |
| `C_quillmere_harborlight_consulting.txt` | Harborlight Fictional Consulting Ltd / Quillmere Imaginary Health Co. | TXT |
| `D_fernhollow_tidewater_hosting.txt` | Tidewater Mock Hosting Inc. / Fernhollow Example Retail Ltd | TXT |
| `E_marigold_kestrel_marketing.pdf` | Kestrel Invented Marketing Agency / Marigold Sample Foods | PDF (built by `scripts/make_sample_pdf.py`) |

- `data/gold/gold.json`: hand-written clause labels (50 clauses), 8 key fields per contract
  (40 values) and the expected playbook flags (22).
- `data/gold/stress_clauses.json`: 24 standalone clauses with unusual headings ("Money",
  "Caps", "Exit", "Section Twelve") to test classification beyond the demo wording.
- TF-IDF training data is generated from phrase templates in
  `clause_analyzer/training_data.py` (270 snippets, 9 classes, fixed seed). None of the
  demo contracts or stress clauses are used for training.

## Measured results

Numbers below come from `python3 -m clause_analyzer.cli demo` (also saved in
`outputs/evaluation.json`).

| Metric | Result |
|---|---|
| Clause-type accuracy, demo contracts (50 clauses), hybrid (default) | **98.0%** (macro-F1 0.986) - 1 error: "BACKGROUND" labelled `ip` |
| ... rules only / TF-IDF only | 100.0% / 90.0% |
| Clause-type accuracy, stress set (24 clauses), hybrid | **87.5%** (macro-F1 0.832) |
| ... rules only / TF-IDF only | 41.7% / 91.7% |
| Key-field extraction (40 gold values) | **40/40 = 100%** |
| Playbook flags vs. gold (22 expected) | **precision 100%, recall 100%** (TP 22, FP 0, FN 0) |
| Portfolio risk | B: score 23 HIGH (3 high, 6 medium, 2 low); E: 16 HIGH; A: 2 LOW; C, D: 1 LOW |

![risk dashboard](docs/risk_dashboard.png)
![risk report table](docs/risk_report_table.png)
![evaluation](docs/evaluation_accuracy.png)

How to read these numbers honestly:

- The demo contracts, the rules and the gold labels were written by the same person, so the
  near-perfect demo scores are a **consistency check**, not an estimate of accuracy on real
  third-party contracts.
- The stress set is a better signal. Its first run exposed a design flaw: the hybrid only
  trusted TF-IDF above probability 0.45, which almost never happens with 9 classes, so the
  hybrid scored 41.7% (same as rules alone). The threshold was lowered to 0.20 (about twice
  chance level) **after** seeing that result, which raised the hybrid to 87.5% and moved the
  demo-contract score from 100% to 98%. The stress set is therefore no longer strictly
  held out. TF-IDF alone does better on the stress set (91.7%) but worse on the demo
  contracts (90%); the hybrid is the default because it is the best balance on the data here.
- The extraction regexes cover the phrasings in this dataset (numbers like "thirty (30)",
  "Net 30", "1.25% per month", "laws of the State of ..."). Other drafting styles will need
  new patterns or the LLM path.

## What is tested / not tested

25 pytest tests (`python3 -m pytest -q`), all offline, about 25 s:

Tested
- Segmentation of all five demo contracts (TXT and PDF) and heading-vs-sentence handling.
- Field extractors: notice periods (digits and word-only numbers), payment days, Net-N,
  monthly interest, liability-cap months in upper case, governing-law normalisation, dates,
  currency amounts.
- Rule classifier, deterministic training data, and hybrid > rules on the stress set.
- Every playbook condition type, mutual vs one-sided indemnity, configurable preferred-law
  list, and rejection of invalid playbooks.
- End-to-end evaluation thresholds (accuracy, field accuracy, flag precision/recall).
- JSON, HTML (including escaping of contract text), Excel and PNG outputs.
- The Claude adapter **with a fake client**: request shape (model id, JSON schema), parsing,
  and fallback to offline on invalid output or an exception; `--mode llm` without a key.
- FastAPI endpoints (`/health`, `/analyze/text`, `/analyze/file` with the PDF, bad file type).

Not tested
- **No real Claude API call is made** - there is no API key in this environment, and the
  `anthropic` package is not installed. LLM-mode accuracy is unknown.
- Scanned (image-only) PDFs - there is no OCR; pypdf needs a text layer.
- Real-world contracts, other languages, multi-column layouts, tables, or contracts whose
  clauses are not numbered "N. HEADING".
- Legal correctness of the playbook thresholds - they are example defaults.

## Project layout

```
clause_analyzer/   loader, segmenter, classifier, training_data, extractor, playbook,
                   pipeline, report, evaluate, llm (Claude adapter), cli, api
config/playbook.json
data/contracts/    5 synthetic contracts (4 TXT + 1 PDF)
data/gold/         gold labels + stress set
data/pdf_source/   source text of the PDF contract
docs/              PNG charts
outputs/           analysis.json, evaluation.json, risk_report.html, risk_report.xlsx
scripts/make_sample_pdf.py
tests/             25 pytest tests
```
