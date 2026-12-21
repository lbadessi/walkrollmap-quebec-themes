"""Step 5 shared code: gold data, splits, prediction files and metrics.

Splits (fixed in step 4, never changed here):
  dev  = gold reports not in data/labels/test_ids.csv  (used for tuning keywords, C, prompts)
  test = gold reports in test_ids.csv                  (locked: scored once per method)

Prediction files: outputs/predictions/<method>.csv with columns
  id, the 11 labels (0/1), theme_principal, point_de_vue (empty when a method doesn't predict it).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "quebec_reports.csv"
LABELS = ROOT / "data" / "labels"
PRED = ROOT / "outputs" / "predictions"

THEMES = ["vitesse_volume_auto", "traversees", "navigation_connectivite", "autres_usagers",
          "confort_personnel", "securite_personnelle", "qualite_trottoirs", "meteo"]
FLAGS = ["aide_mobilite", "entretien_hiver", "conflit_usagers_vulnerables"]
ALL = THEMES + FLAGS
POV = ["pieton", "cycliste", "conducteur", "indetermine"]
SEED = 20261220


def load_reports() -> pd.DataFrame:
    df = pd.read_csv(DATA, encoding="utf-8")
    return df[df["in_analysis"] == True].set_index("id")


def load_gold() -> pd.DataFrame:
    """Gold labels with split, language and provenance columns."""
    g = pd.read_csv(LABELS / "gold.csv", encoding="utf-8").set_index("id")
    test = set(pd.read_csv(LABELS / "test_ids.csv")["id"])
    rep = load_reports()
    g["split"] = ["test" if i in test else "dev" for i in g.index]
    g["lang"] = rep.loc[g.index, "lang"]
    g["claude_corrected"] = g["codeur"].eq("Salmane+Claude")
    for c in ALL:
        g[c] = g[c].astype(int)
    return g


def save_pred(method: str, pred: pd.DataFrame) -> Path:
    PRED.mkdir(parents=True, exist_ok=True)
    cols = ALL + ["theme_principal", "point_de_vue"]
    out = pred.reindex(columns=cols)
    for c in ALL:
        out[c] = out[c].fillna(0).astype(int)
    p = PRED / f"{method}.csv"
    out.rename_axis("id").to_csv(p, encoding="utf-8")
    return p


def load_pred(method: str) -> pd.DataFrame:
    p = pd.read_csv(PRED / f"{method}.csv", encoding="utf-8").set_index("id")
    p["theme_principal"] = p["theme_principal"].fillna("")
    p["point_de_vue"] = p["point_de_vue"].fillna("")
    return p


def label_metrics(y: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Per-label support, precision, recall, F1 and Cohen's kappa. NaN when undefined."""
    rows = []
    for c in ALL:
        t, q = y[c].to_numpy(), p.loc[y.index, c].to_numpy()
        n_pos, n_pred = int(t.sum()), int(q.sum())
        if n_pos == 0:
            prec = rec = f1 = np.nan
        else:
            prec, rec, f1, _ = precision_recall_fscore_support(t, q, average="binary", zero_division=0)
        kap = cohen_kappa_score(t, q) if len(set(t) | set(q)) > 1 else np.nan
        rows.append({"label": c, "positives": n_pos, "predicted": n_pred,
                     "precision": prec, "recall": rec, "f1": f1, "kappa": kap})
    return pd.DataFrame(rows).set_index("label")


def macro_f1(y: pd.DataFrame, p: pd.DataFrame, labels: list[str]) -> float:
    f = []
    for c in labels:
        t, q = y[c].to_numpy(), p.loc[y.index, c].to_numpy()
        if t.sum() == 0:
            continue
        f.append(precision_recall_fscore_support(t, q, average="binary", zero_division=0)[2])
    return float(np.mean(f)) if f else np.nan


def main_acc(y: pd.DataFrame, p: pd.DataFrame) -> float:
    q = p.loc[y.index, "theme_principal"]
    return float((q == y["theme_principal"]).mean()) if (q != "").any() else np.nan


def pov_acc(y: pd.DataFrame, p: pd.DataFrame) -> float:
    q = p.loc[y.index, "point_de_vue"]
    return float((q == y["point_de_vue"]).mean()) if (q != "").any() else np.nan


def bootstrap_ci(y: pd.DataFrame, p: pd.DataFrame, fn, n: int = 2000, seed: int = SEED) -> tuple[float, float]:
    """95% percentile interval of fn(y_resampled, p) over report-level resamples."""
    rng = np.random.default_rng(seed)
    ids = y.index.to_numpy()
    vals = []
    for _ in range(n):
        s = rng.choice(ids, size=len(ids), replace=True)
        v = fn(y.loc[s], p)
        if not np.isnan(v):
            vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (np.nan, np.nan)
