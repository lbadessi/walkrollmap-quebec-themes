"""Step 4c: results fragment for the progress site (site/steps/step4_results.html).

Always shows the sample design. Once data/labels/gold.csv exists it adds the labelling
progress and the label distribution; once gold_relabel.csv exists it adds intra-coder
agreement (Cohen's kappa per label on the reports labelled twice).

Run:  python -m src.step4_summary
      python -m src.step4_summary --labels-dir <folder> --out <file>   (testing)
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score

from src.step4_label_tool import FLAGS, POV, THEMES

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "data" / "labels"
DATA = ROOT / "data" / "processed" / "quebec_reports.csv"
TARGET_POS = 25


def esc(s) -> str:
    return html.escape(str(s))


def table(head: list[str], rows: list[list], num_from: int = 1) -> str:
    th = "".join(f"<th{' class=num' if j >= num_from else ''}>{esc(h)}</th>" for j, h in enumerate(head))
    tr = "".join("<tr>" + "".join(f"<td{' class=num' if j >= num_from else ''}>{esc(v)}</td>"
                                  for j, v in enumerate(r)) + "</tr>" for r in rows)
    return f"<table><tr>{th}</tr>{tr}</table>"


def kappa(a: pd.Series, b: pd.Series) -> str:
    if len(set(a) | set(b)) < 2:
        return "n/a (one value only)"
    return f"{cohen_kappa_score(a, b):.2f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels-dir", type=Path, default=SAMPLE_DIR)
    ap.add_argument("--out", type=Path, default=ROOT / "site" / "steps" / "step4_results.html")
    a = ap.parse_args()

    meta = json.loads((SAMPLE_DIR / "sampling.json").read_text(encoding="utf-8"))
    sample = pd.read_csv(SAMPLE_DIR / "sample.csv")
    test_ids = set(pd.read_csv(SAMPLE_DIR / "test_ids.csv")["id"])
    df = pd.read_csv(DATA, encoding="utf-8")
    df = df[df["in_analysis"] == True]
    s = sample.merge(df[["id", "report_type", "lang"]], on="id")
    s["split"] = s["id"].map(lambda i: "test" if i in test_ids else "train/dev")

    P = [f"<p>Drawn on {esc(meta['drawn_on'])} with seed <code>{meta['seed']}</code> from the "
         f"{meta['population']:,} reports of the analysis set: <strong>{meta['n_total']}</strong> reports, "
         f"<strong>{meta['n_total'] - meta['n_test']}</strong> train/dev and <strong>{meta['n_test']}</strong> locked test "
         f"(<code>data/labels/test_ids.csv</code>), plus <strong>{meta['n_relabel']}</strong> to be relabelled a week later.</p>"]

    P.append("<h4>Sampling strata</h4>")
    st = s.groupby("stratum").agg(n=("id", "size"), test=("split", lambda x: (x == "test").sum()))
    P.append(table(["stratum", "reports", "of which test"],
                   [[k, int(r.n), int(r.test)] for k, r in st.sort_values("n", ascending=False).iterrows()]))

    P.append("<h4>Keyword pools for the 3 flags</h4>"
             "<p>Pool = reports whose text matches the flag's keywords, or that the menus already flag. "
             "A keyword hit is not a positive label: only the labels will say how many are real.</p>")
    P.append(table(["flag", "pool (all reports)", "drawn from pool", "keyword hits in sample", "of which test"],
                   [[f, v["pool"], v["drawn"], meta["keyword_hits_in_sample"][f], meta["keyword_hits_in_test"][f]]
                    for f, v in meta["flag_pools"].items()]))

    P.append("<h4>Sample vs population, by report type and language</h4>")
    pop, smp = meta["population_by_type_lang"], meta["sample_by_type_lang"]
    P.append(table(["type | language", "population", "sample", "sample share of stratum"],
                   [[k, f"{pop[k]:,}", smp.get(k, 0), f"{100 * smp.get(k, 0) / pop[k]:.0f}%"] for k in sorted(pop)]))

    gold_p, rel_p = a.labels_dir / "gold.csv", a.labels_dir / "gold_relabel.csv"
    if not gold_p.exists():
        P.append("<h4>Labelling progress</h4><p><strong>0 / 300</strong> labelled. Label distribution and "
                 "agreement will appear here once <code>data/labels/gold.csv</code> exists.</p>")
    else:
        g = pd.read_csv(gold_p, encoding="utf-8")
        g["split"] = g["id"].map(lambda i: "test" if i in test_ids else "train/dev")
        P.append(f"<h4>Labelling progress</h4><p><strong>{len(g)} / {meta['n_total']}</strong> labelled "
                 f"({(g['split'] == 'test').sum()} of the {meta['n_test']} test reports). "
                 f"Marked as unsure: {int(g['incertain'].sum())}. Codebook version(s) used: "
                 f"{esc(', '.join(sorted(g['version_livre_codes'].astype(str).unique())))}. "
                 f"Labelled by Salmane alone: <strong>{int((g['codeur'] == 'Salmane').sum())}</strong>; "
                 f"corrected with Claude suggestions approved by Salmane (<code>codeur = Salmane+Claude</code>, "
                 f"logged in <code>claude_suggestions_applied.csv</code>): <strong>{int((g['codeur'] == 'Salmane+Claude').sum())}</strong>.</p>")
        rows = []
        for c in THEMES + FLAGS:
            n, nt = int(g[c].sum()), int(g.loc[g["split"] == "test", c].sum())
            note = "" if c in THEMES else ("ok" if n >= TARGET_POS else f"below the ~{TARGET_POS} target")
            rows.append([c, n, f"{100 * n / len(g):.0f}%", nt, note])
        P.append("<h4>Label distribution (multi-label)</h4>")
        P.append(table(["label", "positives", "share", "in test", "flag target"], rows))
        P.append("<p>The sample over-represents the 3 flags on purpose, so these shares are <em>not</em> "
                 "estimates for all Quebec reports.</p>")
        tp = g["theme_principal"].value_counts()
        pv = g["point_de_vue"].value_counts()
        P.append("<h4>Main theme and viewpoint</h4>")
        P.append(table(["theme_principal", "reports"], [[k, int(v)] for k, v in tp.items()]))
        P.append(table(["point_de_vue", "reports"], [[k, int(pv.get(k, 0))] for k in POV]))

        if rel_p.exists():
            r = pd.read_csv(rel_p, encoding="utf-8")
            m = g.merge(r, on="id", suffixes=("_1", "_2"))
            P.append(f"<h4>Intra-coder agreement</h4><p>{len(m)} reports labelled twice, at least 7 days apart.</p>")
            rows = []
            for c in THEMES + FLAGS + ["theme_principal", "point_de_vue"]:
                x, y = m[f"{c}_1"].astype(str), m[f"{c}_2"].astype(str)
                rows.append([c, f"{100 * (x == y).mean():.0f}%", kappa(x, y)])
            P.append(table(["label", "raw agreement", "Cohen's kappa"], rows))
            P.append("<p>With 50 reports and rare labels, kappa is unstable: a single disagreement can move it a lot.</p>")
        else:
            P.append("<h4>Intra-coder agreement</h4><p>Not measured: the one-week relabel was skipped "
                     "(Salmane, 2026-12-17, to finish the project quickly). This is a limitation.</p>")

    a.out.write_text("\n".join(P), encoding="utf-8")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
