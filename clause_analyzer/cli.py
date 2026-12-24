"""Command line interface.

  python -m clause_analyzer.cli analyze data/contracts --out outputs
  python -m clause_analyzer.cli evaluate
  python -m clause_analyzer.cli demo        # analyze + evaluate + charts (writes outputs/ and docs/)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import report
from .llm import get_classifier
from .pipeline import analyze_file, analyze_folder
from .playbook import load_playbook

ROOT = Path(__file__).resolve().parent.parent


def cmd_analyze(args) -> list[dict]:
    pb = load_playbook(args.playbook)
    clf = get_classifier(args.mode)
    src = Path(args.input)
    results = analyze_folder(src, clf, pb) if src.is_dir() else [analyze_file(src, clf, pb)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report.write_json(results, out / "analysis.json")
    report.write_html(results, out / "risk_report.html")
    report.write_excel(results, out / "risk_report.xlsx")
    for s in report.summary_rows(results):
        print(f"{s['contract']:45} flags H/M/L={s['high']}/{s['medium']}/{s['low']}  score={s['risk_score']:>2}  {s['risk_rating']}")
    print(f"Wrote {out/'analysis.json'}, {out/'risk_report.html'}, {out/'risk_report.xlsx'}")
    return results


def cmd_evaluate(args) -> dict:
    from .evaluate import run_evaluation

    ev = run_evaluation(args.contracts, args.gold, load_playbook(args.playbook), args.stress)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "evaluation.json").write_text(json.dumps(ev, indent=2), encoding="utf-8")
    c, s, e = ev["classification"], ev.get("stress_classification"), ev["extraction_and_flags"]
    print(f"Clause classification on demo contracts (n={c['n_clauses']}): "
          + ", ".join(f"{m}={c[m]['accuracy']:.1%}" for m in ("rules", "tfidf", "hybrid")))
    if s:
        print(f"Clause classification on stress set (n={s['n_clauses']}): "
              + ", ".join(f"{m}={s[m]['accuracy']:.1%}" for m in ("rules", "tfidf", "hybrid")))
    print(f"Field extraction: {e['fields_correct']}/{e['fields_total']} = {e['field_accuracy']:.1%}")
    print(f"Risk flags: precision={e['flag_precision']:.1%} recall={e['flag_recall']:.1%} "
          f"(TP={e['flag_tp']} FP={e['flag_fp']} FN={e['flag_fn']})")
    return ev


def main(argv=None):
    p = argparse.ArgumentParser(prog="clause-analyzer", description="Contract clause extractor & risk flagger")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="analyze a contract file or folder")
    a.add_argument("input")
    a.add_argument("--out", default=str(ROOT / "outputs"))
    a.add_argument("--playbook", default=None)
    a.add_argument("--mode", choices=["offline", "llm"], default="offline")
    e = sub.add_parser("evaluate", help="evaluate against the gold labels")
    e.add_argument("--contracts", default=str(ROOT / "data" / "contracts"))
    e.add_argument("--gold", default=str(ROOT / "data" / "gold" / "gold.json"))
    e.add_argument("--stress", default=str(ROOT / "data" / "gold" / "stress_clauses.json"))
    e.add_argument("--playbook", default=None)
    e.add_argument("--out", default=str(ROOT / "outputs"))
    d = sub.add_parser("demo", help="analyze demo data, evaluate, and render charts")
    d.add_argument("--out", default=str(ROOT / "outputs"))
    d.add_argument("--docs", default=str(ROOT / "docs"))
    args = p.parse_args(argv)

    if args.cmd == "analyze":
        cmd_analyze(args)
    elif args.cmd == "evaluate":
        cmd_evaluate(args)
    else:
        ns = argparse.Namespace(input=str(ROOT / "data" / "contracts"), out=args.out, playbook=None, mode="offline")
        results = cmd_analyze(ns)
        ev = cmd_evaluate(argparse.Namespace(contracts=ns.input, gold=str(ROOT / "data" / "gold" / "gold.json"),
                                             stress=str(ROOT / "data" / "gold" / "stress_clauses.json"),
                                             playbook=None, out=args.out))
        docs = Path(args.docs)
        docs.mkdir(parents=True, exist_ok=True)
        report.render_dashboard_png(results, docs / "risk_dashboard.png")
        worst = max(results, key=lambda r: r["risk_score"])
        report.render_flags_table_png(worst, docs / "risk_report_table.png")
        report.render_eval_png(ev, docs / "evaluation_accuracy.png")
        print(f"Charts written to {docs}")


if __name__ == "__main__":
    main()
