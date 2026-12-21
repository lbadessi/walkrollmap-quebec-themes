# Livre de codes : signalements OnMarcheOnRoule au Québec

**Version :** 1.1 (2026-12-20). Historique : 1.0 (2026-12-17), révisée et approuvée par Salmane ; 1.1 (2026-12-20), la neige et la glace sortent de `entretien_hiver` (§4.2). Toute modification ultérieure doit être datée ici, car l'étiquetage de l'étape 4 suit cette version.
**Données :** `data/processed/quebec_reports.csv`, lignes `in_analysis == True` (2 262 signalements après le retrait de l'entrée de test #1591, téléchargés le 2026-12-16).
**Source des thèmes :** Ferster et al. (2025), *Canadian Geographer* 69(1) e70005, tableau 1 (thèmes définis par l'intervention d'infrastructure la plus pertinente).

Les exemples citent l'identifiant du signalement (`#id`) et seulement quelques mots entre « ». Les descriptions complètes ne sont pas reproduites ici. Un script (`src/step3_codebook_check.py`) vérifie que chaque identifiant existe et que chaque citation se trouve bien dans sa description.

---

## 1. Ce qu'on code pour chaque signalement

| Champ | Type | Valeurs |
| --- | --- | --- |
| 8 thèmes | multi-étiquettes (0/1 chacun) | `vitesse_volume_auto`, `traversees`, `navigation_connectivite`, `autres_usagers`, `confort_personnel`, `securite_personnelle`, `qualite_trottoirs`, `meteo` |
| 3 indicateurs | multi-étiquettes (0/1 chacun) | `aide_mobilite`, `entretien_hiver`, `conflit_usagers_vulnerables` |
| `theme_principal` | une seule valeur | un des 8 thèmes, ou `aucun` |
| `point_de_vue` | une seule valeur | `pieton`, `cycliste`, `conducteur`, `indetermine` |

## 2. Règles générales

1. **Lire d'abord la description, puis les menus.** Les menus de la plateforme (type et sous-type) sont un indice, pas une réponse. Quand la description contredit le menu, la description l'emporte (voir les contre-exemples ci-dessous, plusieurs viennent de menus mal choisis).
2. **Un thème est coché s'il est un problème exprimé dans le texte**, pas s'il est seulement mentionné en passant comme contexte (« près d'une école », « il y a un arrêt d'autobus »).
3. **Multi-étiquettes :** cocher tous les thèmes exprimés. Ferster et al. ne gardaient qu'un thème par signalement ; ici on garde tout, puis on choisit un `theme_principal` pour comparer avec l'article.
4. **Les 3 indicateurs sont indépendants des thèmes.** Ils s'ajoutent aux thèmes, ils ne les remplacent pas.
5. **On code tous les points de vue.** Contrairement à l'article, les signalements écrits par des cyclistes ou des conducteurs ne sont pas retirés : on code leurs thèmes et on remplit `point_de_vue`. On pourra ensuite filtrer comme l'article.
6. **Textes en anglais :** mêmes règles (3 % du corpus).
7. **Doute :** si on hésite entre deux thèmes, cocher les deux et l'écrire dans le commentaire.

---

## 3. Les 8 thèmes (Ferster et al. 2025, tableau 1)

Pour chaque thème, l'intervention du tableau 1 est citée en anglais telle quelle, puis traduite.

### 3.1 `vitesse_volume_auto` : volume et vitesse des voitures

- **Tableau 1 :** *Volume and speed of cars that make pedestrians uncomfortable* — *Traffic calming or diversion; road space reallocation; build pedestrian-scaled retail and commercial spaces.*
- **Définition :** la vitesse ou le nombre de véhicules motorisés rend la marche inconfortable ou dangereuse le long de la rue, hors d'un problème propre à une traversée. Solution : apaisement de la circulation, détournement du trafic, partage de la chaussée.
- **Inclure :**
  - excès de vitesse, rue « autoroute », camions, trafic de transit ;
  - véhicules qui frôlent les piétons le long du trottoir ou de l'accotement ;
  - **demandes de panneau d'arrêt** (décision de Salmane, 2026-12-17 : un arrêt contrôle les voitures et sert d'apaisement), sauf si le texte ne parle que d'une traversée (voir Exclure) ;
  - demandes de dos d'âne, de réduction de vitesse.
