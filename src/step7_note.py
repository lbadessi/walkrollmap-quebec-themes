"""Step 7: 2-page note in French (Markdown -> PDF), public label dataset, README results, site section.

Every number in the note is read here from code output (outputs/eval/, outputs/step6/,
data/labels/, data/processed/step2_stats.json, data/raw/MANIFEST.json). Nothing is typed by hand.

Writes:
  outputs/note/note_fr.md, note_fr.tex, note_fr.pdf, numbers.json
  data/labels/public_labels.csv        (IDs + gold labels + model labels, no text)
  README.md                            (block between the results markers only)
  site/steps/step7.json, step7_results.html, summary.html

Run:  python -m src.step7_note      (needs xelatex: MiKTeX or TeX Live)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "outputs" / "eval"
S6 = ROOT / "outputs" / "step6"
NOTE = ROOT / "outputs" / "note"
LABELS = ROOT / "data" / "labels"
STEPS = ROOT / "site" / "steps"

THEMES = ["vitesse_volume_auto", "traversees", "navigation_connectivite", "autres_usagers",
          "confort_personnel", "securite_personnelle", "qualite_trottoirs", "meteo"]
FLAGS = ["aide_mobilite", "entretien_hiver", "conflit_usagers_vulnerables"]
COLS = THEMES + FLAGS + ["theme_principal", "point_de_vue"]
LEAK = [3052, 3602]
METHODS = [("L0_menus", "L0 Menus de la plateforme"), ("L1_keywords", "L1 Mots-clés"),
           ("L2_tfidf_lr", "L2 TF-IDF + régression logistique"),
           ("L4_claude_agent", "L4 Claude, zéro-exemple"), ("L5_combined", "L5 L4 + drapeaux L1")]
REPO_URL = "https://github.com/lbadessi/walkrollmap-quebec-themes"

NB, NNB = "\u00a0", "\u202f"  # no-break space, narrow no-break space


# ---------- French number formatting ----------
def fint(x) -> str:
    return f"{int(round(x)):,}".replace(",", NNB)


def fdec(x, d=2) -> str:
    return f"{x:.{d}f}".replace(".", ",")


def fpct(x, d=0) -> str:
    return f"{fdec(x, d) if d else int(round(x))}{NB}%"


def ci(s: str) -> str:
    lo, hi = [float(v) for v in re.findall(r"[\d.]+", s)]
    return f"[{fdec(lo)}–{fdec(hi)}]"


# ---------- numbers ----------
def numbers() -> dict:
    st2 = json.loads((ROOT / "data" / "processed" / "step2_stats.json").read_text(encoding="utf-8"))
    man = json.loads((ROOT / "data" / "raw" / "MANIFEST.json").read_text(encoding="utf-8"))
    samp = json.loads((LABELS / "sampling.json").read_text(encoding="utf-8"))
    gold = pd.read_csv(LABELS / "gold.csv")
    test_ids = set(pd.read_csv(LABELS / "test_ids.csv").id)
    summ = pd.read_csv(EVAL / "summary.csv")
    per = pd.read_csv(EVAL / "per_label.csv")
    err = pd.read_csv(EVAL / "error_tags_L4.csv")
    drift = pd.read_csv(S6 / "drift_gold.csv").set_index("label")
    counts = pd.read_csv(S6 / "label_counts.csv").set_index("label")
    shares = pd.read_csv(S6 / "theme_shares.csv", index_col=0)
    pov = pd.read_csv(S6 / "viewpoint.csv").set_index("point_de_vue")
    city = pd.read_csv(S6 / "flags_by_city.csv").set_index("city")

    funnel = [n for _, n in st2["funnel"]]
    years = st2["year_counts"]
    n_all = st2["n_analysis"]
    t = summ[summ.subset == "test_noleak"].set_index("method")
    flag_pos = per[(per.method == "L4_claude_agent") & (per.subset == "test_noleak")
                   & per.label.isin(FLAGS)].positives
    dl = [drift.loc[x, "agreement"] for x in THEMES + FLAGS]
    q = "Modèle – Québec (province), piétons"
    mtl = city.loc["Montréal (île)"]

    N = {
        "download_date": man["downloaded_at_utc"][:10],
        "n_canada": funnel[0], "n_quebec": funnel[1], "n_dedup": funnel[2], "n_all": n_all,
        "n_fr": st2["lang_counts"]["fr"], "n_en": st2["lang_counts"]["en"],
        "year_min": min(years), "year_max": max(years),
        "n_2023": years["2023"], "pct_2023": 100 * years["2023"] / n_all,
        "seed": samp["seed"], "n_sample": samp["n_total"], "n_test_drawn": samp["n_test"],
        "n_per_flag": samp["n_per_flag"],
        "n_gold": len(gold), "n_gold_alone": int((gold.codeur == "Salmane").sum()),
        "n_gold_claude": int((gold.codeur != "Salmane").sum()),
        "n_test_labelled": int(gold.id.isin(test_ids).sum()),
        "n_test": int(t.loc["L4_claude_agent", "n"]),
        "codebook_versions": ", ".join(sorted(gold.version_livre_codes.astype(str).unique())),
        "flag_pos_min": int(flag_pos.min()), "flag_pos_max": int(flag_pos.max()),
        "n_err": len(err), "n_err_gold": int(err.causes.str.contains("gold_").sum()),
        "n_err_noyield": int(err.causes.str.contains("gold_noyield").sum()),
        "drift_min": 100 * min(dl), "drift_max": 100 * max(dl),
        "pov_pieton": pov.loc["pieton", "%"], "pov_cycliste": pov.loc["cycliste", "%"],
        "pov_conducteur": pov.loc["conducteur", "%"], "pov_indet": pov.loc["indetermine", "%"],
        "n_pieton": int(pov.loc["pieton", "reports"]),
        "mtl_reports": int(mtl.reports),
        "mtl_aide": int(mtl.aide_mobilite_model), "mtl_hiver": int(mtl.entretien_hiver_model),
        "mtl_conflit": int(mtl.conflit_usagers_vulnerables_model),
    }
    for th, k in [("traversees", "trav"), ("qualite_trottoirs", "trot"), ("vitesse_volume_auto", "auto")]:
        N[f"qc_model_{k}"] = shares.loc[th, q]
        N[f"qc_menus_{k}"] = shares.loc[th, "Menus – Québec (province)"]
        N[f"ca_paper_{k}"] = shares.loc[th, "Article – Canada"]
        N[f"mtl_model_{k}"] = shares.loc[th, "Modèle – Montréal, piétons"]
        N[f"mtl_paper_{k}"] = shares.loc[th, "Article – Montréal"]
    N["n_qc_model"] = int(shares.loc["n", q])
    N["n_mtl_model"] = int(shares.loc["n", "Modèle – Montréal, piétons"])
    for f in FLAGS:
        N[f"model_{f}"] = int(counts.loc[f, "model_any"])
        N[f"menus_{f}"] = int(counts.loc[f, "menus"])
    for m, _ in METHODS:
        for c in ["themes_macro_f1", "flags_macro_f1", "main_acc", "pov_acc"]:
            v = t.loc[m, c]
            N[f"{m}.{c}"] = None if pd.isna(v) else float(v)
            civ = t.loc[m, c.replace("_macro_f1", "").replace("_acc", "") + "_ci"]
            N[f"{m}.{c}_ci"] = None if pd.isna(civ) else civ
    return N


# ---------- note ----------
def table_md(N: dict) -> str:
    rows = ["| Méthode | Thèmes (macro-F1) | Drapeaux (macro-F1) | Thème principal | Point de vue |",
            "|---|---|---|---|---|"]
    for m, name in METHODS:
        cells = []
        for c in ["themes_macro_f1", "flags_macro_f1", "main_acc", "pov_acc"]:
            v = N[f"{m}.{c}"]
            cells.append("—" if v is None else f"{fdec(v)} {ci(N[f'{m}.{c}_ci'])}")
        rows.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def note_md(N: dict) -> str:
    L4 = "L4_claude_agent"
    f = lambda k: fdec(N[f"{L4}.{k}"])  # noqa: E731
    return f"""# Ce que racontent les signalements piétons au Québec : classification thématique validée des données OnMarcheOnRoule.org

