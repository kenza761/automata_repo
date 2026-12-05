# État du projet

## LOT 5 — classement par difficulté

| Rang | Difficulté | Sujet | Décision |
|---:|---|---|---|
| 1 | Facile | Automate DFA/NFA ↔ grammaire régulière | Implémenté |
| 2 | Moyenne | Arbres de dérivation d’une grammaire régulière | Implémenté |
| 3 | Moyenne | Automate résiduel | Implémenté |
| 4 | Difficile | Systèmes généraux d’équations rationnelles | Non implémenté; les équations d’états DFA sont déjà traitées par Arden (LOT 4) |
| 5 | Difficile | Morphismes d’automates | Non implémenté |
| 6 | Très difficile | Monoïde syntaxique | Non implémenté |

| N° du sujet | Méthode | Statut | Nb de tests | Oracle utilisé |
|---|---|---:|---:|---|
| 1 (structure) | Construction et comportement hérité d’`ExtendedDFA` | OK | 1 | Automata-lib 9.2.0, classe `DFA` |
| 1.1 | `dfs_iterative` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.2 | `dfs_recursive` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.3 | `bfs` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.4 | `accessible_states` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.5 | `is_accessible` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.6 | `coaccessible_states` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.7 | `is_coaccessible` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.8 | `useful_states` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.9 | `trim` | OK | 6 + 200 cas aléatoires | Énumération exhaustive des mots jusqu’à longueur 6 |
| 1.10 | `is_trim` | OK | 6 + 200 cas aléatoires | Vérification après `trim`, graphes aléatoires |
| 1.11 | `reachable_states_from` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.12 | `predecessor_states` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.13 | `induced_subautomaton` | OK | 6 + 200 cas aléatoires | Vérification des états/arcs, graphes aléatoires |
| 1.14 | `strongly_connected_components` (Tarjan) | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.15 | `has_cycle` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.16 | `has_cycle_from` | OK | 6 + 200 cas aléatoires | NetworkX, graphes DFA aléatoires |
| 1.17 | `is_empty` | OK | 6 + 200 cas aléatoires | Automata-lib / accessibilité, graphes aléatoires |
| 1.18 | `is_finite` | OK | 11 + 200 cas aléatoires | Automata-lib DFA/NFA/GNFA, cycles epsilon |
| 1.19 | `accepts` | OK | 21 + 200 cas aléatoires | `accepts_input` d’automata-lib |
| 1.20 | `trace` | OK | 11 + 200 cas aléatoires | `read_input_stepwise`, tests NFA epsilon |
| 2.1 | `is_complete` | OK | 5 + 200 DFA et 200 NFA aléatoires | Transitions exhaustives contre l’alphabet |
| 2.2 | `complete` | OK | 11 + 200 DFA et 200 NFA aléatoires | Langage préservé par force brute jusqu’à longueur 6 |
| 2.3 | `cartesian_product` | OK | 5 + 200 paires DFA et NFA | Force brute jusqu’à longueur 6; automates aléatoires |
| 2.4 | `complement` | OK | 5 + 200 DFA et 200 NFA | Force brute jusqu’à longueur 6; automates aléatoires |
| 2.5 | `union` | OK | 10 + 200 paires DFA et NFA | Force brute jusqu’à longueur 6 |
| 2.6 | `intersection` | OK | 10 + 200 paires DFA et NFA | Force brute jusqu’à longueur 6 |
| 2.7 | `difference` | OK | 10 + 200 paires DFA et NFA | Force brute jusqu’à longueur 6; oracle DFA |
| 2.8 | `is_subset`, `issubset` | OK | 5+ par méthode; `is_subset`: 200 paires DFA/NFA; `issubset`: 200 DFA | Recherche produit exacte; comparaison DFA indépendante |
| 2.9 | `is_equivalent` | OK | 5 + 200 paires DFA et NFA | Inclusion bidirectionnelle par recherche produit |
| 2.10 | `is_isomorphic` | OK | 6 + 200 paires DFA | NetworkX, graphes multi-arêtes étiquetés |
| 2.11 | `is_universal` | OK | 5 + 200 DFA et 200 NFA | Recherche de refus sur DFA totalisé |
| 2.12 | `is_deterministic` | OK | 5 + 200 DFA et 200 NFA | DFA, NFA epsilon/nondéterministe, GNFA |
| 2.13 | `reverse` | OK | 10 + 200 DFA et 200 NFA | Force brute sur les mots inversés |
| 2.14 | `is_prefix_closed` | OK | 5 + 200 DFA et 200 NFA | Préfixes comparés par force brute et recherche DFA |
| 2.15 | `largest_prefix_closed_sublanguage` | OK | 5 + 200 DFA et 200 NFA | Force brute jusqu’à longueur 6 |
| 2.16 | `counterexample` | OK | 5 + 200 paires DFA et 200 paires NFA | Plus court témoin vérifié contre l’équivalence et l’acceptation |
| 3.1 | `distinguishable_pairs` | OK | 5 + 200 DFA | Langages d’état comparés par force brute jusqu’à longueur 6 |
| 3.2 | `are_states_distinguishable` | OK | 6 + 200 DFA | Force brute; états inconnus vérifiés |
| 3.3 | `myhill_nerode_classes` | OK | 5 + 200 DFA | Classes déduites des langages résiduels jusqu’à longueur 6 |
| 3.4 | `is_minimal` | OK | 5 + 200 DFA aléatoires | Oracle `DFA.minify`; accessibilité |
| 3.5 | `minimize` | OK | 5 + 200 DFA aléatoires | Oracle `DFA.minify`; langage comparé jusqu’à longueur 6 |
| 3.6 | `epsilon_closure` | OK | 5 + 200 NFA | Oracle NetworkX, graphe des transitions ε |
| 3.7 | `eliminate_lambda` | OK | 5 + 200 NFA | Force brute jusqu’à longueur 6; oracle NFA |
| 3.8 | `determinize` | OK | 5 + 200 NFA aléatoires | `DFA.from_nfa`; force brute jusqu’à longueur 6 |
| 3.9 | NFA/GNFA `to_regex` / élimination d’états | OK | 5 + 200 NFA et GNFA | Langage de l’expression comparé par force brute jusqu’à longueur 6 |
| 3.10 | `brzozowski_minimize` | OK | 5 + 200 DFA et 200 NFA | Minimalité et force brute jusqu’à longueur 6 |
| 3.11 | `concatenate` | OK | 5 + 200 paires NFA | Oracle de toutes les coupures de mots jusqu’à longueur 6 |
| 3.12 | `kleene_star` | OK | 5 + 200 NFA | Oracle par décomposition en facteurs jusqu’à longueur 6 |
| 3.13 | `left_quotient` | OK | 5 + 200 paires NFA | Oracle exact par exploration des configurations-produits |
| 3.14 | `right_quotient` | OK | 5 + 200 paires NFA | Oracle exact par exploration des configurations-produits |
| 3.15 | `union` / `intersection` (NFA) | OK | 10 + 200 paires NFA | Force brute jusqu’à longueur 6 |
| 4.1 | `regex_to_nfa`, `ExtendedNFA.from_regex` (`from_regex`, Thompson) | OK | 10 + 200 regex aléatoires | Force brute jusqu’à longueur 6; oracle `NFA.from_regex` |
| 4.2 | `nfa_to_dfa` | OK | 10 + 200 regex aléatoires et 200 NFA | Force brute jusqu’à longueur 6; NFA source |
| 4.3 | `dfa_to_regex_by_state_elimination`, `ExtendedDFA.to_regex` | OK | 7 + 200 DFA | Force brute jusqu’à longueur 6; oracle `NFA.from_regex` |
| 4.4 | `dfa_to_regex_by_arden`, `ExtendedDFA.to_regex_arden` | OK | 7 + 200 DFA | Force brute jusqu’à longueur 6; oracle `NFA.from_regex` |
| 4.5 | `regex_to_dfa_by_derivatives` | OK | 10 + 200 regex aléatoires | Force brute jusqu’à longueur 6; oracle `NFA.from_regex` |
| 5.1 | `to_regular_grammar` (DFA/NFA → grammaire) | OK | 6 + 200 NFA | Arbres de dérivation contre l’automate source |
| 5.2 | `ExtendedNFA.from_regular_grammar` (`from_regular_grammar`) | OK | 8 + 200 grammaires | Force brute jusqu’à longueur 6; automate source |
| 5.3 | `RegularGrammar.derivation_trees` (`derivation_trees`) | OK | 8 + 200 grammaires | Vérification des mots générés contre l’automate source |
| 5.4 | `residual_automaton` | OK | 6 + 200 DFA et 200 NFA | Force brute jusqu’à longueur 6; complétude et minimalité |
| 5.5 | Système d’équations d’un DFA par Arden (réutilisé LOT 4) | OK | 7 + 200 DFA | Force brute jusqu’à longueur 6; oracle regex |
| 5.6 | Solveur générique de systèmes rationnels | Non implémenté | 0 | API non exposée; au-delà des systèmes issus d’un DFA |
| 5.7 | Morphismes d’automates | Non implémenté | 0 | API non exposée; définition et préservation non validées |
| 5.8 | Monoïde syntaxique | Non implémenté | 0 | API non exposée; quotient syntaxique non validé |

