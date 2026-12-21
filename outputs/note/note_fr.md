# Ce que racontent les signalements piétons au Québec : classification thématique validée des données OnMarcheOnRoule.org

*Salmane Lbadessi — projet pilote, 2026-12-21*

Code et étiquettes : https://github.com/lbadessi/walkrollmap-quebec-themes

Carte interactive : https://lbadessi.github.io/walkrollmap-quebec-themes/outputs/map.html

## Résumé

Ce pilote attribue au texte libre des 2 262 signalements québécois d'OnMarcheOnRoule.org les 8 thèmes de Ferster et al. (2025) et 3 thèmes liés au doctorat : aide à la mobilité, entretien/hiver et conflits entre usagers vulnérables. Cinq méthodes sont comparées à 199 étiquettes manuelles. Sur le test verrouillé (n = 72), Claude en zéro-exemple obtient la meilleure macro-F1 thématique (0,50, contre 0,34 pour les menus). Appliqué à tout le Québec, il place les traversées en tête (59 % des signalements piétons, contre 45 % au Canada dans l'article) et repère 41 signalements liés à une aide à la mobilité, contre 5 dans les menus. Ces résultats sont exploratoires : un seul codeur, un petit test et des signalants auto-sélectionnés.

## Contexte

Ferster et al. (2025) ont codé à la main 2 588 signalements canadiens de WalkRollMap.org en 8 thèmes, avec un thème principal par signalement, du point de vue du piéton. Le doctorat proposé à l'INRS (LAPS, dir. Marie-Soleil Cloutier) porte sur les données multilingues des plateformes collaboratives et sur les usagers vulnérables. Ce pilote pose deux questions. Un modèle peut-il attribuer ces thèmes au texte québécois, surtout francophone, aussi bien qu'un codeur humain ? Que montre-t-il que les menus déroulants et le codage à thème unique ne montrent pas ?

## Données

L'API ouverte (licence Apache 2.0) a été téléchargée le 2026-12-16. Des 4 151 signalements canadiens, 2 283 tombent dans une municipalité québécoise. Il en reste 2 262 après le retrait des doublons et des textes inutilisables : 2 198 en français et 64 en anglais, de 2021 à 2026. L'année 2023 en compte 1 287 (57 %). Un échantillon de 300 signalements a été tiré avec une graine fixe, stratifié par type et par langue. Il contient 40 signalements par drapeau, repérés par mots-clés, et un test verrouillé de 100 signalements. Salmane en a étiqueté 199 selon un livre de codes en français (versions 1.0, 1.1). 29 d'entre eux ont été corrigés après une vérification des règles, avec des suggestions de Claude approuvées par Salmane. 74 signalements du test sont étiquetés. Les 2 qui sont cités dans le livre de codes sont exclus, ce qui donne n = 72.

## Méthode

Cinq méthodes sont comparées. L0 convertit les menus de la plateforme en thèmes. L1 applique des règles de mots-clés en français et en anglais. L2 est une régression logistique sur TF-IDF. L4 est Claude Opus 5.5 en zéro-exemple, avec le livre de codes comme consigne, exécuté par des agents Claude Code. L5 combine les thèmes de L4 et les drapeaux de L1. L'ajustement fin d'un transformeur a été abandonné faute d'étiquettes. Les mesures sont la macro-F1 des 8 thèmes et des 3 drapeaux (multi-étiquettes) et l'exactitude du thème principal et du point de vue, avec un intervalle de confiance bootstrap à 95 %. L4 a ensuite été appliqué aux 2 262 signalements. Sur les 199 signalements étiquetés, ses réponses concordent à 95 %–100 % par étiquette avec celles de l'étape d'évaluation.

## Résultats

**Tableau 1.** Scores sur le test verrouillé (n = 72), avec l'IC bootstrap à 95 %.

