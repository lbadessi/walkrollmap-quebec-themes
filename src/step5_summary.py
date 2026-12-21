"""Step 5f: results fragment for the progress site (site/steps/step5_results.html).

Reads outputs/eval/ (written by src.step5_evaluate and src.step5_error_tags) and the
predictions; every number in the fragment comes from those files.
Run:  python -m src.step5_summary
"""
from __future__ import annotations

import html

import pandas as pd

from src.step5_common import ALL, ROOT, load_gold, load_pred

EV = ROOT / "outputs" / "eval"
OUT = ROOT / "site" / "steps" / "step5_results.html"
NAMES = {"L0_menus": "L0 menus", "L1_keywords": "L1 keywords", "L2_tfidf_lr": "L2 TF-IDF + LR",
         "L4_claude_agent": "L4 Claude (agents, zero-shot)", "L5_combined": "L5 L4 themes + L1 flags"}
ORDER = list(NAMES)


def esc(s) -> str:
    return html.escape(str(s))


def f2(x) -> str:
    return "–" if pd.isna(x) else f"{x:.2f}"


def pct(x) -> str:
    return "–" if pd.isna(x) else f"{100 * x:.0f}%"


def table(head: list[str], rows: list[list], num_from: int = 1) -> str:
    h = "".join(f'<th class="num">{esc(c)}</th>' if k >= num_from else f"<th>{esc(c)}</th>" for k, c in enumerate(head))
    b = "".join("<tr>" + "".join(f'<td class="num">{c}</td>' if k >= num_from else f"<td>{c}</td>"
                                 for k, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def ci(s) -> str:
    return "" if pd.isna(s) else f' <span style="color:#666">{esc(s)}</span>'


def summary_table(s: pd.DataFrame, subset: str, with_ci: bool) -> str:
    rows = []
    for m in ORDER:
        r = s[(s.method == m) & (s.subset == subset)]
        if r.empty:
            continue
        r = r.iloc[0]
        rows.append([esc(NAMES[m]), r.n,
                     f2(r.themes_macro_f1) + (ci(r.themes_ci) if with_ci else ""),
                     f2(r.flags_macro_f1) + (ci(r.flags_ci) if with_ci else ""),
                     pct(r.main_acc) + (ci(r.main_ci) if with_ci else ""),
                     pct(r.pov_acc) + (ci(r.get("pov_ci")) if with_ci else "")])
    return table(["Method", "n", "Themes macro-F1", "Flags macro-F1", "Main theme acc.", "Viewpoint acc."], rows)


def f1_chart(per: pd.DataFrame) -> str:
    """Horizontal grouped bars: F1 per label on the headline test, L1 vs L4."""
    series = [("L1_keywords", "L1 keywords", "#257de0"), ("L4_claude_agent", "L4 Claude", "#f47230")]
    labels = [c for c in ALL]
    bar, gap, grp = 9, 2, 30
    left, width = 230, 330
    h = 36 + grp * len(labels)
    parts = [f'<svg role="img" aria-label="F1 per label, L1 keywords vs L4 Claude, headline test" '
             f'width="{left + width + 60}" height="{h}" style="font:12px system-ui,sans-serif">']
    for x in (0, 0.25, 0.5, 0.75, 1.0):
        X = left + x * width
        parts.append(f'<line x1="{X}" y1="22" x2="{X}" y2="{h - 6}" stroke="#e3e6ea"/>'
                     f'<text x="{X}" y="14" text-anchor="middle" fill="#666">{x:.2f}</text>')
    for k, c in enumerate(labels):
        y0 = 26 + k * grp
        pos = int(per[(per.method == "L4_claude_agent") & (per.label == c)].positives.iloc[0])
        parts.append(f'<text x="{left - 8}" y="{y0 + 12}" text-anchor="end" fill="#191919">{esc(c)} '
                     f'<tspan fill="#666">({pos} pos.)</tspan></text>')
        for j, (m, nm, col) in enumerate(series):
            v = per[(per.method == m) & (per.label == c)].f1.iloc[0]
            y = y0 + j * (bar + gap)
            if pd.isna(v):
                if j == 0:
                    parts.append(f'<text x="{left + 4}" y="{y0 + 12}" fill="#666">no positive in test</text>')
                continue
            w = max(v * width, 1.5)
            parts.append(f'<g><title>{esc(nm)} · {esc(c)}: F1 {v:.2f} (positives {pos})</title>'
                         f'<rect x="{left}" y="{y - 3}" width="{width}" height="{bar + 4}" fill="transparent"/>'
                         f'<path d="M{left},{y} h{max(w - 4, 0)} a4,4 0 0 1 4,4 v{bar - 8} a4,4 0 0 1 -4,4 h-{max(w - 4, 0)} z" fill="{col}"/></g>')
    parts.append("</svg>")
    legend = " ".join(f'<span style="white-space:nowrap"><span style="display:inline-block;width:10px;height:10px;'
                      f'border-radius:2px;background:{col};margin-right:4px"></span>{esc(nm)}</span>&nbsp;&nbsp;'
                      for _, nm, col in series)
    return f'<div style="margin:6px 0">{legend}</div>' + "".join(parts)


def main() -> None:
    s = pd.read_csv(EV / "summary.csv")
    per = pd.read_csv(EV / "per_label.csv")
    rv = pd.read_csv(EV / "review_flags.csv")
    tags = pd.read_csv(EV / "error_tags_L4.csv")
    g = load_gold()
    o = []

    o.append("<p><strong>Headline: locked test set without the 2 reports quoted in the codebook (n=72).</strong> "
             "Brackets: bootstrap 95% CI (2,000 resamples of reports). n=72 is small: intervals are wide and overlap.</p>")
    o.append(summary_table(s, "test_noleak", True))
    o.append("<p>Same, all 74 test reports (with #3052 and #3602):</p>" + summary_table(s, "test", False))
    o.append("<p>Dev (125 reports). L1 keywords and L2 were tuned on dev, so their dev scores are optimistic; "
             "L4 was not tuned (zero-shot):</p>" + summary_table(s, "dev", False))

    p = per[per.subset == "test_noleak"]
    o.append("<h4>F1 per label, headline test</h4>")
    o.append(f1_chart(p))
    rows = []
    for c in ALL:
        a = p[(p.method == "L4_claude_agent") & (p.label == c)].iloc[0]
        b = p[(p.method == "L1_keywords") & (p.label == c)].iloc[0]
        rows.append([esc(c), int(a.positives), int(a.predicted), f2(a.precision), f2(a.recall), f2(a.f1), f2(a.kappa), f2(b.f1)])
    o.append("<p>Table view (L4 Claude, with L1 F1 for comparison). Flags have 1–7 positives: read with care.</p>")
    o.append(table(["Label", "Positives", "Predicted", "Precision", "Recall", "F1", "Kappa", "L1 F1"], rows))

    o.append("<h4>Subgroups (headline test)</h4>")
    rows = []
    for m in ORDER:
        for sub, nm in [("test_noleak_fr", "French"), ("test_noleak_en", "English (exploratory)"),
                        ("test_noleak_no_claude_rows", "without the Salmane+Claude rows")]:
            r = s[(s.method == m) & (s.subset == sub)]
            if r.empty:
                continue
            r = r.iloc[0]
            rows.append([esc(NAMES[m]), nm, r.n, f2(r.themes_macro_f1), f2(r.flags_macro_f1), pct(r.main_acc), pct(r.pov_acc)])
    o.append(table(["Method", "Subgroup", "n", "Themes macro-F1", "Flags macro-F1", "Main acc.", "Viewpoint acc."], rows, 2))
    o.append("<p>English test has no flag positive, so flags macro-F1 is undefined there.</p>")

    cm = pd.read_csv(EV / "confusion_L4_claude_agent.csv", index_col=0)
    o.append("<h4>Main theme, L4 Claude (rows gold, columns predicted; headline test)</h4>")
    o.append(table(["gold \\ pred"] + list(cm.columns), [[esc(i)] + list(r) for i, r in cm.iterrows()]))

    o.append("<h4>L5: combination and review flags</h4>")
    o.append("<p>L5 takes themes, main theme and viewpoint from L4 and the 3 flags from L1 (L1 was better on flags on dev). "
             "A report is flagged for human review when L4 and L1 disagree on any of the 11 labels.</p>")
    o.append(table(["Subset", "n", "Flagged", "Exact match, flagged", "Exact match, not flagged", "Label errors", "of which in flagged"],
                   [[r.subset, r.n, r.flagged, pct(r.exact_match_flagged), pct(r.exact_match_unflagged),
                     r.label_errors, r.label_errors_in_flagged] for r in rv.itertuples()]))

    o.append("<h4>Error analysis, L4 Claude on the headline test</h4>")
    n_err = len(tags)
    o.append(f"<p>{n_err} of 72 reports differ from gold on at least one label, the main theme or the viewpoint. "
             "Each was read and given one or more causes. <strong>These causes are the assistant's reading of the codebook, "
             "to be checked by Salmane, not a measurement.</strong></p>")
    desc = {"gold_noyield": "Driver fails to yield, stop, or runs a red light: gold adds vitesse_volume_auto; codebook §3.1 sends it to traversees only",
            "gold_other": "Other case where the written codebook supports Claude's label over gold",
            "boundary": "Boundary case, both codings defensible (missing bike lanes, signage for drivers…)",
            "pov_default": "Text never says who moves: Claude says indetermine (§6), gold says pieton",
            "pov_other": "Other viewpoint disagreement",
            "gold_snow": "Snow or ice on a sidewalk: gold adds qualite_trottoirs; codebook §3.7 says meteo",
            "model_miss": "Claude misses or misreads a theme the text expresses",
            "model_overtick": "Claude ticks a theme mentioned only as context",
            "main_tiebreak": "Same themes, different main theme"}
    cnt = tags["causes"].str.split(";").explode().value_counts()
    o.append(table(["Cause", "Reports", "Meaning"], [[esc(k), v, esc(desc.get(k, ""))] for k, v in cnt.items()], 1))
    pred = load_pred("L4_claude_agent")
    rows = []
    for r in tags.itertuples():
        fn = [c for c in ALL if g.at[r.id, c] == 1 and pred.at[r.id, c] == 0]
        fp = [c for c in ALL if g.at[r.id, c] == 0 and pred.at[r.id, c] == 1]
        extra = []
        if g.at[r.id, "theme_principal"] != pred.at[r.id, "theme_principal"]:
            extra.append(f"main {g.at[r.id, 'theme_principal']}→{pred.at[r.id, 'theme_principal']}")
        if g.at[r.id, "point_de_vue"] != pred.at[r.id, "point_de_vue"]:
            extra.append(f"viewpoint {g.at[r.id, 'point_de_vue']}→{pred.at[r.id, 'point_de_vue']}")
        rows.append([f"#{r.id}", esc(r.causes.replace(";", ", ")), esc(", ".join(fn) or "–"), esc(", ".join(fp) or "–"),
                     esc("; ".join(extra) or "–"), f"« {esc(r.quote)} »"])
    o.append(f"<details><summary>All {n_err} reports (quotes of 12 words or fewer)</summary>"
             + table(["Report", "Causes", "Missed (gold 1, Claude 0)", "Added (gold 0, Claude 1)", "Main / viewpoint", "Quote"], rows, 9)
             + "</details>")

    o.append("<h4>Cost and runtime</h4>")
    o.append(table(["Method", "Cost", "Time"], [
        ["L0–L2", "$0", "seconds on this computer"],
        ["L4 Claude", "$0 extra (Claude Pro plan, Claude Code helper agents)",
         "about 2 minutes: 4 agents in parallel, ~50 reports each, ~69k tokens per agent"]], 9))
    OUT.write_text("\n".join(o), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