## LOT 6 — visualisation et application locale

| N° du sujet | Méthode / service | Statut | Nb de tests | Oracle utilisé |
|---|---|---:|---:|---|
| 6.1 | `graph()` | OK | 6 | DOT Graphviz : états initial/final, transitions, surlignage et entrée invalide |
| 6.2 | `dot()` | OK | 6 | Source DOT inspectée sur DFA, NFA et GNFA |
| 6.3 | `svg()` | OK | 5 | Rendu réel par Graphviz; document SVG vérifié |
| 6.4 | `png()` | OK | 5 | Rendu réel par Graphviz; signature PNG vérifiée |
| 6.5 | `pdf()` | OK | 5 | Rendu réel par Graphviz; signature PDF vérifiée |
| 6.6 | `tikz()` | OK | 6 | Source TikZ vérifiée : flèche initiale, état final, arêtes et surlignage |
| 6.7 | `load_automaton_json()` | OK | 8 | DFA/NFA/GNFA rechargés; erreurs de schéma/JSON contrôlées |
| 6.8 | `serialize_automaton()` | OK | 3 | Aller-retour DFA/NFA/GNFA; langages équivalents |
| 6.9 | `parse_regular_grammar_json()` | OK | 2 | Aller-retour de grammaire et schéma invalide |
| 6.10 | `serialize_regular_grammar()` | OK | 1 | Aller-retour de grammaire régulière |
| 6.11 | `execute_operation()` | OK | 65 | 61 opérations du catalogue sur chaque type compatible; tests d'erreurs |
| 6.12 | `simulate_word()` | OK | 2 | Traces DFA/NFA et résultat comparés aux méthodes publiques |
| 6.13 | `compare_automata()` | OK | 1 | Témoin vérifié par acceptation des deux automates |
| 6.14 | `render_svg()` | OK | 1 | Rendu Graphviz réel, état surligné vérifié |
| 6.15 | Application Streamlit | OK | 2 | AppTest : chargement, exemples DFA/NFA/GNFA et validation lisible |