*Salmane Lbadessi — projet pilote, {date.today().isoformat()}*

Code et étiquettes : https://github.com/lbadessi/walkrollmap-quebec-themes

Carte interactive : https://lbadessi.github.io/walkrollmap-quebec-themes/outputs/map.html

## Résumé

Ce pilote attribue au texte libre des {fint(N['n_all'])} signalements québécois d'OnMarcheOnRoule.org les 8 thèmes de Ferster et al. (2025) et 3 thèmes liés au doctorat : aide à la mobilité, entretien/hiver et conflits entre usagers vulnérables. Cinq méthodes sont comparées à {N['n_gold']} étiquettes manuelles. Sur le test verrouillé (n{NB}={NB}{N['n_test']}), Claude en zéro-exemple obtient la meilleure macro-F1 thématique ({f('themes_macro_f1')}, contre {fdec(N['L0_menus.themes_macro_f1'])} pour les menus). Appliqué à tout le Québec, il place les traversées en tête ({fpct(N['qc_model_trav'])} des signalements piétons, contre {fpct(N['ca_paper_trav'])} au Canada dans l'article) et repère {N['model_aide_mobilite']} signalements liés à une aide à la mobilité, contre {N['menus_aide_mobilite']} dans les menus. Ces résultats sont exploratoires : un seul codeur, un petit test et des signalants auto-sélectionnés.

