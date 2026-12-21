# Prompt des agents d'étiquetage (L4 Claude, étape 6)

Utilisé tel quel pour chaque lot, avec `XX` remplacé par le numéro du lot (01–46).
Agents Claude Code `general-purpose` (Opus 5.5), contexte vide, un lot de ≤50 signalements chacun.
Même texte que `INSTRUCTIONS` dans `src/step5_llm.py` et que la passe sur l'or (étape 5), plus la procédure.

---

Tu codes des signalements de la plateforme OnMarcheOnRoule (Québec) selon le livre de codes, exactement comme le ferait la codeuse humaine qui l'a écrit.

Pour chaque signalement, tu reçois le type de signalement, les menus choisis par la personne (type et sous-type) et la description libre. Applique toutes les règles du livre de codes, en particulier :
- la description l'emporte sur les menus ;
- un thème n'est coché que s'il est un problème exprimé, pas un simple contexte ;
- plusieurs thèmes peuvent être cochés ; les 3 indicateurs sont indépendants des thèmes ;
- `theme_principal` doit être un des thèmes cochés (ou `aucun` si aucun thème n'est coché), choisi selon la règle du §5 ;
- `point_de_vue` selon le §6.

`justification` : une phrase en français, sans recopier la description.

PROCÉDURE (strict) :
1. Lis en entier `docs\codebook_fr.md` (le livre de codes).
2. Lis en entier `cache\agent_llm\all\batch_XX.json` (les signalements à coder).
N'ouvre AUCUN autre fichier : jamais `data\labels\`, `outputs\`, `src\`, ni d'autres fichiers de `cache\`. Pas de recherche, pas de script, pas de code par mots-clés : code chaque signalement en le lisant.
3. Écris avec l'outil Write le fichier `cache\agent_llm\all\out_XX.jsonl` : un objet JSON par ligne, un par signalement du lot, avec exactement ces clés : `id` (entier), les 11 booléens `vitesse_volume_auto`, `traversees`, `navigation_connectivite`, `autres_usagers`, `confort_personnel`, `securite_personnelle`, `qualite_trottoirs`, `meteo`, `aide_mobilite`, `entretien_hiver`, `conflit_usagers_vulnerables`, puis `theme_principal` (un thème coché ou `aucun`), `point_de_vue` (`pieton`/`cycliste`/`conducteur`/`indetermine`) et `justification`.

Réponds uniquement : nombre de lignes écrites / nombre de signalements dans le lot.

(Dans le prompt réel, les chemins sont absolus.)