- **Exclure :**
  - un conflit au moment de traverser (virage, refus de priorité, feu) → `traversees` ;
  - un trottoir manquant sur une rue passante → `qualite_trottoirs` (cocher aussi `vitesse_volume_auto` si la vitesse est exprimée) ;
  - une demande d'arrêt dont le texte ne parle **que** d'une traversée (aucune vitesse ni volume) → `traversees` (décision de Salmane, 2026-12-17). Exemple : #2861 — « ni stop, et ne respectent pas la priorité piétons ».
- **Exemples :**
  - #3168 — « les voitures roulent vite et se doublent parfois »
  - #2068 — « Beaucoup trop de véhicules, incluant des véhicules lourds »
  - Demande d'arrêt : #2879 — « la seule rue à ne pas avoir de panneau arrêt »
- **Contre-exemple :** #3350 — « Les automobilistes ne cèdent pas le passage aux piétons » → `traversees` (le problème est la priorité au moment de traverser).

### 3.2 `traversees` : problèmes aux traversées

- **Tableau 1 :** *Issues at crossings* — *Increase pedestrian signal crossing time, signal phase separation; build or improve crosswalks, tunnels, or bridges; improve intersection sight lines.*
- **Définition :** traverser la rue est difficile ou dangereux : temps de feu, attente, virages, refus de priorité, absence ou mauvais état de passage piéton, visibilité à l'intersection.
- **Inclure :**
  - conflits avec les véhicules qui tournent (gauche, droite, virage à droite au feu rouge) ;
  - conducteurs qui ne cèdent pas, feux brûlés pendant la traversée ;
  - passage piéton, feu piéton, signal sonore, îlot, tunnel ou passerelle manquant ou à améliorer ;
  - marquage effacé (cocher aussi `entretien_hiver`) ;
  - visibilité bloquée à une intersection (haie, véhicule stationné), comme dans l'article (Discussion).
- **Exclure :**
  - vitesse le long de la rue sans mention de traversée → `vitesse_volume_auto` ;
  - neige accumulée sur la traversée : `meteo` (cocher aussi `traversees` seulement si le texte parle de la traversée elle-même comme problème).
- **Exemples :**
  - #4270 — « Je traversais avec l'indication piéton activé »
  - #3231 — « L'intersection est très large »
- **Contre-exemple :** #4138 — « frôlé le trottoir où je marchais » → `vitesse_volume_auto` (véhicule rapide le long du trottoir, pas de traversée).

### 3.3 `navigation_connectivite` : orientation et connectivité

- **Tableau 1 :** *Navigation challenges and lack of connectivity* — *Add signs and directions; build connecting paths.*
- **Définition :** il manque un lien piéton (raccourci, sentier, accès à un arrêt ou à un pont) ou une signalisation pour s'orienter, ce qui allonge ou empêche le trajet.
- **Inclure :** détours imposés, barrières qui coupent un trajet, accès à un arrêt de transport collectif, panneaux d'orientation.
- **Exclure :**
  - absence de passage piéton ou de feu (même si le menu dit « wayfinding signs ») → `traversees` ;
  - absence de trottoir le long d'une rue → `qualite_trottoirs` ;
  - piste cyclable discontinue sans enjeu piéton : cocher `navigation_connectivite` et `point_de_vue = cycliste`.
- **Exemples :**
  - #1644 — « Manque une connexion évidente »
  - #1878 — « ouvrir le pont Arnaud »
- **Contre-exemple :** #2826 — « Il n'y a pas de lumière piéton, ni de passe piéton » → `traversees` (menu « wayfinding signs » mal choisi).

### 3.4 `autres_usagers` : autres usagers

- **Tableau 1 :** *Other users* — *Fencing at dog parks; mode separation on multi-use paths.*
- **Définition :** le problème vient d'autres usagers non motorisés ou d'animaux : cyclistes, trottinettes, chiens, sur un trottoir ou un sentier partagé.
- **Inclure :** cyclistes rapides sur un sentier, vélos sur le trottoir, chiens en liberté, sentier partagé trop étroit.
- **Exclure :**
  - conflit avec des voitures, même si le menu dit « other users – bicycle » → thème selon le cas, et `point_de_vue = cycliste` si c'est un cycliste qui écrit ;
  - quadriporteurs et fauteuils électriques comme « autres usagers » : coder ici seulement si l'aide à la mobilité gêne le piéton qui écrit.
- **Exemples :**
  - #4132 — « Chiens en liberté »
  - #3253 — « Les cyclistes qui arrivent de la rue Atawa vont très vite »
- **Contre-exemple :** #4113 — « Beaucoup d'automobilistes empiètent sur le sas vélo » → pas `autres_usagers` (le conflit est avec les voitures) ; `point_de_vue = cycliste`.

### 3.5 `confort_personnel` : confort personnel

