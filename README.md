# Ce que racontent les signalements piétons au Québec
*What pedestrian reports say in Quebec*

**FR** · Classification thématique validée des signalements OnMarcheOnRoule.org au Québec.<br>
**EN** · Validated theme classification of OnMarcheOnRoule.org reports in Quebec.

---

## Français

Note (2 pages, en français) : [`outputs/note/note_fr.pdf`](outputs/note/note_fr.pdf) · Carte interactive : [en ligne](https://lbadessi.github.io/walkrollmap-quebec-themes/outputs/map.html)

### Quoi
Le pilote attribue au texte libre des signalements québécois d'OnMarcheOnRoule.org / WalkRollMap.org
les 8 thèmes de Ferster et al. (2025, *Canadian Geographer* 69(1) e70005) et 3 drapeaux liés au doctorat :
aide à la mobilité, entretien/hiver et conflits entre usagers vulnérables. Il ajoute aussi un thème
principal et un point de vue (piéton, cycliste, conducteur, indéterminé). Cinq méthodes sont comparées
à des étiquettes manuelles sur un test verrouillé : menus de la plateforme, mots-clés, TF-IDF avec
régression logistique, Claude en zéro-exemple et une combinaison. La meilleure est ensuite appliquée à
tous les signalements, puis cartographiée.

### Pourquoi
Les menus déroulants de la plateforme ne permettent qu'un seul type par signalement, alors que le texte libre en
dit souvent plus. Ce pilote vérifie si un modèle peut lire ce texte, surtout francophone, de façon
fiable, et ce que cela change pour les questions du doctorat sur les usagers vulnérables.

### Reproduire
```bash
py -m venv .venv                                  # testé avec Python 3.14.1
.venv/Scripts/python -m pip install -r requirements.txt
make step1   # télécharge et fige les données de l'API (data/raw/, non versionné)
make step2   # nettoyage, filtre sur le Québec
make step3   # vérification du livre de codes
make step4   # échantillon ; outil d'étiquetage : make label (les étiquettes manuelles sont versionnées)
make step5   # méthodes de référence, évaluation (étiquettes L4 : voir plus bas)
make step6   # application à tous les signalements, types de rue, carte
make step7   # PDF de la note (xelatex requis), jeu de données public, bloc de résultats de ce README
```
Sous Windows sans `make`, lancez les lignes `python -m ...` du `Makefile`.

**Les étiquettes de Claude (L4) ne sont pas produites par `make`.** Elles ont été faites par des agents
Claude Code (Claude Opus 5.5, zéro-exemple, forfait Pro, sans API) à partir de lots sans étiquettes :
lancez `python -m src.step5_agent prep` (avec `--ids all --run all` pour l'étape 6), puis donnez à chaque
agent la consigne de `docs/agent_prompt_fr.md`. Les sorties utilisées sont dans `outputs/predictions/`.
Une nouvelle exécution peut différer un peu : il n'y a ni graine ni température 0. `src/step5_llm.py` est
le script équivalent par API ; il lit `ANTHROPIC_API_KEY` dans l'environnement, mais il n'a pas servi aux
résultats.

### Résultats
<!-- results-fr:start (written by src/step7_note.py; do not edit by hand) -->
| Mesure | Valeur |
|---|---|
| Signalements québécois analysés | 2 262 |
| Étiquettes manuelles (Salmane) | 199 (dont 29 corrigées avec des suggestions de Claude approuvées) |
| Test verrouillé | n = 72 |
| Macro-F1 des thèmes, Claude zéro-exemple (L4) | 0,50 [0,40 – 0,63] |
| Macro-F1 des thèmes, menus (L0) / mots-clés (L1) | 0,34 / 0,43 |
| Exactitude du thème principal / du point de vue (L4) | 61 % / 79 % |
| Québec, piétons, thème principal (modèle) : traversées / trottoirs / vitesse et volume auto | 59 % / 21 % / 11 % (article, Canada : 45 / 29 / 13) |
| Aide à la mobilité / entretien-hiver / conflits entre usagers vulnérables, modèle contre menus | 41 contre 5 / 99 contre 41 / 36 contre 77 |

Les drapeaux n'ont que 1 à 7 cas positifs dans le test : leurs scores sont exploratoires.
<!-- results-fr:end -->

### Données et crédits
Les descriptions brutes ne sont **pas** redistribuées : elles sont retéléchargées depuis l'API ouverte
(`https://onmarcheonroule.org/api/`, Apache 2.0). Le dépôt ne publie que les identifiants et les étiquettes
(`data/labels/public_labels.csv`). Merci à l'équipe OnMarcheOnRoule / WalkRollMap. La plateforme est
financée par l'Agence de la santé publique du Canada.

### `data/labels/public_labels.csv`
| colonne | sens |
|---|---|
| `id` | identifiant du signalement dans l'API OnMarcheOnRoule |
| `ensemble` | `test` (test verrouillé), `train_dev` ou `hors_echantillon` (non tiré) |
| `test_exclu_livre_codes` | 1 = signalement du test cité dans le livre de codes, exclu des scores principaux |
| `or_*` | étiquettes manuelles de l'auteur (199 signalements ; vides sinon) : 8 thèmes, 3 drapeaux (0/1), `theme_principal`, `point_de_vue`, `codeur`, `version_livre_codes` |
| `modele_*` | étiquettes de Claude (L4) pour tous les signalements, mêmes colonnes |

### Licence
Code : MIT (voir `LICENSE`). Étiquettes de `data/labels/` : CC BY 4.0. Les données sources restent sous
la licence Apache 2.0 de l'API OnMarcheOnRoule.

---

## English

Note (2 pages, in French): [`outputs/note/note_fr.pdf`](outputs/note/note_fr.pdf) · Interactive map: [online](https://lbadessi.github.io/walkrollmap-quebec-themes/outputs/map.html)

### What
Assigns the 8 themes of Ferster et al. (2025) plus 3 PhD-related flags (mobility aid users,
maintenance/winter, conflicts between vulnerable users), a main theme and a viewpoint to the free-text
descriptions of Quebec reports on OnMarcheOnRoule.org / WalkRollMap.org. Five methods are compared on a
locked, hand-labelled test set: platform menus, keywords, TF-IDF + logistic regression, Claude zero-shot,
and a combination. The best is applied to all Quebec reports and mapped.

### Why
The platform's drop-down menus allow one type per report, and the free text often says more. The pilot
tests whether a model can read that text, which is mostly in French, reliably, and what this changes for
the PhD's questions about vulnerable road users.

### Reproduce
```bash
py -m venv .venv                                  # tested with Python 3.14.1
.venv/Scripts/python -m pip install -r requirements.txt
make step1   # download and freeze the API data (data/raw/, not committed)
make step2   # clean, filter to Quebec
make step3   # codebook check
make step4   # sample; labelling tool: make label (gold labels are committed)
make step5   # baselines, evaluation (L4 labels: see below)
make step6   # apply to all reports, street types, map
make step7   # note PDF (needs xelatex), public dataset, this README's results blocks
```
On Windows without `make`, run the `python -m ...` lines from the `Makefile`.

**Claude labels (L4) are not produced by `make`.** They were made by Claude Code helper agents
(Claude Opus 5.5, zero-shot, Pro plan, no API) from label-free batches: run
`python -m src.step5_agent prep` (with `--ids all --run all` for step 6), then give each agent the
prompt in `docs/agent_prompt_fr.md`. The outputs used are in `outputs/predictions/`. A re-run can differ
slightly: there is no seed and no temperature 0. `src/step5_llm.py` is the equivalent API script; it reads
`ANTHROPIC_API_KEY` from the environment, but it wasn't used for the results.

### Results
<!-- results-en:start (written by src/step7_note.py; do not edit by hand) -->
| Measure | Value |
|---|---|
| Quebec reports analysed | 2,262 |
| Gold labels (Salmane) | 199 (29 corrected with approved Claude suggestions) |
| Locked test set | n = 72 |
| Themes macro-F1, Claude zero-shot (L4) | 0.50 [0.40, 0.63] |
| Themes macro-F1, platform menus (L0) / keywords (L1) | 0.34 / 0.43 |
| Main theme accuracy / viewpoint accuracy (L4) | 61% / 79% |
| Quebec, pedestrian, main theme (model): crossings / sidewalks / car speed-volume | 59% / 21% / 11% (paper, Canada: 45 / 29 / 13) |
| Mobility aid / maintenance-winter / vulnerable-user conflicts, model vs menus | 41 vs 5 / 99 vs 41 / 36 vs 77 |

Flags have only 1–7 positives in the test set: their scores are exploratory.
<!-- results-en:end -->

### Data and credits
Raw descriptions are **not** redistributed. They are re-downloaded from the open API
(`https://onmarcheonroule.org/api/`, Apache 2.0). Only report IDs and labels are published
(`data/labels/public_labels.csv`). Credits: the OnMarcheOnRoule / WalkRollMap team; the platform is
funded by the Public Health Agency of Canada.

### `data/labels/public_labels.csv`
| column | meaning |
|---|---|
| `id` | report ID in the OnMarcheOnRoule API |
| `ensemble` | `test` (locked test set), `train_dev`, or `hors_echantillon` (not sampled) |
| `test_exclu_livre_codes` | 1 = test report quoted in the codebook, excluded from the headline scores |
| `or_*` | gold labels by the author (199 reports; empty otherwise): 8 themes, 3 flags (0/1), `theme_principal`, `point_de_vue`, `codeur`, `version_livre_codes` |
| `modele_*` | Claude (L4) labels for all reports, same columns |

### Licence
Code: MIT (see `LICENSE`). Labels in `data/labels/`: CC BY 4.0. The source data stay under the
OnMarcheOnRoule API's Apache 2.0 licence.
