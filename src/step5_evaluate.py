"""Step 5c: score every method in outputs/predictions/ against the gold labels.

Subsets (rows of the summary):
  test_noleak  locked test minus the 2 reports cited in the codebook (#3052, #3602): HEADLINE
  test         all locked test reports
  dev          gold reports not in test (L1 keywords and L2 C were tuned here: optimistic for them)
  gold         all gold reports
  + for test_noleak and gold: FR only, EN only (EN is tiny: exploratory), and
    without the rows the user corrected with Claude ('Salmane+Claude', step 4 rule).

Metrics: macro-F1 over the 8 themes and over the 3 flags (labels with no positive in the subset
are skipped), main-theme accuracy, point-of-view accuracy; bootstrap 95% CI (2,000 report-level
resamples) on the headline subset. Per-label P/R/F1/kappa and main-theme confusion matrices.

Writes outputs/eval/{summary,per_label}.csv and outputs/eval/confusion_<method>.csv.
Run:  python -m src.step5_evaluate
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.step5_common import (ALL, FLAGS, PRED, ROOT, THEMES, bootstrap_ci, label_metrics, load_gold,
                              load_pred, macro_f1, main_acc, pov_acc)

LEAK = [3052, 3602]          # test reports quoted as examples in docs/codebook_fr.md
OUT = ROOT / "outputs" / "eval"


def subsets(g: pd.DataFrame) -> dict[str, pd.DataFrame]:
    test = g[g["split"] == "test"]
    noleak = test.drop(index=[i for i in LEAK if i in test.index])
    s = {"test_noleak": noleak, "test": test, "dev": g[g["split"] == "dev"], "gold": g}
    for name, d in [("test_noleak", noleak), ("gold", g)]:
        s[f"{name}_fr"] = d[d["lang"] == "fr"]
        s[f"{name}_en"] = d[d["lang"] == "en"]
        s[f"{name}_no_claude_rows"] = d[~d["claude_corrected"]]
    return s


def fast_macro_f1(y: pd.DataFrame, p: pd.DataFrame, labels: list[str]) -> float:
    """Same as step5_common.macro_f1 (labels without positives skipped), in numpy for the bootstrap."""
    t = y[labels].to_numpy()
    q = p.loc[y.index, labels].to_numpy()
    tp = (t & q).sum(0)
    denom = t.sum(0) + q.sum(0)
    keep = t.sum(0) > 0
    return float(np.mean(2 * tp[keep] / denom[keep])) if keep.any() else np.nan


def fmt_ci(ci: tuple[float, float]) -> str:
    return f"[{ci[0]:.2f}, {ci[1]:.2f}]"


def review(g: pd.DataFrame) -> None:
    """Does the L5 review flag (L4 vs L1 disagreement) catch L5's errors? -> outputs/eval/review_flags.csv"""
    f = ROOT / "cache" / "L5_review_flags.csv"
    if not f.exists() or not (PRED / "L5_combined.csv").exists():
        return
    fl = pd.read_csv(f).set_index("id")["n_disagree"] > 0
    p = load_pred("L5_combined")
    rows = []
    for sname, y in subsets(g).items():
        if sname not in ("test_noleak", "dev", "gold"):
            continue
        err = (y[ALL] != p.loc[y.index, ALL])
        wrong_any = err.any(axis=1)
        flagged = fl.loc[y.index]
        rows.append({"subset": sname, "n": len(y), "flagged": int(flagged.sum()),
                     "exact_match_flagged": float((~wrong_any[flagged]).mean()),
                     "exact_match_unflagged": float((~wrong_any[~flagged]).mean()),
                     "label_errors": int(err.to_numpy().sum()),
                     "label_errors_in_flagged": int(err[flagged].to_numpy().sum())})
    r = pd.DataFrame(rows)
    r.to_csv(OUT / "review_flags.csv", index=False, encoding="utf-8")
    print(r.round(2).to_string(index=False))


def main() -> None:
    g = load_gold()
    OUT.mkdir(parents=True, exist_ok=True)
    methods = sorted(p.stem for p in PRED.glob("*.csv"))
    summ, per = [], []
    for m in methods:
        p = load_pred(m)
        missing = g.index.difference(p.index)
        if len(missing):
            print(f"{m}: {len(missing)} gold reports without prediction, skipped in scoring")
        for sname, y in subsets(g).items():
            y = y[y.index.isin(p.index)]
            assert abs(np.nan_to_num(fast_macro_f1(y, p, THEMES)) - np.nan_to_num(macro_f1(y, p, THEMES))) < 1e-9
            row = {"method": m, "subset": sname, "n": len(y),
                   "themes_macro_f1": macro_f1(y, p, THEMES), "flags_macro_f1": macro_f1(y, p, FLAGS),
                   "main_acc": main_acc(y, p), "pov_acc": pov_acc(y, p)}
            if sname == "test_noleak":
                row["themes_ci"] = fmt_ci(bootstrap_ci(y, p, lambda a, b: fast_macro_f1(a, b, THEMES)))
                row["flags_ci"] = fmt_ci(bootstrap_ci(y, p, lambda a, b: fast_macro_f1(a, b, FLAGS)))
                row["main_ci"] = fmt_ci(bootstrap_ci(y, p, main_acc))
                if (p["point_de_vue"] != "").any():
                    row["pov_ci"] = fmt_ci(bootstrap_ci(y, p, pov_acc))
            summ.append(row)
            if sname in ("test_noleak", "test", "dev", "gold"):
                lm = label_metrics(y, p).reset_index()
                lm.insert(0, "subset", sname)
                lm.insert(0, "method", m)
                per.append(lm)
            if sname == "test_noleak":
                cm = pd.crosstab(y["theme_principal"].rename("gold"),
                                 p.loc[y.index, "theme_principal"].rename("pred"))
                cm.to_csv(OUT / f"confusion_{m}.csv", encoding="utf-8")
    review(g)
    s = pd.DataFrame(summ)
    s.to_csv(OUT / "summary.csv", index=False, encoding="utf-8")
    pd.concat(per).to_csv(OUT / "per_label.csv", index=False, encoding="utf-8")
    with pd.option_context("display.width", 200, "display.max_columns", 20, "display.float_format", "{:.2f}".format):
        print(s[s["subset"].isin(["test_noleak", "test", "dev"])].to_string(index=False))


if __name__ == "__main__":
    main()