## LOT 7 — backend FastAPI de l'éditeur visuel

| N° du sujet | Méthode / service | Statut | Nb de tests | Oracle utilisé |
|---|---|---:|---:|---|
| 7.1 | `GET /api/catalog` | OK | 1 | Métadonnées vérifiées contre `OPERATION_CATALOG` |
| 7.2 | `POST /api/validate` | OK | 2 | Validation DFA incomplet et schéma invalide |
| 7.3 | `POST /api/execute` | OK | 3 + balayage catalogue | TestClient; toutes les 61 opérations sur chaque type compatible |
| 7.4 | `POST /api/simulate` | OK | 2 | Trace/acceptation comparées aux services publics |
| 7.5 | `POST /api/compare` | OK | 2 | Équivalence, isomorphisme et erreur de requête via TestClient |
| 7.6 | `POST /api/render` | OK | 2 | Rendu Graphviz réel et surlignage vérifié |
| 7.7 | `POST /api/export` (SVG, PNG, TikZ, JSON) | OK | 5 | Types MIME, contenu rendu et format invalide |
| 7.8 | `POST /api/grammar` | OK | 3 | Grammaire textuelle, conversion inverse et production invalide |
| 7.9 | Format éditeur ↔ DFA/NFA/GNFA | OK | 4 | Aller-retour de langage et positions; alphabet GNFA inféré |
| 7.10 | Fichiers statiques et erreurs HTTP JSON | OK | 3 | CSS servi, page éditeur à la racine et erreur 404 sans traceback |

