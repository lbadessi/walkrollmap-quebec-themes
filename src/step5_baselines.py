"""Step 5a: methods that need no API.

L0 menus    : the step 2 menu -> theme mapping (src/menu_to_theme.py), no text used.
L1 keywords : FR + EN regex per label, written from the codebook and tuned on DEV only.
              Main theme = theme with most keyword hits; if none, the L0 menu theme.
L2 tfidf_lr : TF-IDF (word 1-2 grams + char 2-5 grams) + logistic regression, one-vs-rest,
              balanced class weights, C chosen by 5-fold CV on dev. Dev predictions are
              out-of-fold; test predictions come from a model fit on all dev.

Writes outputs/predictions/{L0_menus,L1_keywords,L2_tfidf_lr}.csv for all gold reports.

Run:  python -m src.step5_baselines
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from src.step5_common import ALL, FLAGS, POV, SEED, THEMES, load_gold, load_reports, macro_f1, save_pred

# ---------------------------------------------------------------- L0
def l0(rep: pd.DataFrame, ids) -> pd.DataFrame:
    r = rep.loc[ids]
    p = pd.DataFrame(0, index=ids, columns=ALL)
    for t in THEMES:
        p[t] = (r["menu_theme"] == t).astype(int)
    for f in FLAGS:
        p[f] = r[f"menu_{f}"].fillna(False).astype(bool).astype(int)
    p["theme_principal"] = r["menu_theme"].fillna("aucun")
    p["point_de_vue"] = ""   # menus say nothing about the viewpoint
    return p


# ---------------------------------------------------------------- L1
# Version 2 (2026-12-20): after one look at DEV errors (see step5.json for the changes).
KW = {
    "vitesse_volume_auto": r"vitesse|roul\w* (trop |très )?vite|rapide|excès|\d+ ?km|achaland|trafic|circulation (dense|intense|importante)|"
                           r"beaucoup de (voitures|véhicules|circulation|camions)|camions?|véhicules lourds|dos d.âne|ralenti|transit|autoroute|"
                           r"speed|fast|traffic|trucks?|busy road",
    "traversees": r"travers|passage (piéton|pour piétons|protégé)|passages? piétons|feux?( de circulation| piéton| rouge| vert)?\b|lumière|intersection|"
                  r"c[èe]d\w+ le passage|priorité|tourn\w+ à (droite|gauche)|virage|bouton|signal sonore|brigadier|traverse|"
                  r"cross|intersection|turning|yield|crosswalk|light",
    "navigation_connectivite": r"connexion|connecter|raccourci|détour|lien (piéton|cyclable)|aucun (chemin|lien|passage)|pas de (chemin|lien)|"
                               r"panneaux? (de direction|d.orientation)|signalisation|configuration|complexe|mal situé|que peut-on faire|"
                               r"connect|shortcut|detour|wayfinding|no way to|configured",
    "autres_usagers": r"chiens?|(cyclistes?|vélos?|trottinettes?) (vont|roulent|arrivent|circulent) (très )?vite|sentier partagé|piste multi|"
                      r"vélos? sur le trottoir|(cyclistes?|vélos?)[^.]{0,40}piétons|piétons[^.]{0,40}(cyclistes?|vélos?)|"
                      r"\bdogs?\b|cyclists? (ride|speed)|shared path",
    "confort_personnel": r"\bbancs?\b|ombre|arbres?|fontaine|toilettes?|abribus|s.asseoir|\bbench|shade|trees?|fountain|washroom",
    "securite_personnelle": r"éclair|lampadaire|sombre|noirceur|isolé|insécurit|harc[eè]lement|intoxiqu|agressi|attroupement|"
                            r"lighting|\bdark\b|harass|unsafe at night",
    "qualite_trottoirs": r"trottoir|accotement|marcher (dans|sur) la (rue|route|chaussée)|étroit|obstru|bloqu|poteau|bateau pavé|bordure|"
                         r"aménagement pour les piétons|sidewalk|shoulder|narrow|curb|walk (in|on) the (street|road)",
    "meteo": r"neige|glace|glacé|glissant|verglas|flaque|inond|feuilles mortes|snow|\bice\b|\bicy\b|puddle|flood",
    "aide_mobilite": r"fauteuil|poussette|pousette|poucette|marchette|déambulat|quadriporteur|triporteur|chaise roulante|\bcannes? blanche|"
                     r"malvoyant|non-voyant|wheelchair|stroller|\bwalker\b|mobility scooter|visually impaired",
    "entretien_hiver": r"fissur|nids?[ -]de[ -]poule|soulev|abîm|brisé|endommag|travaux|chantier|gravier|effacé|en panne|défectueu|"
                       r"pothole|crack|construction|broken|faded",
    "conflit_usagers_vulnerables": r"(cyclistes?|vélos?|trottinettes?)[^.]{0,60}(piétons?|marcheu)[^.]{0,40}(collision|frôl|coup|danger|confront|accroch)|"
                                   r"(piétons?|marcheu)[^.]{0,60}(cyclistes?|vélos?|trottinettes?)[^.]{0,40}(collision|frôl|coup|danger|confront|accroch)|"
                                   r"presque collision|vélos? sur le trottoir|cyclists? (hit|nearly hit)",
}
POV_KW = {
    "cycliste": r"je roulais|à vélo|en vélo|mon vélo|ma bicyclette|en tant que cycliste|i was (biking|cycling|riding)|my bike|planchiste|trottinette",
    "conducteur": r"ma voiture|mon auto|en voiture|je conduis|en auto|my car|while driving",
}


def l1(rep: pd.DataFrame, ids) -> pd.DataFrame:
    txt = rep.loc[ids, "description"].fillna("")
    p = pd.DataFrame(0, index=ids, columns=ALL)
    hits = {}
    for c, rx in KW.items():
        n = txt.str.count(re.compile(rx, re.IGNORECASE))
        p[c] = (n > 0).astype(int)
        hits[c] = n
    h = pd.DataFrame(hits)[THEMES]
    best = h.idxmax(axis=1).where(h.max(axis=1) > 0)
    p["theme_principal"] = best.fillna(rep.loc[ids, "menu_theme"]).fillna("aucun")
    pov = pd.Series("pieton", index=ids)
    for v in ("conducteur", "cycliste"):
        pov[txt.str.contains(POV_KW[v], case=False, regex=True)] = v
    p["point_de_vue"] = pov
    return p


# ---------------------------------------------------------------- L2
def features(train_txt, other_txt):
    w = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True, lowercase=True)
    ch = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, lowercase=True)
    Xtr = hstack([w.fit_transform(train_txt), ch.fit_transform(train_txt)]).tocsr()
    Xo = hstack([w.transform(other_txt), ch.transform(other_txt)]).tocsr()
    return Xtr, Xo


MIN_POS = 5   # below this many dev positives a classifier isn't trained (predicts 0)


def l2(rep: pd.DataFrame, gold: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    dev = gold[gold["split"] == "dev"]
    test = gold[gold["split"] == "test"]
    Xd, Xt = features(rep.loc[dev.index, "description"].fillna(""), rep.loc[test.index, "description"].fillna(""))
    p = pd.DataFrame(0, index=gold.index, columns=ALL)
    info = {}
    for c in ALL:
        y = dev[c].to_numpy()
        if y.sum() < MIN_POS:
            info[c] = f"not trained ({int(y.sum())} dev positives)"
            continue
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
        best = max([0.3, 1, 3, 10], key=lambda C: f1_score(
            y, cross_val_predict(LogisticRegression(C=C, class_weight="balanced", max_iter=2000), Xd, y, cv=cv), zero_division=0))
        m = LogisticRegression(C=best, class_weight="balanced", max_iter=2000)
        p.loc[dev.index, c] = cross_val_predict(m, Xd, y, cv=cv)
        p.loc[test.index, c] = m.fit(Xd, y).predict(Xt)
        info[c] = f"C={best}"
    for col in ("theme_principal", "point_de_vue"):
        y = dev[col].to_numpy()
        counts = pd.Series(y).value_counts()
        keep = counts[counts >= 5].index   # rarer classes can't be learned from 125 reports
        yk = np.where(np.isin(y, keep), y, counts.index[0])
        m = LogisticRegression(C=3, class_weight="balanced", max_iter=2000)
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
        p.loc[dev.index, col] = cross_val_predict(m, Xd, yk, cv=cv)
        p.loc[test.index, col] = m.fit(Xd, yk).predict(Xt)
        info[col] = f"classes learned: {', '.join(map(str, keep))}"
    return p, info


def main() -> None:
    rep, gold = load_reports(), load_gold()
    ids = gold.index
    dev = gold[gold["split"] == "dev"]
    out = {"L0_menus": l0(rep, ids), "L1_keywords": l1(rep, ids)}
    p2, info = l2(rep, gold)
    out["L2_tfidf_lr"] = p2
    for k, p in out.items():
        save_pred(k, p)
        print(f"{k:12s} DEV macro-F1 themes {macro_f1(dev, p, THEMES):.2f} | flags {macro_f1(dev, p, FLAGS):.2f} | "
              f"main acc {(p.loc[dev.index, 'theme_principal'] == dev['theme_principal']).mean():.2f}")
    print("L2:", info)


if __name__ == "__main__":
    main()