## Contexte

Ferster et al. (2025) ont codé à la main 2{NNB}588 signalements canadiens de WalkRollMap.org en 8 thèmes, avec un thème principal par signalement, du point de vue du piéton. Le doctorat proposé à l'INRS (LAPS, dir. Marie-Soleil Cloutier) porte sur les données multilingues des plateformes collaboratives et sur les usagers vulnérables. Ce pilote pose deux questions. Un modèle peut-il attribuer ces thèmes au texte québécois, surtout francophone, aussi bien qu'un codeur humain ? Que montre-t-il que les menus déroulants et le codage à thème unique ne montrent pas ?

## Données

L'API ouverte (licence Apache 2.0) a été téléchargée le {N['download_date']}. Des {fint(N['n_canada'])} signalements canadiens, {fint(N['n_quebec'])} tombent dans une municipalité québécoise. Il en reste {fint(N['n_all'])} après le retrait des doublons et des textes inutilisables : {fint(N['n_fr'])} en français et {N['n_en']} en anglais, de {N['year_min']} à {N['year_max']}. L'année 2023 en compte {fint(N['n_2023'])} ({fpct(N['pct_2023'])}). Un échantillon de {N['n_sample']} signalements a été tiré avec une graine fixe, stratifié par type et par langue. Il contient {N['n_per_flag']} signalements par drapeau, repérés par mots-clés, et un test verrouillé de {N['n_test_drawn']} signalements. Salmane en a étiqueté {N['n_gold']} selon un livre de codes en français (versions {N['codebook_versions']}). {N['n_gold_claude']} d'entre eux ont été corrigés après une vérification des règles, avec des suggestions de Claude approuvées par Salmane. {N['n_test_labelled']} signalements du test sont étiquetés. Les 2 qui sont cités dans le livre de codes sont exclus, ce qui donne n{NB}={NB}{N['n_test']}.

## Méthode

Cinq méthodes sont comparées. L0 convertit les menus de la plateforme en thèmes. L1 applique des règles de mots-clés en français et en anglais. L2 est une régression logistique sur TF-IDF. L4 est Claude Opus 5.5 en zéro-exemple, avec le livre de codes comme consigne, exécuté par des agents Claude Code. L5 combine les thèmes de L4 et les drapeaux de L1. L'ajustement fin d'un transformeur a été abandonné faute d'étiquettes. Les mesures sont la macro-F1 des 8 thèmes et des 3 drapeaux (multi-étiquettes) et l'exactitude du thème principal et du point de vue, avec un intervalle de confiance bootstrap à 95{NB}%. L4 a ensuite été appliqué aux {fint(N['n_all'])} signalements. Sur les {N['n_gold']} signalements étiquetés, ses réponses concordent à {fpct(N['drift_min'])}–{fpct(N['drift_max'])} par étiquette avec celles de l'étape d'évaluation.

