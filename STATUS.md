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