- **Tableau 1 :** *Personal comfort* — *Shade trees, benches, and water fountains.*
- **Définition :** il manque un équipement qui rend la marche agréable ou possible pour longtemps : banc, ombre, arbres, fontaine, toilettes.
- **Inclure :** bancs (aussi aux arrêts d'autobus), arbres et ombre, fontaines, toilettes publiques.
- **Exclure :** le mot « inconfortable » quand la cause est la circulation → `vitesse_volume_auto` ; éclairage → `securite_personnelle` ou `traversees`.
- **Exemples :**
  - #3059 — « Ça prendrait un banc »
  - #1994 — « Manque d’arbres le long du trottoir »
- **Contre-exemple :** #4361 — « C'est très inconfortable d'y marcher » → `vitesse_volume_auto` (la cause est la vitesse des voitures).

### 3.6 `securite_personnelle` : sécurité personnelle

- **Tableau 1 :** *Personal safety* — *Improve lighting; increase visibility; increase foot traffic.*
- **Définition :** sentiment d'insécurité **non lié à la circulation** (l'article parle de *non-traffic personal safety*) : peur d'autres personnes, lieux isolés ou sombres, harcèlement.
- **Inclure :** harcèlement, attroupements, personnes agressives, endroit isolé, éclairage insuffisant qui fait peur.
- **Exclure :** manque d'éclairage dont le risque décrit est d'être heurté par un véhicule → `traversees` (à une intersection) ou `vitesse_volume_auto` (le long de la rue).
- **Exemples :**
  - #4521 — « Personnes intoxiquées qui appréhendent les gens de façon agressive »
  - #2814 — « cela crée un sentiment d'insécurité »
- **Contre-exemple :** #3929 — « Le manque de lumière rend l'intersection dangereuse en soirée » → `traversees` (le danger décrit est la circulation à l'intersection). Règle (décision de Salmane, 2026-12-17) : `securite_personnelle` seulement si la peur vient des personnes ou de l'isolement ; si le risque décrit est d'être heurté, `traversees` ou `vitesse_volume_auto` ; si le texte exprime les deux peurs, cocher les deux.

### 3.7 `qualite_trottoirs` : qualité des trottoirs et sentiers

- **Tableau 1 :** *Sidewalk and path quality* — *Build, maintain, or improve sidewalks and paths; clear obstructions; improve surface.*
- **Définition :** le trottoir ou le sentier manque, est trop étroit, encombré, en pente ou en mauvais état.
- **Inclure :**
  - trottoir absent (« marcher dans la rue »), trop étroit, pente d'entrée charretière ;
  - obstacles : poteaux, bacs, véhicules stationnés, vélos ou trottinettes garés ;
  - **végétation qui rétrécit le trottoir** (haies, branches), comme dans l'article ;
  - surface abîmée (cocher aussi `entretien_hiver`) ;
  - bateau pavé (descente de trottoir) manquant (cocher aussi `aide_mobilite` si une aide est nommée).
- **Exclure :**
  - végétation qui bloque la **vue** à une intersection → `traversees` ;
  - neige ou glace sur le trottoir → `meteo`.
- **Exemples :**
  - #4438 — « Une haie couvre la moitié du trottoir »
  - #2682 — « bloque le passage des piétons »
  - #345 — « Manque de trottoir sur St-Charles »
- **Contre-exemple :** #2270 — « une haie de cèdre qui bloque la vue des piétons et automobilistes » → `traversees` (menu « vegetation that narrows pathway », mais le problème est la visibilité pour traverser).

### 3.8 `meteo` : météo

- **Tableau 1 :** *Weather related* — *Snow and ice clearing; street cleaning for fallen leaves; managing flooding.*
- **Définition :** le problème est lié à la neige, à la glace, aux feuilles ou à l'eau (flaques, inondation, éclaboussures).
- **Inclure :** déneigement, déglaçage, neige poussée sur le trottoir ou la traversée, flaques, sentier inondé au printemps.
- **Exclure :** végétation vivante (haies, arbres) même si le menu dit « leaves » → `qualite_trottoirs` ou `traversees`.
- **Exemples :**
  - #1865 — « prennent plusieurs jours à être déneigés »
  - #3352 — « le trottoir est inondé »
- **Contre-exemple :** #4815 — « La végétation bloqué la vue » → `traversees` (menu « leaves », mais c'est la visibilité à l'intersection).

---

## 4. Les 3 indicateurs (ajoutés pour le doctorat)

### 4.1 `aide_mobilite` : personne utilisant une aide à la mobilité

