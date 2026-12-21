"""Step 4e: apply Claude's label corrections that Salmane approved on 2026-12-20.

Context: the 35 reports flagged by src/step4_review.py were re-saved in 10 seconds
without changes. Salmane asked Claude to propose corrections; Claude proposed changes for
29 reports (group A: a codebook rule applies directly; group B: judgement calls) and
Salmane approved all of them.

Provenance: every changed row gets codeur = "Salmane+Claude", and every changed value is
logged in data/labels/claude_suggestions_applied.csv (id, field, old, new, group, reason).
Step 5 reports scores with and without these reports.

Each change states the expected old value; if any does not match, nothing is written.

Run:  python -m src.step4_apply_suggestions
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "labels" / "gold.csv"
LOG = ROOT / "data" / "labels" / "claude_suggestions_applied.csv"
APPROVED_ON = "2026-12-20"

# (id, field, old, new, group, reason)
CHANGES = [
    *[(i, "aide_mobilite", "1", "0", "A", "aucune aide nommée (enfants, aînés ou bancs) ; décision du 2026-12-17")
      for i in (4348, 2901, 3428, 5076, 4524, 2246, 3300)],
    *[(i, "aide_mobilite", "0", "1", "A", "poussette, triporteur ou fauteuil nommé et touché par le problème (§4.1)")
      for i in (2036, 2226, 2228, 2087, 3194, 3460, 2157)],
    *[(i, "entretien_hiver", "1", "0", "A", "neige seulement ; livre de codes 1.1")
      for i in (2178, 3073)],
    *[(i, "conflit_usagers_vulnerables", "1", "0", "A", "piste ou route cyclable manquante, pas de conflit entre usagers (§4.3)")
      for i in (4772, 1962)],
    *[(i, "securite_personnelle", "1", "0", "A", "le risque est la circulation ou la surface, pas la peur des personnes (§3.6)")
      for i in (1593, 3061, 3185, 4200, 3066, 2182)],
    *[(i, "autres_usagers", "1", "0", "A", "aucun autre usager n'est la cause du problème (§3.4)")
      for i in (2286, 4200, 1839, 4874)],
    (1593, "theme_principal", "securite_personnelle", "navigation_connectivite", "B", "nouveau thème principal après retrait de securite_personnelle"),
    (1593, "entretien_hiver", "0", "1", "B", "travaux (§4.2)"),
    (3061, "theme_principal", "securite_personnelle", "meteo", "B", "nouveau thème principal : neige sur la traversée"),
    (3185, "theme_principal", "securite_personnelle", "vitesse_volume_auto", "B", "nouveau thème principal : circulation sur l'accotement"),
    (2182, "meteo", "0", "1", "B", "glace dans le tunnel"),
    (2182, "theme_principal", "qualite_trottoirs", "meteo", "B", "le problème est le déglaçage"),
    (4200, "vitesse_volume_auto", "0", "1", "B", "danger de la circulation sur la route 117"),
    (4200, "theme_principal", "securite_personnelle", "vitesse_volume_auto", "B", "nouveau thème principal"),
    (1839, "theme_principal", "autres_usagers", "aucun", "B", "aucun thème ne s'applique (idée de quai)"),
    (4874, "entretien_hiver", "1", "0", "B", "erreur probable : rien sur l'entretien"),
    (4874, "traversees", "0", "1", "B", "visibilité des piétons"),
    (4874, "theme_principal", "autres_usagers", "traversees", "B", "nouveau thème principal"),
    (3253, "autres_usagers", "0", "1", "B", "cyclistes rapides sur le sentier ; exemple du livre de codes §3.4"),
    (3253, "theme_principal", "traversees", "autres_usagers", "B", "le problème est le conflit avec les cyclistes"),
    (2755, "autres_usagers", "0", "1", "B", "les cyclistes coupent le chemin aux piétons"),
]


def main() -> int:
    with GOLD.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = {int(r["id"]): r for r in reader}
    order = list(rows)
    bad = [(i, fld, old, rows[i][fld]) for i, fld, old, *_ in CHANGES if rows[i][fld] != old]
    if bad:
        print("Expected old values do not match; nothing written:", bad)
        return 1
    for i, fld, old, new, *_ in CHANGES:
        rows[i][fld] = new
    for i in {c[0] for c in CHANGES}:
        rows[i]["codeur"] = "Salmane+Claude"
        rows[i]["version_livre_codes"] = "1.1"
        r = rows[i]   # sanity: main theme must be one of the ticked themes (or aucun when none)
        ticked = [t for t in ("vitesse_volume_auto", "traversees", "navigation_connectivite", "autres_usagers",
                              "confort_personnel", "securite_personnelle", "qualite_trottoirs", "meteo") if r[t] == "1"]
        assert (r["theme_principal"] in ticked) if ticked else r["theme_principal"] == "aucun", (i, ticked, r["theme_principal"])
    tmp = GOLD.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i in order:
            w.writerow(rows[i])
    os.replace(tmp, GOLD)
    with LOG.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "champ", "ancien", "nouveau", "groupe", "raison", "approuve_par", "approuve_le"])
        for c in CHANGES:
            w.writerow([*c, "Salmane", APPROVED_ON])
    print(f"applied {len(CHANGES)} changes to {len({c[0] for c in CHANGES})} reports; log: {LOG.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
