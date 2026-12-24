"""Write analysis results as JSON, a styled HTML report, an Excel workbook and PNG charts."""

from __future__ import annotations

import html
import json
from pathlib import Path

from .labels import CLAUSE_TYPES

SEV_COLOR = {"high": "#dc3c3d", "medium": "#f18a59", "low": "#fbb315"}
SEV_TEXT = {"high": "#ffffff", "medium": "#ffffff", "low": "#0b0b0b"}
RATING_COLOR = {"HIGH": "#dc3c3d", "MEDIUM": "#f18a59", "LOW": "#0aac23"}
TEXT, TEXT2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def summary_rows(results: list[dict]) -> list[dict]:
    rows = []
    for r in results:
        sev = {s: sum(1 for f in r["flags"] if f["severity"] == s) for s in ("high", "medium", "low")}
        rows.append({"contract": r["contract"], "clauses": r["n_clauses"], **sev,
                     "risk_score": r["risk_score"], "risk_rating": r["risk_rating"],
                     "governing_law": r["fields"].get("governing_law"),
                     "payment_days": r["fields"].get("payment_days"),
                     "termination_notice_days": r["fields"].get("termination_notice_days")})
    return rows


def write_json(results: list[dict], path: Path) -> Path:
    path.write_text(json.dumps({"summary": summary_rows(results), "contracts": results}, indent=2), encoding="utf-8")
    return path


def write_html(results: list[dict], path: Path, title: str = "Contract Risk Report") -> Path:
    e = html.escape
    parts = [f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:{TEXT};margin:32px;max-width:1100px}}