## Résultats

**Tableau 1.** Scores sur le test verrouillé (n{NB}={NB}{N['n_test']}), avec l'IC bootstrap à 95{NB}%.

{table_md(N)}

Claude est la meilleure méthode pour les thèmes ({f('themes_macro_f1')}) et pour le thème principal ({f('main_acc')}). Son intervalle chevauche toutefois celui des mots-clés. Les drapeaux n'ont que {N['flag_pos_min']} à {N['flag_pos_max']} cas positifs dans le test : leurs scores ne sont pas fiables. Parmi les {N['n_err']} signalements du test où Claude diffère de l'étiquette manuelle, {N['n_err_gold']} touchent une règle où l'étiquette s'écarte du livre de codes, le plus souvent un conducteur qui ne cède pas le passage ({N['n_err_noyield']} cas). Les scores de Claude sont donc plutôt prudents.

Pour l'ensemble du Québec (n{NB}={NB}{fint(N['n_qc_model'])} signalements piétons), le modèle donne {fpct(N['qc_model_trav'])} aux traversées, {fpct(N['qc_model_trot'])} à la qualité des trottoirs et {fpct(N['qc_model_auto'])} à la vitesse et au volume automobile. L'article donnait {fpct(N['ca_paper_trav'])}, {fpct(N['ca_paper_trot'])} et {fpct(N['ca_paper_auto'])} pour le Canada (figure 1). À Montréal, le modèle donne {fpct(N['mtl_model_trav'])}, {fpct(N['mtl_model_trot'])} et {fpct(N['mtl_model_auto'])}, contre {fpct(N['mtl_paper_trav'])}, {fpct(N['mtl_paper_trot'])} et {fpct(N['mtl_paper_auto'])} dans l'article. L'écart sur la vitesse vient en partie du livre de codes, qui range le refus de céder aux traversées. Pour les drapeaux, le modèle compte {N['model_aide_mobilite']} signalements liés à une aide à la mobilité, contre {N['menus_aide_mobilite']} dans les menus, et {N['model_entretien_hiver']} signalements d'entretien contre {N['menus_entretien_hiver']}. Il compte moins de conflits entre usagers vulnérables ({N['model_conflit_usagers_vulnerables']} contre {N['menus_conflit_usagers_vulnerables']}) ; selon le livre de codes, un conflit entre un vélo et une auto n'en est pas un. Les signalements sont écrits à {fpct(N['pov_pieton'])} du point de vue d'un piéton, à {fpct(N['pov_cycliste'])} de celui d'un cycliste et à {fpct(N['pov_conducteur'])} de celui d'un conducteur ; {fpct(N['pov_indet'])} restent indéterminés.

![Figure 1. Thème principal des signalements piétons : article (Ferster et al., 2025), menus de la plateforme et modèle.](../figures/step6_theme_shares.png){{width=88%}}

![Figure 2. Île de Montréal ({fint(N['mtl_reports'])} signalements) : aide à la mobilité ({N['mtl_aide']}), entretien/hiver ({N['mtl_hiver']}), conflits entre usagers vulnérables ({N['mtl_conflit']}).](../figures/step6_montreal_flags.png){{width=88%}}

## Limites

- Les signalants sont auto-sélectionnés et l'API ouverte ne donne aucune donnée démographique. La campagne de 2023 domine le corpus ({fpct(N['pct_2023'])}).
- Il n'y a qu'un seul codeur et l'accord intra-codeur n'a pas été mesuré. Le test est petit (n{NB}={NB}{N['n_test']}) et l'échantillon surreprésente les drapeaux.
- Claude a été exécuté par des agents, sans graine ni température 0 : une nouvelle exécution peut différer un peu. Il ne donne aucun score de confiance.
- La comparaison oppose le Québec au Canada entier, et nos données de 2021 à 2026 à un export de 2023.

## Pistes pour un doctorat