- **Définition :** le texte concerne une personne qui utilise une aide à la mobilité, ou une déficience visuelle : fauteuil roulant, déambulateur (marchette), quadriporteur, triporteur, canne ou canne blanche, **poussette**, malvoyance.
- **Poussettes :** comptées ici, comme le prévoit le cahier des charges (même obstacle : bordures, surfaces, largeur). Elles sont la mention la plus fréquente. Pour pouvoir les séparer plus tard, écrire « poussette » dans le commentaire quand c'est la seule aide mentionnée.
- **Inclure :**
  - une aide est nommée et liée au problème (« impraticable en fauteuil roulant ») ;
  - un obstacle qui ne touche que les roues ou la vue est décrit pour ces usagers (bateau pavé, signal sonore) ;
  - la personne qui écrit ou une personne présente utilise une aide.
- **Exclure :**
  - « personnes à mobilité réduite » cité seulement dans une liste de personnes à risque, sans obstacle propre aux aides (décision de Salmane, 2026-12-17) ;
  - un usage hypothétique sans lien avec le problème.
- **Exemples :**
  - #3404 — « impraticable en fauteuil roulant »
  - #2164 — « difficile de monter sur le trottoir en quadriporteur »
  - Poussette : #4370 — « passages difficiles pour poucettes et fauteuils roulants »
- **Contre-exemple :** #4319 — « Dangereux pour les enfants et les personnes à mobilité réduite » → 0 (mention générale ; le problème est la vitesse).

### 4.2 `entretien_hiver` : entretien et réparations (sans la neige)

*Version 1.1 (décision de Salmane, 2026-12-20) : la neige et la glace ne font plus partie de cet indicateur ; elles relèvent du seul thème `meteo`. Le code `entretien_hiver` est conservé pour ne pas casser les fichiers, mais il signifie désormais « entretien et réparations ».*

- **Définition :** le problème vient d'un **défaut d'entretien ou de réparation** de l'infrastructure : nids-de-poule, fissures, surface soulevée ou abîmée, gravier laissé sur le trottoir ou le sentier, marquage effacé, équipement en panne, chantiers et détours de travaux.
- **Inclure :** trottoir fissuré ou soulevé, nids-de-poule, gravier, travaux sans détour sûr, marquage effacé, lampadaire en panne (décision de Salmane, 2026-12-17).
- **Exclure :**
  - **neige et glace**, y compris le déneigement absent ou mal fait et la neige poussée par les déneigeuses → `meteo` seulement (décision de Salmane, 2026-12-20) ;
  - **taille de la végétation** (haies, branches) : non incluse (décision 2026-12-17 ; reste dans `qualite_trottoirs`) ;
  - inondation par mauvais drainage sans mention d'entretien : `meteo` seul ;
  - absence d'une infrastructure (trottoir jamais construit) : ce n'est pas de l'entretien.
- **Exemples :**
  - #1605 — « Grosses fissures/trous sur le trottoir »
  - #3602 — « Plusieurs nids de poule sur la chaussée »
- **Contre-exemples :**
  - #3232 — « la neige poussée par les déneigeuses » → 0, `meteo` seulement (neige, version 1.1).
  - #4438 — « Une haie couvre la moitié du trottoir » → 0 (végétation, exclue par décision).

### 4.3 `conflit_usagers_vulnerables` : conflit entre usagers vulnérables

- **Définition :** conflit (collision, quasi-collision, gêne) entre deux types d'usagers non motorisés : piéton et cycliste, trottinette, vélo électrique, planche, quadriporteur.
- **Inclure :** vélos rapides sur un sentier partagé, vélos sur le trottoir, piéton heurté par un cycliste, partage d'un espace trop étroit.
- **Exclure :**
  - chiens (`autres_usagers` sans cet indicateur) ;
  - tout conflit avec un véhicule motorisé, même si la victime est cycliste.
- **Exemples :**
  - #3253 — « presque collisions avec les piétons »
  - #3052 — « partagent le minuscule trottoire avec les pietons »
- **Contre-exemple :** #2715 — « véhicules lourds stationné sur la piste cyclable » → 0 (conflit entre véhicules et cyclistes).

---

## 5. `theme_principal`

- **Règle de l'article :** le thème de l'intervention **la plus pertinente** pour régler le problème décrit (« the most applicable intervention »).
- Doit être un des thèmes cochés. Si aucun des 8 thèmes ne s'applique, `aucun` (l'article n'a eu que 2 cas sur 2 588).
- En cas d'égalité : le problème que la personne demande de régler (la demande explicite), sinon le premier problème décrit.
- **Exemples :**
  - #2557 — « il n'y a pas de trottoir du côté de cette rue » puis « Ni de traverse piétonnière » → thèmes `qualite_trottoirs` + `traversees` ; principal `qualite_trottoirs` (premier problème, au cœur du texte).
  - #2220 — « Aucun déneigement des trottoirs » → `meteo` seul (version 1.1 : la neige n'entre plus dans `entretien_hiver`).