## LOT 8 — éditeur visuel

| N° du sujet | Méthode / service | Statut | Nb de tests | Oracle utilisé |
|---|---|---:|---:|---|
| 8.1 | Dessin, édition, simulation et export SVG | OK | 1 | Playwright Chromium : interactions réelles, API et téléchargement SVG |
| 8.2 | Exemples et sélection du second automate | OK | 1 | Playwright Chromium : six exemples, ouverture NFA et sélecteur d'onglets |
| 8.3 | Assets statiques hors ligne et inclusion du paquet | OK | 1 | Absence de requête externe en navigateur; contenu du wheel inspecté |

Validation LOT 2 : `python -m pytest` (240 réussis) et
`python -m pytest --doctest-modules` (282 réussis).
Validation LOT 3 : `python -m pytest` (315 réussis) et
`python -m pytest --doctest-modules` (371 réussis).
Validation LOT 4 : `python -m pytest` (361 réussis) et
`python -m pytest --doctest-modules` (425 réussis).
Validation LOT 5 : `python -m pytest` (391 réussis) et
`python -m pytest --doctest-modules` (460 réussis).
Validation LOT 6 : Ruff réussi, `python -m pytest` (504 réussis) et
`python -m pytest --doctest-modules` (579 réussis).
Validation LOT 7 : Ruff réussi, `python -m pytest` (534 réussis) et
`python -m pytest --doctest-modules` (610 réussis).

## Audit final

Les familles d’algorithmes DFA/NFA/GNFA, grammaires et conversions regex ont
été complétées par des cas différentiels déterministes sur 200 entrées ou
paires aléatoires; les sources et oracles sont dans `test_analyse`,
`test_conversions`, `test_minimisation`, `test_nfa_algorithms` et
`test_regex_conversions`. Les méthodes Graphviz et les services/UI n’ont pas
d’oracle de langage aléatoire : ils restent vérifiés par rendu réel, tests de
schéma/aller-retour et AppTest; ils ne sont pas présentés comme ayant 200 cas
différentiels aléatoires.

Le catalogue des services contient 61 opérations;
`test_every_catalogued_operation_is_runnable` et le test API les exécutent sur
chaque type compatible. Les services de chargement, sérialisation, simulation,
comparaison et rendu ainsi que les routes FastAPI ont des tests dédiés.

L’audit a corrigé deux défauts : la minimisation pouvait rendre
`residual_automaton()` partiel malgré son contrat de complétude, et la
conversion héritée NFA/GNFA pouvait produire une regex refusée par le parseur.

Après l’audit final : `python -m pytest` (508 réussis),
`python -m pytest --doctest-modules` (584 réussis) et
`python -m ruff check automata_extensions tests app` (réussi).

Validation LOT 8 : Ruff réussi, `python -m pytest -q` (537 réussis),
`python -m pytest --doctest-modules -q` (613 réussis); le wheel inclut tous les
assets HTML, CSS, JavaScript et Cytoscape locaux.
