"""Step 4d: list labels to re-check against explicit codebook rules.

Each check is a fixed, documented test (keywords + label values). A hit only means
"worth a second look": the coder decides, nothing is changed here.
Writes data/labels/review_ids.csv (id, raison). Rerun after labelling more reports.

Run:  python -m src.step4_review
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "data" / "labels"
DATA = ROOT / "data" / "processed" / "quebec_reports.csv"

AID = r"fauteuil|poussette|pousette|poucette|marchette|déambulat|quadriporteur|triporteur|\bcannes?\b|aveugle|malvoyant|chaise roulante|wheelchair|stroller|walker|blind|\bcane\b"
SNOW = r"déneig|deneig|neige|glace|glacé|glissant|verglas|\bsnow|\bice\b|icy"
REPAIR = r"fissur|trou|nids?[ -]de[ -]poule|soulev|abîm|brisé|travaux|chantier|gravier|effacé|en panne|pothole|crack|construction|broken"

# (column, required value, keyword test or None, reason shown to the coder)
CHECKS = [
    ("aide_mobilite", 1, ("absent", AID),
     "aide_mobilite = 1 mais aucune aide n'est nommée. Livre de codes §4.1 : seulement fauteuil, marchette, quadriporteur, canne, poussette, malvoyance ; « mobilité réduite », enfants ou aînés seuls → 0."),
    ("aide_mobilite", 0, ("present", AID),
     "Une aide est nommée mais aide_mobilite = 0. Livre de codes §4.1 : vérifier si l'aide est liée au problème."),
    # Codebook 1.1 (2026-12-20): snow and ice are meteo only, so the old check
    # "snow mentioned but entretien_hiver = 0" was dropped. The reverse is checked instead.
    ("entretien_hiver", 1, ("snow_only", SNOW),
     "entretien_hiver = 1 mais le texte parle de neige ou de glace et d'aucune réparation. Livre de codes 1.1 §4.2 : la neige et la glace → meteo seulement."),
    ("securite_personnelle", 1, None,
     "securite_personnelle = 1. Livre de codes §3.6 : seulement la peur des personnes ou de l'isolement ; si le risque est la circulation → traversees ou vitesse_volume_auto."),
    ("conflit_usagers_vulnerables", 1, None,
     "conflit_usagers_vulnerables = 1. Livre de codes §4.3 : un conflit entre deux usagers non motorisés (piéton/vélo…) ; une piste cyclable manquante n'en est pas un."),
    ("autres_usagers", 1, None,
     "autres_usagers = 1. Livre de codes §3.4 : le problème vient de cyclistes, trottinettes, chiens… (vérifier qu'une touche n'a pas coché la case par erreur)."),
]


def main() -> None:
    g = pd.read_csv(LABELS / "gold.csv", encoding="utf-8")
    d = pd.read_csv(DATA, encoding="utf-8").set_index("id")
    text = d.loc[g["id"], "description"].fillna("").reset_index(drop=True)
    reasons: dict[int, list[str]] = {}
    counts = []
    for col, val, kw, why in CHECKS:
        hit = g[col] == val
        if kw:
            has = text.str.contains(kw[1], case=False, regex=True)
            if kw[0] == "snow_only":
                hit &= has & ~text.str.contains(REPAIR, case=False, regex=True)
            else:
                hit &= has if kw[0] == "present" else ~has
        counts.append((f"{col}={val}" + (f" + aid/snow keywords {kw[0]}" if kw else ""), int(hit.sum())))
        for i in g.loc[hit, "id"]:
            reasons.setdefault(int(i), []).append(why)
    order = pd.read_csv(LABELS / "sample.csv").set_index("id")["order"]
    # A report counts as re-checked when it is saved after this list was made (cree_le).
    out = pd.DataFrame({"id": list(reasons), "raison": [" | ".join(r) for r in reasons.values()],
                        "cree_le": datetime.now().isoformat(timespec="seconds")})
    out = out.assign(o=out["id"].map(order)).sort_values("o").drop(columns="o")
    out.to_csv(LABELS / "review_ids.csv", index=False, encoding="utf-8")
    print(f"{len(out)} reports to re-check (of {len(g)} labelled)")
    for name, n in counts:
        print(f"  {name}: {n}")


if __name__ == "__main__":
    main()