## 6. `point_de_vue`

L'article a retiré les signalements écrits du point de vue d'un cycliste ou d'un conducteur. On les garde et on les marque.

| Valeur | Quand | Exemple |
| --- | --- | --- |
| `pieton` | la personne marche, ou le problème décrit touche les piétons (y compris en fauteuil, avec poussette) | #2618 — « Je marchais vers le restaurant » |
| `cycliste` | la personne roule à vélo, ou le problème ne concerne que les cyclistes | #3366 — « Je roulais sur la piste cyclable » |
| `conducteur` | la personne conduit et décrit le problème depuis son véhicule | #4867 — « Un vélo a passé proche d'accrocher ma voiture » |
| `indetermine` | rien dans le texte ne dit qui se déplace | #1600 — « Il y fait très sombre » |

- **« Piétons et cyclistes »** dans le même texte : `pieton`, car l'enjeu piéton est présent.
- **Planchistes et trottinettes** (usagers sur roues non piétons) : `cycliste`, avec « planche » ou « trottinette » en commentaire. Les personnes en fauteuil, quadriporteur ou avec une poussette restent `pieton` (décision de Salmane, 2026-12-17).
- **« Véhicule par derrière » :** souvent un cycliste (8 textes sur 20 mentionnent un vélo). Exemple : #2928 — « Je roulais sur Fleury » → `cycliste`.

---

## 7. Cas difficiles tranchés

| Cas | Règle | Source de la décision |
| --- | --- | --- |
| Demande de panneau d'arrêt | `vitesse_volume_auto` par défaut ; `traversees` si le texte ne parle que d'une traversée | Salmane, 2026-12-17 |
| « Personnes à mobilité réduite » sans aide nommée | `aide_mobilite` = 0 | Salmane, 2026-12-17 |
| Lampadaire en panne | `entretien_hiver` = 1 | Salmane, 2026-12-17 |
| Neige et glace (déneigement, glace, neige poussée) | `meteo` seulement, plus `entretien_hiver` | Salmane, 2026-12-20 (version 1.1) |
| Planchistes, trottinettes | `point_de_vue = cycliste` + commentaire | Salmane, 2026-12-17 |
| Éclairage | `securite_personnelle` seulement pour la peur des personnes ou de l'isolement | Salmane, 2026-12-17 |
| #1591 (« Essais de rapport ») | retiré du corpus (entrée de test) | Salmane, 2026-12-17 |
| Récits de cyclistes (« véhicule par derrière », incidents) | thèmes codés normalement + `point_de_vue = cycliste` | ébauche, approuvée le 2026-12-17 |
| Poussette | compte comme `aide_mobilite` | cahier des charges ; approuvé le 2026-12-17 |
| Taille de la végétation | `qualite_trottoirs`, pas `entretien_hiver` | approuvé le 2026-12-17 |
| Végétation qui bloque la vue à une intersection | `traversees` | article, Discussion |
| Toutes les autres règles des §2 à §6 (texte prioritaire sur le menu, mentions de contexte non codées, départage du `theme_principal`, « piétons et cyclistes » → `pieton`, neige sur la traversée → `meteo`, piste cyclable discontinue, quadriporteurs, exclusions d'`entretien_hiver`, note « poussette », citations de 12 mots au plus) | telles qu'écrites | Salmane, 2026-12-17 |

## 8. Questions ouvertes pour Salmane

Toutes les questions ont été tranchées par Salmane le 2026-12-17 (voir §7). Elles restent ici pour la trace.

1. ~~« Personnes à mobilité réduite » sans aide nommée~~ → 0.
2. ~~Demande d'arrêt centrée sur une traversée (#2861)~~ → `traversees`.
3. ~~Planchistes et trottinettes comme victimes (#3477)~~ → `cycliste`, avec « planche » ou « trottinette » en commentaire ; les aides à la mobilité restent `pieton`.
4. ~~Éclairage~~ → `securite_personnelle` seulement pour la peur des personnes ou de l'isolement ; risque d'être heurté → `traversees` ou `vitesse_volume_auto` ; les deux peurs → cocher les deux.
5. ~~Lampadaire en panne~~ → `entretien_hiver` = 1.
