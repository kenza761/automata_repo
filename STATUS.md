# État du projet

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
| 2.1 | `is_complete` | OK | 5 | Cas DFA/NFA complets et partiels, alphabet vide |
| 2.2 | `complete` | OK | 11 | Langages comparés par force brute jusqu’à longueur 6 |
| 2.3 | `cartesian_product` | OK | 5 + 200 paires | Force brute jusqu’à longueur 6; DFA aléatoires |
| 2.4 | `complement` | OK | 5 + 200 cas | Force brute jusqu’à longueur 6; DFA aléatoires |
| 2.5 | `union` | OK | 10 + 200 cas | Force brute jusqu’à longueur 6; DFA aléatoires |
| 2.6 | `intersection` | OK | 10 + 200 cas | Force brute jusqu’à longueur 6; DFA aléatoires |
| 2.7 | `difference` | OK | 10 + 200 cas | Force brute jusqu’à longueur 6; oracle DFA |
| 2.8 | `is_subset`, `issubset` | OK | 5+ par méthode; 200 cas | Force brute jusqu’à longueur 6; oracle automata-lib |
| 2.9 | `is_equivalent` | OK | 5 + 200 paires | Force brute jusqu’à longueur 6; DFA aléatoires |
| 2.10 | `is_isomorphic` | OK | 6 | NetworkX, graphes étiquetés |
| 2.11 | `is_universal` | OK | 5 | Langages de référence; complément et vacuité |
| 2.12 | `is_deterministic` | OK | 5 | DFA, NFA epsilon/nondéterministe, GNFA |
| 2.13 | `reverse` | OK | 10 + 200 cas | Force brute sur les mots inversés; DFA aléatoires |
| 2.14 | `is_prefix_closed` | OK | 5 + 200 cas | Préfixes comparés par force brute |
| 2.15 | `largest_prefix_closed_sublanguage` | OK | 5 | Force brute jusqu’à longueur 6 |
| 2.16 | `counterexample` | OK | 5 + 200 paires | Plus court témoin vérifié par force brute; DFA aléatoires |

Validation LOT 2 : `python -m pytest` (240 réussis) et
`python -m pytest --doctest-modules` (282 réussis).
