"""Step 5e: error analysis of L4 (Claude agents) on the headline test set (72 reports).

The tags below are a READING, not a measurement: the assistant read each test report where L4
differs from gold (any label, main theme or viewpoint), compared it with docs/codebook_fr.md, and
gave one or more causes. Salmane should check them. Quotes are <= 12 words (checked below).

Causes:
  gold_noyield     driver fails to yield / stop / runs a red light: gold adds vitesse_volume_auto,
                   but codebook §3.1 (Exclure, contre-exemple #3350) sends this to traversees only
  gold_snow        snow or ice on a sidewalk: gold adds qualite_trottoirs, codebook §3.7 says meteo
  gold_other       another case where the written codebook supports L4's label over gold
  pov_default      text never says who is moving: L4 says indetermine (§6), gold says pieton
  pov_other        other viewpoint disagreement (pieton vs cycliste/conducteur)
  boundary         genuine boundary case, both codings defensible (bike lanes, driver signage...)
  model_overtick   L4 ticks a theme only mentioned as context
  model_miss       L4 misses or misreads a theme the text expresses
  main_tiebreak    same themes, different main theme

Writes outputs/eval/error_tags_L4.csv and prints counts.
Run:  python -m src.step5_error_tags
"""
from __future__ import annotations

import pandas as pd

from src.step5_common import ROOT

TAGS = {
    3247: ("boundary;pov_other", "les foules de piétons obstruent la piste"),
    4772: ("boundary", "rouler en descendant la 117 c'est assez dangereux"),
    4348: ("boundary;pov_default", "Débarcadère pour l'école St-Joseph trop achalandé"),
    2901: ("boundary;pov_other", "Pas de piste cyclable. Environnement pro voitures."),
    2869: ("gold_noyield", "les automobilistes passe devant celui-ci avec ou sans élèves"),
    2742: ("gold_noyield", "Coupé par un véhicule virant à droite"),
    1962: ("gold_other;pov_other", "absence de trottoirs et de pistes cyclables"),
    2272: ("gold_other", "on a pas de visibilité sur les autos"),
    3061: ("gold_snow", "entasse toute la neige sur la traverse piétonnière"),
    2818: ("gold_other", "aucun véhicule ne tourne à droite"),
    4694: ("gold_noyield", "Les automobilistes ne s'arrêtent à moitié"),
    3361: ("gold_noyield", "Un automobiliste n'a pas voulu arrêter"),
    3093: ("boundary", "les conducteurs ne s'arrêtent presque jamais"),
    4807: ("gold_other", "required to run across 4 lanes to get to the bus stop"),
    4745: ("gold_noyield", "la majorité des automobilistes ne cèdent pas le passage"),
    4289: ("pov_default", "ralentir les gens"),
    2468: ("model_miss;pov_default", "bénéficier d'un entretien programmé sur toute l'année"),
    5076: ("gold_other", "There is no sidewalk on this road"),
    19: ("gold_noyield", "a driver turn left on me"),
    4470: ("gold_other", "Les véhicules roulent très vite sur la rue du Prado"),
    2069: ("pov_default", "Non respect de la limite de vitesse"),
    4389: ("gold_noyield;pov_default", "Véhicules ne s'arrêtent pas au stop."),
    3073: ("model_miss", "l'hiver les marquages piétons sont moins visibles"),
    2740: ("gold_noyield", "drive through red lights, turn before having the turning arrow"),
    2036: ("main_tiebreak", "Les véhicules roulent trop vite"),
    3406: ("gold_noyield", "l'auto allait ne pas faire son stop"),
    2830: ("model_miss", "quasi-autoroute urbaine à traverser"),
    4423: ("boundary", "ça n'encourage vraiment pas les personnes à prendre les transports actifs"),
    2526: ("boundary", "La traverse piétonne pour l'école se trouve dans une courbe"),
    4686: ("boundary", "Absence d'aménagement cyclable."),
    4777: ("boundary", "il n'y a aucune indication au sol"),
    4524: ("gold_other", "There are no sidewalks on either side!!"),
    2586: ("gold_noyield;pov_default", "n'ont pas fait leur arrêt"),
    4635: ("pov_default", "Les gens roulent vite"),
    2353: ("gold_other;pov_other", "utilisé (à tort ou à raison) par des cyclistes"),
    4452: ("gold_other", "Il n'y a pas de place pour les piétons"),
    4802: ("boundary;pov_other", "ceux qui arrive de la lumière ont la priorité"),
    1998: ("gold_snow", "La neige du parc se retrouve constamment sur le trottoir"),
    4368: ("gold_noyield;pov_default", "plusieurs automobilistes grillent le feu rouge"),
    4659: ("gold_other", "Troittoir au passage pour piétons en très mauvaise condition"),
    3348: ("gold_other;pov_other", "les voitures roulent très rapidement"),
    3713: ("model_overtick", "beaucoup de voitures sont stationnées sans attention à la signalisation"),
    2291: ("gold_other", "L'ajout de lignes au sol avec un passage piéton"),
    2228: ("gold_snow", "La portion sous le pont n'est pas déneigée"),
    2182: ("gold_snow", "Déglaçage du tunnel n'est pas fait à l'hiver"),
    2373: ("gold_noyield", "Les conducteurs ne s'arrêtent presque jamais"),
    3312: ("gold_other", "les autos passent à côté de vous"),
    4525: ("gold_other", "the sidewalk ends at Valiquette"),
    2675: ("pov_default", "Un panneau d'arrêt sur Thérien ralentirait leur vitesse"),
    2190: ("gold_other", "on voit mal les cyclistes et les piétons"),
    3432: ("gold_other", "Le lien entre Hull et Gatineau est quasi coupé"),
    4670: ("model_overtick", "they cut you or turn left without checking"),
    3538: ("gold_other", "le passage n'est pas déneigé"),
    5075: ("gold_other", "Missing connection between two busy bikepaths."),
    2310: ("boundary", "Il n'y a pas de piste cyclable"),
}


def main() -> None:
    rows = []
    for i, (tags, quote) in TAGS.items():
        assert len(quote.split()) <= 12, (i, quote)
        rows.append({"id": i, "causes": tags, "quote": quote})
    df = pd.DataFrame(rows)
    out = ROOT / "outputs" / "eval" / "error_tags_L4.csv"
    df.to_csv(out, index=False, encoding="utf-8")
    counts = df["causes"].str.split(";").explode().value_counts()
    print(f"{len(df)} reports tagged\n{counts.to_string()}")


if __name__ == "__main__":
    main()
