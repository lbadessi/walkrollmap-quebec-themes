"""Step 3 check: every report cited in docs/codebook_fr.md must exist in the analysis
set, and every short quote « ... » next to a cited ID must appear in that report's
description. Writes the results fragment for the progress site
(site/steps/step3_results.html) with the check and the menu baseline for each cited report.

Run:  python -m src.step3_codebook_check
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CODEBOOK = ROOT / "docs" / "codebook_fr.md"
DATA = ROOT / "data" / "processed" / "quebec_reports.csv"
OUT = ROOT / "site" / "steps" / "step3_results.html"

CITE = re.compile(r"#(\d+)\s*—\s*«\s*([^»]+?)\s*»")
HEADER = re.compile(r"^#{2,3}\s+(.*)$")
MAX_QUOTE_WORDS = 12  # data-ethics rule: only a few words


def esc(s) -> str:
    return html.escape(str(s))


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def parse(md: str) -> list[dict]:
    """One row per citation: section header, role, id, quote."""
    rows, section = [], ""
    for line in md.splitlines():
        m = HEADER.match(line)
        if m:
            section = m.group(1).replace("`", "")
            continue
        role = "contre-exemple" if "Contre-exemple" in line else (
            "question ouverte" if section.startswith("8.") else "exemple")
        for cid, quote in CITE.findall(line):
            rows.append({"section": section, "role": role, "id": int(cid), "quote": quote})
    return rows


def main() -> int:
    df = pd.read_csv(DATA, encoding="utf-8")
    ana = df[df["in_analysis"] == True].set_index("id")
    cites = parse(CODEBOOK.read_text(encoding="utf-8"))

    out_rows, problems = [], 0
    for c in cites:
        in_set = c["id"] in ana.index
        found = in_set and norm(c["quote"]) in norm(ana.at[c["id"], "description"])
        short = len(c["quote"].split()) <= MAX_QUOTE_WORDS
        ok = in_set and found and short
        problems += not ok
        r = ana.loc[c["id"]] if in_set else None
        menu = "" if r is None else f'{r["report_type"]} / {r["menu_type"]}' + (
            f' / {r["menu_subtype"]}' if isinstance(r["menu_subtype"], str) else "")
        out_rows.append({**c, "ok": ok, "in_set": in_set, "found": found, "short": short,
                         "menu": menu, "menu_theme": "" if r is None or pd.isna(r["menu_theme"]) else r["menu_theme"],
                         "lang": "" if r is None else r["lang"]})

    n_ids = len({c["id"] for c in cites})
    print(f"{len(cites)} citations, {n_ids} distinct reports, {problems} problem(s)")
    for r in out_rows:
        if not r["ok"]:
            print(f"  PROBLEM #{r['id']}: in_set={r['in_set']} quote_found={r['found']} short={r['short']} | {r['quote']}")

    h = [f"<p><strong>{len(cites)}</strong> citations of <strong>{n_ids}</strong> distinct reports in "
         f"<code>docs/codebook_fr.md</code>. Check: every ID is in the analysis set, every quote is found in that "
         f"report's description (case and spacing ignored) and is at most {MAX_QUOTE_WORDS} words. "
         f"<strong>Problems: {problems}.</strong></p>",
         "<p>The <em>menu</em> columns show what the platform's drop-down menus say, and the L0 theme they map to. "
         "Several counter-examples were picked on purpose where the menu and the text disagree.</p>",
         "<table><tr><th>section</th><th>role</th><th>id</th><th>quote (a few words)</th><th>menu</th>"
         "<th>L0 theme</th><th>check</th></tr>"]
    for r in out_rows:
        h.append(f"<tr><td>{esc(r['section'])}</td><td>{esc(r['role'])}</td><td class=num>{r['id']}</td>"
                 f"<td>« {esc(r['quote'])} »</td><td>{esc(r['menu'])}</td><td>{esc(r['menu_theme'])}</td>"
                 f"<td>{'ok' if r['ok'] else '<strong>PROBLEM</strong>'}</td></tr>")
    h.append("</table>")
    OUT.write_text("\n".join(h), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