| Méthode | Thèmes (macro-F1) | Drapeaux (macro-F1) | Thème principal | Point de vue |
|---|---|---|---|---|
| L0 Menus de la plateforme | 0,34 [0,25–0,48] | 0,11 [0,00–0,33] | 0,49 [0,38–0,61] | — |
| L1 Mots-clés | 0,43 [0,35–0,55] | 0,50 [0,33–1,00] | 0,56 [0,43–0,67] | 0,82 [0,72–0,90] |
| L2 TF-IDF + régression logistique | 0,24 [0,20–0,34] | 0,08 [0,00–0,33] | 0,47 [0,35–0,58] | 0,79 [0,69–0,88] |
| L4 Claude, zéro-exemple | 0,50 [0,40–0,63] | 0,72 [0,50–1,00] | 0,61 [0,49–0,72] | 0,79 [0,69–0,89] |
| L5 L4 + drapeaux L1 | 0,50 [0,40–0,63] | 0,50 [0,33–1,00] | 0,61 [0,49–0,72] | 0,79 [0,69–0,89] |

Claude est la meilleure méthode pour les thèmes (0,50) et pour le thème principal (0,61). Son intervalle chevauche toutefois celui des mots-clés. Les drapeaux n'ont que 1 à 7 cas positifs dans le test : leurs scores ne sont pas fiables. Parmi les 55 signalements du test où Claude diffère de l'étiquette manuelle, 34 touchent une règle où l'étiquette s'écarte du livre de codes, le plus souvent un conducteur qui ne cède pas le passage (12 cas). Les scores de Claude sont donc plutôt prudents.

Pour l'ensemble du Québec (n = 1 693 signalements piétons), le modèle donne 59 % aux traversées, 21 % à la qualité des trottoirs et 11 % à la vitesse et au volume automobile. L'article donnait 45 %, 29 % et 13 % pour le Canada (figure 1). À Montréal, le modèle donne 77 %, 9 % et 9 %, contre 63 %, 9 % et 22 % dans l'article. L'écart sur la vitesse vient en partie du livre de codes, qui range le refus de céder aux traversées. Pour les drapeaux, le modèle compte 41 signalements liés à une aide à la mobilité, contre 5 dans les menus, et 99 signalements d'entretien contre 41. Il compte moins de conflits entre usagers vulnérables (36 contre 77) ; selon le livre de codes, un conflit entre un vélo et une auto n'en est pas un. Les signalements sont écrits à 75 % du point de vue d'un piéton, à 9 % de celui d'un cycliste et à 3 % de celui d'un conducteur ; 13 % restent indéterminés.

![Figure 1. Thème principal des signalements piétons : article (Ferster et al., 2025), menus de la plateforme et modèle.](../figures/step6_theme_shares.png){width=88%}

![Figure 2. Île de Montréal (756 signalements) : aide à la mobilité (21), entretien/hiver (19), conflits entre usagers vulnérables (12).](../figures/step6_montreal_flags.png){width=88%}

## Limites

- Les signalants sont auto-sélectionnés et l'API ouverte ne donne aucune donnée démographique. La campagne de 2023 domine le corpus (57 %).
- Il n'y a qu'un seul codeur et l'accord intra-codeur n'a pas été mesuré. Le test est petit (n = 72) et l'échantillon surreprésente les drapeaux.
- Claude a été exécuté par des agents, sans graine ni température 0 : une nouvelle exécution peut différer un peu. Il ne donne aucun score de confiance.
- La comparaison oppose le Québec au Canada entier, et nos données de 2021 à 2026 à un export de 2023.

## Pistes pour un doctorat

- Appliquer le même livre de codes aux signalements de BikeMaps.org pour couvrir les cyclistes et les quasi-collisions.
- Croiser les thèmes avec les collisions déclarées par la police (Données Québec), comme dans Larreynaga-Mejia et al. (2025).
- Suivre l'évolution des thèmes dans le temps, au-delà du pic de 2023.
- Valider le modèle sur les 2 588 étiquettes manuelles de l'article, si l'équipe accepte de les partager, et ajouter un second codeur pour mesurer l'accord.

**Références.** Ferster C., Laberee K., Nelson T., Winters M., Cloutier M.-S., Fuller D. (2025). Top pedestrian concerns in Canada mapped on WalkRollMap.org. *Canadian Geographer* 69(1), e70005. — Larreynaga-Mejia et al. (2025). Exploring pedestrian crashes in five cities in Québec. *Findings*. — Données : OnMarcheOnRoule.org / WalkRollMap.org (financement de l'Agence de la santé publique du Canada).