- Appliquer le même livre de codes aux signalements de BikeMaps.org pour couvrir les cyclistes et les quasi-collisions.
- Croiser les thèmes avec les collisions déclarées par la police (Données Québec), comme dans Larreynaga-Mejia et al. (2025).
- Suivre l'évolution des thèmes dans le temps, au-delà du pic de 2023.
- Valider le modèle sur les 2{NNB}588 étiquettes manuelles de l'article, si l'équipe accepte de les partager, et ajouter un second codeur pour mesurer l'accord.

**Références.** Ferster C., Laberee K., Nelson T., Winters M., Cloutier M.-S., Fuller D. (2025). Top pedestrian concerns in Canada mapped on WalkRollMap.org. *Canadian Geographer* 69(1), e70005. — Larreynaga-Mejia et al. (2025). Exploring pedestrian crashes in five cities in Québec. *Findings*. — Données : OnMarcheOnRoule.org / WalkRollMap.org (financement de l'Agence de la santé publique du Canada).
"""


# ---------- minimal Markdown -> LaTeX (only what note_md uses) ----------
def tex_esc(s: str) -> str:
    s = s.replace("\\", r"\textbackslash{}")
    for a, b in [("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_"), ("$", r"\$")]:
        s = s.replace(a, b)
    s = s.replace(NNB, r"\,").replace(NB, "~")
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
    s = re.sub(r"\*(.+?)\*", r"\\emph{\1}", s)
    return s


def md_to_tex(md: str) -> str:
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("# "):
            out.append(r"{\large\bfseries " + tex_esc(ln[2:]) + r"\par}\smallskip")
        elif ln.startswith("## "):
            out.append(r"\section*{" + tex_esc(ln[3:]) + "}")
        elif ln.startswith("!["):
            cap, path, w = re.match(r"!\[(.*)\]\((.*?)\)(?:\{width=(\d+)%\})?", ln).groups()
            w = int(w or 100) / 100
            out.append(rf"\begin{{center}}\includegraphics[width={w}\linewidth]{{{path}}}\\[-2pt]"
                       r"{\footnotesize " + tex_esc(cap) + r"}\end{center}\vspace{-6pt}")
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not set(lines[i]) <= set("|-"):
                    rows.append([tex_esc(c.strip()) for c in lines[i].strip("|").split("|")])
                i += 1
            body = [" & ".join(r) + r" \\" for r in rows]
            out.append(r"\begin{center}\footnotesize\begin{tabular}{lcccc}\toprule" + "\n" + body[0]
                       + r"\midrule" + "\n" + "\n".join(body[1:]) + r"\bottomrule\end{tabular}\end{center}"
                       r"\vspace{-4pt}")
            continue
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(r"\item " + tex_esc(lines[i][2:]))
                i += 1
            out.append(r"\begin{itemize}" + "\n".join(items) + r"\end{itemize}")
            continue
        else:
            out.append(tex_esc(ln))
        i += 1
    return "\n".join(out)


PREAMBLE = r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=1.6cm,top=1.4cm,bottom=1.5cm]{geometry}
\usepackage{fontspec}
\usepackage[french]{babel}
\frenchsetup{AutoSpacePunctuation=false}
\usepackage{graphicx,booktabs,enumitem}
\setlist{nosep,leftmargin=*}
\setlength{\parskip}{2pt}\setlength{\parindent}{0pt}
\usepackage{titlesec}
\titlespacing*{\section}{0pt}{5pt}{2pt}
\titleformat*{\section}{\normalsize\bfseries}
\pagestyle{plain}
\begin{document}
"""


def find_xelatex() -> str:
    exe = shutil.which("xelatex")
    if exe:
        return exe
    for base in [os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", "")]:
        p = Path(base) / ("Programs/MiKTeX" if "Local" in base else "MiKTeX") / "miktex/bin/x64/xelatex.exe"
        if p.exists():
            return str(p)
    raise SystemExit("xelatex not found: install MiKTeX or TeX Live")


def build_pdf(md: str) -> int:
    tex = NOTE / "note_fr.tex"
    tex.write_text(PREAMBLE + md_to_tex(md) + "\n\\end{document}\n", encoding="utf-8")
    r = subprocess.run([find_xelatex(), "-interaction=nonstopmode", "-halt-on-error", tex.name],
                       cwd=NOTE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = (NOTE / "note_fr.log").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Output written on note_fr\.pdf \((\d+) page", log)
    if r.returncode or not m:
        raise SystemExit("xelatex failed, see outputs/note/note_fr.log\n" + r.stdout[-2000:])
    for ext in ["aux", "log", "out"]:
        (NOTE / f"note_fr.{ext}").unlink(missing_ok=True)
    return int(m.group(1))


# ---------- public dataset ----------
def public_dataset() -> pd.DataFrame:
    gold = pd.read_csv(LABELS / "gold.csv")
    model = pd.read_csv(ROOT / "outputs" / "predictions" / "L4_claude_all.csv")
    test_ids = set(pd.read_csv(LABELS / "test_ids.csv").id)
    tdev = set(pd.read_csv(LABELS / "train_dev_ids.csv").id)
    df = model[["id"]].copy()
    df["ensemble"] = df.id.map(lambda i: "test" if i in test_ids else "train_dev" if i in tdev else "hors_echantillon")
    df["test_exclu_livre_codes"] = df.id.isin(LEAK).astype(int)
    g = gold[["id"] + COLS + ["codeur", "version_livre_codes"]].rename(
        columns={c: f"or_{c}" for c in COLS + ["codeur", "version_livre_codes"]})
    m = model[["id"] + COLS].rename(columns={c: f"modele_{c}" for c in COLS})
    df = df.merge(g, on="id", how="left").merge(m, on="id", how="left")
    for c in [f"or_{x}" for x in THEMES + FLAGS]:
        df[c] = df[c].astype("Int64")
    df = df.sort_values("id")
    assert len(df) == len(model) and df.id.is_unique
    df.to_csv(LABELS / "public_labels.csv", index=False, encoding="utf-8")
    return df


# ---------- README results block ----------
def readme_block(N: dict, lang: str) -> str:
    L4 = "L4_claude_agent"
    t = lambda k: N[f"{L4}.{k}"]  # noqa: E731
    head = f"<!-- results-{lang}:start (written by src/step7_note.py; do not edit by hand) -->"
    tail = f"<!-- results-{lang}:end -->"
    if lang == "fr":
        ci_fr = lambda s: ci(s).replace("–", " – ")  # noqa: E731
        body = f"""| Mesure | Valeur |
|---|---|
| Signalements québécois analysés | {fint(N['n_all'])} |
| Étiquettes manuelles (Salmane) | {N['n_gold']} (dont {N['n_gold_claude']} corrigées avec des suggestions de Claude approuvées) |
| Test verrouillé | n = {N['n_test']} |
| Macro-F1 des thèmes, Claude zéro-exemple (L4) | {fdec(t('themes_macro_f1'))} {ci_fr(t('themes_macro_f1_ci'))} |
| Macro-F1 des thèmes, menus (L0) / mots-clés (L1) | {fdec(N['L0_menus.themes_macro_f1'])} / {fdec(N['L1_keywords.themes_macro_f1'])} |
| Exactitude du thème principal / du point de vue (L4) | {fpct(100 * t('main_acc'))} / {fpct(100 * t('pov_acc'))} |
| Québec, piétons, thème principal (modèle) : traversées / trottoirs / vitesse et volume auto | {fpct(N['qc_model_trav'])} / {fpct(N['qc_model_trot'])} / {fpct(N['qc_model_auto'])} (article, Canada : {N['ca_paper_trav']:.0f} / {N['ca_paper_trot']:.0f} / {N['ca_paper_auto']:.0f}) |
| Aide à la mobilité / entretien-hiver / conflits entre usagers vulnérables, modèle contre menus | {N['model_aide_mobilite']} contre {N['menus_aide_mobilite']} / {N['model_entretien_hiver']} contre {N['menus_entretien_hiver']} / {N['model_conflit_usagers_vulnerables']} contre {N['menus_conflit_usagers_vulnerables']} |

Les drapeaux n'ont que {N['flag_pos_min']} à {N['flag_pos_max']} cas positifs dans le test : leurs scores sont exploratoires."""
    else:
        body = f"""| Measure | Value |
|---|---|
| Quebec reports analysed | {N['n_all']:,} |
| Gold labels (Salmane) | {N['n_gold']} ({N['n_gold_claude']} corrected with approved Claude suggestions) |
| Locked test set | n = {N['n_test']} |
| Themes macro-F1, Claude zero-shot (L4) | {t('themes_macro_f1'):.2f} {t('themes_macro_f1_ci')} |
| Themes macro-F1, platform menus (L0) / keywords (L1) | {N['L0_menus.themes_macro_f1']:.2f} / {N['L1_keywords.themes_macro_f1']:.2f} |
| Main theme accuracy / viewpoint accuracy (L4) | {t('main_acc'):.0%} / {t('pov_acc'):.0%} |
| Quebec, pedestrian, main theme (model): crossings / sidewalks / car speed-volume | {N['qc_model_trav']:.0f}% / {N['qc_model_trot']:.0f}% / {N['qc_model_auto']:.0f}% (paper, Canada: {N['ca_paper_trav']:.0f} / {N['ca_paper_trot']:.0f} / {N['ca_paper_auto']:.0f}) |
| Mobility aid / maintenance-winter / vulnerable-user conflicts, model vs menus | {N['model_aide_mobilite']} vs {N['menus_aide_mobilite']} / {N['model_entretien_hiver']} vs {N['menus_entretien_hiver']} / {N['model_conflit_usagers_vulnerables']} vs {N['menus_conflit_usagers_vulnerables']} |

Flags have only {N['flag_pos_min']}–{N['flag_pos_max']} positives in the test set: their scores are exploratory."""
    # plain spaces in the README (no narrow/no-break spaces, so GitHub renders cleanly)
    return "\n".join([head, body.replace(NNB, " ").replace(NB, " "), tail])


def update_readme(N: dict) -> None:
    p = ROOT / "README.md"
    txt = p.read_text(encoding="utf-8")
    for lang in ["fr", "en"]:
        pat = rf"<!-- results-{lang}:start.*?<!-- results-{lang}:end -->"
        if not re.search(pat, txt, flags=re.S):
            print(f"README has no results-{lang} markers; skipped")
        txt = re.sub(pat, lambda _: readme_block(N, lang), txt, flags=re.S)
    p.write_text(txt, encoding="utf-8")


# ---------- site ----------
def site(N: dict, pages: int, pub: pd.DataFrame) -> None:
    L4 = "L4_claude_agent"
    repo = (f"<a href='{REPO_URL}'>GitHub repo</a>" if REPO_URL
            else "GitHub repo (not published yet)")
    (STEPS / "summary.html").write_text(f"""<div style="background:#fff;border:1px solid #e3e6ea;border-left:4px solid #1f5f8b;border-radius:8px;padding:14px 20px;margin:16px 0">
<p style="margin:0 0 6px"><strong>Summary.</strong> On the locked test set (n={N['n_test']}), Claude zero-shot gives the best themes macro-F1
({N[f'{L4}.themes_macro_f1']:.2f}, 95% CI {N[f'{L4}.themes_macro_f1_ci']}), against {N['L0_menus.themes_macro_f1']:.2f} for the platform menus
and {N['L1_keywords.themes_macro_f1']:.2f} for keywords. Applied to all {N['n_all']:,} Quebec reports, it puts crossings first
({N['qc_model_trav']:.0f}% of pedestrian reports vs {N['ca_paper_trav']:.0f}% for Canada in Ferster et al. 2025) and finds
{N['model_aide_mobilite']} mobility-aid reports where the menus find {N['menus_aide_mobilite']}. Exploratory: one coder, a small test set, self-selected reporters.</p>
<p style="margin:0"><a href="../outputs/note/note_fr.pdf">Note (PDF, French, {pages} pages)</a> ·
<a href="../outputs/map.html">Interactive map</a> · <a href="../data/labels/public_labels.csv">Public labels (CSV)</a> · {repo}</p></div>""",
                                         encoding="utf-8")

    rows = "".join(f"<tr><td><code>{k}</code></td><td class=num>{v if not isinstance(v, float) else round(v, 3)}</td></tr>"
                   for k, v in N.items() if v is not None)
    counts = pub.ensemble.value_counts()
    (STEPS / "step7_results.html").write_text(
        f"<p>Note: <a href='../outputs/note/note_fr.pdf'>outputs/note/note_fr.pdf</a> ({pages} pages; "
        f"source <code>note_fr.md</code>). Public dataset: <code>data/labels/public_labels.csv</code>, "
        f"{len(pub):,} rows ({counts.get('test', 0)} test, {counts.get('train_dev', 0)} train/dev, "
        f"{counts.get('hors_echantillon', 0)} outside the sample), {pub.or_traversees.notna().sum()} with gold labels; "
        f"columns: id, set, codebook-leak flag, 13 gold columns, coder, codebook version, 13 model columns. No text.</p>"
        f"<h4>Every number used in the note</h4><p>Read by <code>src/step7_note.py</code> from code output "
        f"(also saved as <code>outputs/note/numbers.json</code>). Shares are in %, scores are 0–1.</p>"
        f"<table><tr><th>key</th><th class=num>value</th></tr>{rows}</table>", encoding="utf-8")

    step = {
        "id": 7, "title": "Write-up and repo", "status": "done", "updated": date.today().isoformat(),
        "what": "Writes the 2-page note in French, the public label dataset and the README results, and adds the "
                "summary at the top of this page. Every number in the note is read from code output by the script; "
                "none is typed by hand.",
        "data": ["<code>outputs/eval/</code> (step 5 scores and error tags), <code>outputs/step6/</code> (shares, flags, viewpoint, drift), "
                 "<code>data/labels/</code> (gold, sampling), <code>data/processed/step2_stats.json</code> (funnel, years, languages), "
                 "<code>data/raw/MANIFEST.json</code> (download date).",
                 "Figures: <code>outputs/figures/step6_theme_shares.png</code> and <code>step6_montreal_flags.png</code> (from step 6)."],
        "code": [{"file": "src/step7_note.py",
                  "explanation": "Collects the numbers, writes <code>note_fr.md</code> from a French template, converts it to LaTeX "
                                 "with a small converter and compiles it with xelatex (no pandoc on this machine). It stops if the PDF "
                                 "is longer than 2 pages. It also writes <code>public_labels.csv</code>, the README results block "
                                 "and this section. Run: <code>make step7</code>.", "snippet": ""}],
        "results_file": "step7_results.html",
        "decisions": [
            "<strong>Note format:</strong> Markdown source and xelatex PDF. Pandoc and WeasyPrint aren't installed; MiKTeX is.",
            "<strong>Public dataset:</strong> report IDs, the set (test, train/dev or outside the sample), gold labels for the 199 "
            "labelled reports with coder and codebook version, and Claude's labels for all reports. Descriptions, Claude's "
            "justifications and the menus aren't included; the open API gives the text back from the ID.",
            "<strong>Licence and author (Salmane, 2026-12-20):</strong> MIT for the code (<code>LICENSE</code>), CC BY 4.0 "
            "for the labels; the note is signed Salmane Lbadessi. Repo: <a href='https://github.com/lbadessi/walkrollmap-quebec-themes'>lbadessi/walkrollmap-quebec-themes</a>.",
        ],
        "next": ["Salmane: read the note, README, dataset and site, and correct anything before anything is made public.",
                 "Salmane: push the code to the repo once the review is done."],
    }
    (STEPS / "step7.json").write_text(json.dumps(step, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    NOTE.mkdir(parents=True, exist_ok=True)
    N = numbers()
    (NOTE / "numbers.json").write_text(json.dumps(N, ensure_ascii=False, indent=1), encoding="utf-8")
    md = note_md(N)
    (NOTE / "note_fr.md").write_text(md, encoding="utf-8")
    pages = build_pdf(md)
    if pages > 2:
        raise SystemExit(f"Note is {pages} pages (max 2): shorten note_md()")
    pub = public_dataset()
    update_readme(N)
    site(N, pages, pub)
    print(f"Note: {pages} pages. Public labels: {len(pub)} rows. README and site/steps/step7 written.")


if __name__ == "__main__":
    main()
