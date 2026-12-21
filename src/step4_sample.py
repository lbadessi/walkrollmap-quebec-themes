"""Step 4a: draw the gold-standard sample (300 reports), split it into 200 train/dev
and 100 locked test, and pick 50 reports for the intra-coder relabel.

Design (decided with Salmane on 2026-12-17, see site/steps/step4.json):
  A. Rare flags: for each of the 3 PhD flags, draw up to N_PER_FLAG reports from its
     keyword pool (keyword hits in FR or EN, plus reports the menus already flag).
     Smallest pool first, without replacement.
  B. English: top up English reports to N_ENGLISH, allocated by report type.
  C. Fill the rest with French reports, stratified by report type (proportional).
  Then: shuffle (labelling order), stratified 200/100 split on the sampling stratum,
  random 50 for the relabel.

Writes (ids and design only, no descriptions -> safe to commit):
  data/labels/sample.csv          order, id, stratum, relabel
  data/labels/train_dev_ids.csv   200 ids
  data/labels/test_ids.csv        100 ids  (LOCKED: never used for tuning or training)
  data/labels/relabel_ids.csv     50 ids
  data/labels/sampling.json       seed, regexes, pool sizes, counts

Run:  python -m src.step4_sample          (refuses to overwrite once labels exist)
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "quebec_reports.csv"
LABELS = ROOT / "data" / "labels"

SEED = 20261217
N_TOTAL, N_TEST, N_RELABEL = 300, 100, 50
N_PER_FLAG = 40      # keyword hits are not all positives; aim for >= ~25 true positives per flag
N_ENGLISH = 30       # proportional allocation would give only ~8 English reports

# Keyword pools (case-insensitive). Deliberately broad: they only choose what to show
# the coder, they never decide a label.
KEYWORDS = {
    "aide_mobilite": (
        r"fauteuil|poussette|pousette|poucette|déambulat|marchette|quadriporteur|triporteur|"
        r"\bcannes?\b|aveugle|malvoyant|non-voyant|mobilité réduite|chaise roulante|"
        r"wheelchair|stroller|pram|walker|mobility (?:aid|scooter|device)|blind|visually impaired|\bcane\b"
    ),
    "conflit_usagers_vulnerables": (
        r"vélo|velo\b|cycliste|bicyclette|trottinette|patinette|planchiste|monoroue|sentier partagé|piste multi|"
        r"\bbikes?\b|cyclist|bicycle|e-?scooter|skateboard|multi-use"
    ),
    "entretien_hiver": (
        r"déneig|deneig|glace|glacé|glissant|verglas|gravier|gravelle|nids?[ -]de[ -]poule|fissur|"
        r"soulev|travaux|chantier|entretien|effacé|en panne|"
        r"\bsnow|\bice\b|icy|pothole|crack|construction|maintenance|faded|gravel"
    ),
}


def largest_remainder(counts: pd.Series, n: int) -> pd.Series:
    """Allocate n draws proportionally to counts (integers summing to n)."""
    raw = counts / counts.sum() * n
    base = np.floor(raw).astype(int)
    rest = n - base.sum()
    order = (raw - base).sort_values(ascending=False).index[:rest]
    base[order] += 1
    return base


def main(force: bool = False) -> int:
    if not force and any((LABELS / f).exists() for f in ("gold.csv", "gold_relabel.csv")):
        print("Labels already exist in data/labels: the sample is frozen. Use --force only if you mean to redraw.")
        return 1
    rng = np.random.default_rng(SEED)
    df = pd.read_csv(DATA, encoding="utf-8")
    df = df[df["in_analysis"] == True].copy()
    text = df["description"].fillna("")

    chosen: dict[int, str] = {}   # id -> stratum
    pools = {}
    for flag in sorted(KEYWORDS, key=lambda f: (text.str.contains(KEYWORDS[f], case=False, regex=True)
                                                | (df[f"menu_{f}"] == True)).sum()):
        hit = text.str.contains(KEYWORDS[flag], case=False, regex=True) | (df[f"menu_{flag}"] == True)
        pool = df.loc[hit, "id"].tolist()
        avail = [i for i in pool if i not in chosen]
        take = rng.choice(avail, size=min(N_PER_FLAG, len(avail)), replace=False)
        for i in take:
            chosen[int(i)] = f"mot-clé:{flag}"
        pools[flag] = {"pool": len(pool), "available": len(avail), "drawn": int(len(take))}

    rest = df[~df["id"].isin(chosen)]
    en_have = df[df["id"].isin(chosen) & (df["lang"] == "en")].shape[0]
    en_rest = rest[rest["lang"] == "en"]
    en_alloc = largest_remainder(en_rest["report_type"].value_counts(), max(0, N_ENGLISH - en_have))
    for t, n in en_alloc.items():
        ids = en_rest.loc[en_rest["report_type"] == t, "id"].to_numpy()
        for i in rng.choice(ids, size=min(n, len(ids)), replace=False):
            chosen[int(i)] = f"aléatoire:{t}|en"

    rest = df[~df["id"].isin(chosen) & (df["lang"] == "fr")]
    fr_alloc = largest_remainder(rest["report_type"].value_counts(), N_TOTAL - len(chosen))
    for t, n in fr_alloc.items():
        ids = rest.loc[rest["report_type"] == t, "id"].to_numpy()
        for i in rng.choice(ids, size=n, replace=False):
            chosen[int(i)] = f"aléatoire:{t}|fr"
    assert len(chosen) == N_TOTAL, len(chosen)

    s = pd.DataFrame({"id": list(chosen), "stratum": list(chosen.values())})
    s = s.iloc[rng.permutation(len(s))].reset_index(drop=True)
    s.insert(0, "order", range(1, len(s) + 1))
    # Split on a coarse stratum so every group has enough members for a stratified split.
    coarse = s["stratum"].str.split(":").str[0] + ":" + s["stratum"].str.split(":").str[1].str.split("|").str[-1]
    trd, test = train_test_split(s["id"], test_size=N_TEST, random_state=SEED, stratify=coarse)
    s["relabel"] = s["id"].isin(rng.choice(s["id"].to_numpy(), size=N_RELABEL, replace=False))

    LABELS.mkdir(parents=True, exist_ok=True)
    s.to_csv(LABELS / "sample.csv", index=False, encoding="utf-8")
    pd.DataFrame({"id": sorted(trd)}).to_csv(LABELS / "train_dev_ids.csv", index=False)
    pd.DataFrame({"id": sorted(test)}).to_csv(LABELS / "test_ids.csv", index=False)
    pd.DataFrame({"id": sorted(s.loc[s["relabel"], "id"])}).to_csv(LABELS / "relabel_ids.csv", index=False)

    m = df.set_index("id").loc[s["id"]]
    meta = {
        "drawn_on": str(date.today()), "seed": SEED, "population": int(len(df)),
        "n_total": N_TOTAL, "n_test": N_TEST, "n_relabel": N_RELABEL,
        "n_per_flag": N_PER_FLAG, "n_english_target": N_ENGLISH,
        "keywords": KEYWORDS, "flag_pools": pools,
        "strata": s["stratum"].value_counts().to_dict(),
        "sample_by_type_lang": {f"{t}|{l}": int(n) for (t, l), n in m.groupby(["report_type", "lang"]).size().items()},
        "population_by_type_lang": {f"{t}|{l}": int(n) for (t, l), n in df.groupby(["report_type", "lang"]).size().items()},
        "keyword_hits_in_sample": {f: int(m["description"].fillna("").str.contains(k, case=False, regex=True).sum())
                                   for f, k in KEYWORDS.items()},
        "keyword_hits_in_test": {f: int(m.loc[m.index.isin(test), "description"].fillna("")
                                        .str.contains(k, case=False, regex=True).sum()) for f, k in KEYWORDS.items()},
    }
    (LABELS / "sampling.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("flag_pools", "strata", "sample_by_type_lang",
                                           "keyword_hits_in_sample", "keyword_hits_in_test")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(force="--force" in sys.argv))