h1{{font-size:24px}} h2{{font-size:18px;margin-top:36px;border-bottom:1px solid {GRID};padding-bottom:6px}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0}}
th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid {GRID};vertical-align:top}}
th{{color:{TEXT2};font-weight:600}} .muted{{color:{TEXT2};font-size:12px}}
.pill{{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}}
.num{{text-align:right;font-variant-numeric:tabular-nums}}
</style></head><body><h1>{e(title)}</h1>
<p class="muted">Generated offline by contract-clause-analyzer. Synthetic demo contracts with fictional parties. Not legal advice.</p>
<h2>Portfolio summary</h2><table><tr><th>Contract</th><th class="num">Clauses</th><th class="num">High</th>
<th class="num">Medium</th><th class="num">Low</th><th class="num">Score</th><th>Rating</th></tr>"""]
    for s in summary_rows(results):
        c = RATING_COLOR[s["risk_rating"]]
        parts.append(f"<tr><td>{e(s['contract'])}</td><td class='num'>{s['clauses']}</td><td class='num'>{s['high']}</td>"
                     f"<td class='num'>{s['medium']}</td><td class='num'>{s['low']}</td><td class='num'>{s['risk_score']}</td>"
                     f"<td><span class='pill' style='background:{c};color:#fff'>{s['risk_rating']}</span></td></tr>")
    parts.append("</table>")
    for r in results:
        parts.append(f"<h2>{e(r['contract'])} &mdash; {r['risk_rating']} (score {r['risk_score']})</h2>")
        if r["parties"]:
            parts.append("<p>" + "; ".join(f"{e(p['role'])}: {e(p['name'])}" for p in r["parties"]) + "</p>")
        f = r["fields"]
        parts.append("<table><tr><th>Effective date</th><th>Termination notice (days)</th><th>Renewal opt-out (days)</th>"
                     "<th>Payment (days)</th><th>Late interest (%/month)</th><th>Liability cap (months of fees)</th>"
                     "<th>Governing law</th><th>Confidentiality (years)</th></tr><tr>"
                     + "".join(f"<td>{e(str(f.get(k)) if f.get(k) is not None else '-')}</td>" for k in
                               ["effective_date", "termination_notice_days", "renewal_notice_days", "payment_days",
                                "late_interest_pct_month", "liability_cap_months", "governing_law",
                                "confidentiality_survival_years"]) + "</tr></table>")
        if r["flags"]:
            parts.append("<table><tr><th>Severity</th><th>Rule</th><th>Clause</th><th>Finding</th><th>Evidence</th></tr>")
            for fl in sorted(r["flags"], key=lambda x: ["high", "medium", "low"].index(x["severity"])):
                sv = fl["severity"]
                parts.append(f"<tr><td><span class='pill' style='background:{SEV_COLOR[sv]};color:{SEV_TEXT[sv]}'>{sv.upper()}</span></td>"
                             f"<td>{e(fl['rule_id'])}</td><td>{e(fl['clause_number'] or 'missing')}</td>"
                             f"<td><b>{e(fl['title'])}</b><br><span class='muted'>{e(fl['description'])}</span></td>"
                             f"<td class='muted'>{e(fl['evidence'])}</td></tr>")
            parts.append("</table>")
        else:
            parts.append("<p>No playbook deviations found.</p>")
        parts.append("<details><summary>Clause map</summary><table><tr><th>#</th><th>Heading</th><th>Type</th><th>Method</th><th class='num'>Conf.</th></tr>")
        for c in r["clauses"]:
            parts.append(f"<tr><td>{e(c['number'])}</td><td>{e(c['heading'])}</td><td>{e(c['clause_type'])}</td>"
                         f"<td>{e(c['method'])}</td><td class='num'>{c['confidence']:.2f}</td></tr>")
        parts.append("</table></details>")
    parts.append("</body></html>")
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


def write_excel(results: list[dict], path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    rows = summary_rows(results)
    headers = list(rows[0].keys()) if rows else []
    ws.append(headers)
    for r in rows:
        ws.append([r[h] for h in headers])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    rating_col = headers.index("risk_rating") + 1 if headers else 0
    for row in ws.iter_rows(min_row=2):
        cell = row[rating_col - 1]
        cell.fill = PatternFill("solid", fgColor=RATING_COLOR[cell.value].lstrip("#"))
        cell.font = Font(bold=True, color="FFFFFF")

    wf = wb.create_sheet("Flags")
    wf.append(["contract", "severity", "rule_id", "title", "clause_number", "clause_type", "evidence"])
    for r in results:
        for f in r["flags"]:
            wf.append([r["contract"], f["severity"], f["rule_id"], f["title"], f["clause_number"] or "missing",
                       f["clause_type"], f["evidence"]])
    for row in wf.iter_rows(min_row=2):
        sv = row[1].value
        row[1].fill = PatternFill("solid", fgColor=SEV_COLOR[sv].lstrip("#"))
        row[1].font = Font(bold=True, color=SEV_TEXT[sv].lstrip("#"))

    wc = wb.create_sheet("Clauses")
    wc.append(["contract", "number", "heading", "clause_type", "method", "confidence", "fields", "text"])
    for r in results:
        for c in r["clauses"]:
            wc.append([r["contract"], c["number"], c["heading"], c["clause_type"], c["method"], c["confidence"],
                       json.dumps(c["fields"]), c["text"]])
    for sheet in (ws, wf, wc):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for col in sheet.columns:
            width = min(60, max(10, max(len(str(c.value or "")) for c in col) + 2))
            sheet.column_dimensions[col[0].column_letter].width = width
    wb.save(path)
    return path


def render_dashboard_png(results: list[dict], path: Path) -> Path:
    """Two panels: flags by severity per contract, and a clause-coverage matrix."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap

    names = [r["contract"].rsplit(".", 1)[0] for r in results]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.6), gridspec_kw={"width_ratios": [1, 1.15]})
    fig.patch.set_facecolor("white")
    y = list(range(len(results)))[::-1]
    left = [0] * len(results)
    for sev in ("high", "medium", "low"):
        vals = [sum(1 for f in r["flags"] if f["severity"] == sev) for r in results]
        ax1.barh(y, vals, left=left, color=SEV_COLOR[sev], edgecolor="white", linewidth=2, height=0.55,
                 label=sev.capitalize())
        left = [a + b for a, b in zip(left, vals)]
    for yi, r, l in zip(y, results, left):
        ax1.text(l + 0.15, yi, f"score {r['risk_score']} · {r['risk_rating']}", va="center", fontsize=9, color=TEXT)
    ax1.set_yticks(y)
    ax1.set_yticklabels(names, fontsize=9, color=TEXT)
    ax1.set_xlabel("Risk flags (count)", color=TEXT2)
    ax1.set_xlim(0, max(left) + 4.5)
    ax1.set_title("Playbook flags by severity", loc="left", fontsize=12, color=TEXT)
    ax1.legend(frameon=False, loc="lower right", fontsize=9)
    for s in ("top", "right"):
        ax1.spines[s].set_visible(False)
    ax1.spines["left"].set_color(AXIS)
    ax1.spines["bottom"].set_color(AXIS)
    ax1.grid(axis="x", color=GRID, linewidth=0.8)
    ax1.set_axisbelow(True)

    types = [t for t in CLAUSE_TYPES if t != "other"]
    mat = [[1 if t in r["clause_types_found"] else 0 for t in types] for r in results]
    flagged = [[any(f["clause_type"] == t for f in r["flags"]) for t in types] for r in results]
    ax2.imshow(mat, cmap=ListedColormap(["#efefef", "#84b9f3"]), aspect="auto", vmin=0, vmax=1)
    for i in range(len(results)):
        for j in range(len(types)):
            if not mat[i][j]:
                txt = "missing" if flagged[i][j] else "absent"
            else:
                txt = "flag" if flagged[i][j] else "ok"
            col = "#dc3c3d" if txt in ("flag", "missing") else (TEXT2 if txt == "absent" else TEXT)
            ax2.text(j, i, txt, ha="center", va="center", fontsize=8.5, color=col,
                     fontweight="bold" if txt in ("flag", "missing") else "normal")
    ax2.set_xticks(range(len(types)))
    ax2.set_xticklabels(types, rotation=30, ha="right", fontsize=9, color=TEXT)
    ax2.set_yticks(range(len(results)))
    ax2.set_yticklabels(names, fontsize=9, color=TEXT)
    ax2.set_xticks([x - 0.5 for x in range(1, len(types))], minor=True)
    ax2.set_yticks([x - 0.5 for x in range(1, len(results))], minor=True)
    ax2.grid(which="minor", color="white", linewidth=2)
    ax2.tick_params(which="minor", length=0)
    for s in ax2.spines.values():
        s.set_visible(False)
    ax2.set_title("Clause coverage (blue = present; red = playbook flag)", loc="left", fontsize=12, color=TEXT)
    fig.suptitle("Contract Clause Analyzer - offline demo on 5 synthetic contracts", x=0.01, ha="left",
                 fontsize=14, color=TEXT, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def render_flags_table_png(result: dict, path: Path) -> Path:
    """Render the flag table of one contract as an image (like the HTML report)."""
    import textwrap

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    flags = sorted(result["flags"], key=lambda x: ["high", "medium", "low"].index(x["severity"]))
    rows = [[f["severity"].upper(), f["rule_id"], f["clause_number"] or "missing", f["title"],
             textwrap.shorten(f["evidence"], 95, placeholder="...")] for f in flags]
    fig_h = 0.9 + 0.36 * (max(1, len(rows)) + 1)
    fig, ax = plt.subplots(figsize=(14, fig_h))
    ax.axis("off")
    table = ax.table(cellText=rows or [["-", "-", "-", "No flags", "-"]],
                     colLabels=["Severity", "Rule", "Clause", "Finding", "Evidence"],
                     colWidths=[0.08, 0.05, 0.06, 0.24, 0.57], bbox=[0, 0, 1, 1], cellLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor(GRID)
        if r == 0:
            cell.set_text_props(color=TEXT2, fontweight="bold")
        elif c == 0 and rows:
            sv = flags[r - 1]["severity"]
            cell.set_facecolor(SEV_COLOR[sv])
            cell.set_text_props(color=SEV_TEXT[sv], fontweight="bold")
    ax.set_title(f"Risk report: {result['contract']}  |  score {result['risk_score']} ({result['risk_rating']})",
                 loc="left", fontsize=12, color=TEXT, fontweight="bold")
    fig.savefig(path, dpi=130, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path


def render_eval_png(evaluation: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sets = [("Demo contracts\n(n=%d clauses)" % evaluation["classification"]["n_clauses"], evaluation["classification"]),
            ("Stress set\n(n=%d clauses)" % evaluation["stress_classification"]["n_clauses"], evaluation["stress_classification"])]
    models = [("rules", "Rules only", "#257de0"), ("tfidf", "TF-IDF + LogReg", "#f47230"), ("hybrid", "Hybrid (default)", "#00b894")]
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    w = 0.26
    for k, (key, label, color) in enumerate(models):
        xs = [i + (k - 1) * w for i in range(len(sets))]
        vals = [s[key]["accuracy"] for _, s in sets]
        ax.bar(xs, vals, width=w - 0.03, color=color, label=label, edgecolor="white", linewidth=2)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.015, f"{v:.0%}", ha="center", fontsize=9, color=TEXT)
    ax.set_xticks(range(len(sets)))
    ax.set_xticklabels([n for n, _ in sets], color=TEXT)
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Clause-type accuracy", color=TEXT2)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.16), fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    ax.set_title("Clause classification accuracy (offline mode)", loc="left", fontsize=12, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
