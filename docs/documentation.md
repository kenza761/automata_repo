---
title: "Documentation — Automata Extensions"
lang: fr-FR
geometry: margin=2.5cm
---

# À propos

Cette documentation présente les opérations validées de l'extension
`automata_extensions` pour automata-lib 9.2.0. Les exemples utilisent les
automates `dfa`, `other_dfa`, `nfa` et `gnfa` construits par `demo.py`.
Les valeurs données dans « Sortie observée » sont les résultats imprimés par
`python demo.py` dans l'environnement de développement. Les collections sont
normalisées en tuples triés pour rendre l'affichage reproductible.

Pour rejouer tous les extraits et régénérer les images :

```shell
python -m pip install -e .
python demo.py
```

Le DFA `dfa` reconnaît les mots contenant un nombre pair de `a`; `other_dfa`
est un DFA partiel reconnaissant `a+`; `nfa` reconnaît `a*b` à l'aide d'une
transition epsilon. `gnfa` est construit depuis ce dernier.

## Conventions de complexité

`V` désigne le nombre d'états, `E` le nombre de transitions, `|Σ|` le nombre
de symboles et `n` la longueur du mot. Les coûts d'impression des résultats
et, pour les regex, la taille potentiellement exponentielle des expressions
produites ne sont pas inclus. Les bornes de conversion d'un NFA vers un DFA
sont exponentielles au pire.

# 1. Analyse et structure

Les explorations de graphe incluent les transitions epsilon comme des arcs.
Les recherches de chemins terminent sur les cycles grâce à un ensemble visité.

### 1.1 `dfs_iterative`

**Principe.** Parcours en profondeur à l'aide d'une pile explicite.
**Complexité.** `O(V + E)` temps, `O(V)` mémoire.
**Exemple exécuté.** `dfa.dfs_iterative()` → `('even', 'odd')`.
**Limite.** L'ordre dépend de l'ordre des transitions du graphe.

### 1.2 `dfs_recursive`

**Principe.** Même parcours, en utilisant la pile d'appels de Python.
**Complexité.** `O(V + E)` temps et mémoire.
**Exemple exécuté.** `dfa.dfs_recursive()` → `('even', 'odd')`.
**Limite.** Un graphe très profond peut dépasser la limite de récursion Python;
préférer `dfs_iterative` pour ces cas.

### 1.3 `bfs`

**Principe.** Parcours en largeur avec une file FIFO.
**Complexité.** `O(V + E)` temps, `O(V)` mémoire.
**Exemple exécuté.** `dfa.bfs()` → `('even', 'odd')`.
**Limite.** Retourne l'ordre de visite, pas les distances ni les chemins.

### 1.4 `accessible_states`

**Principe.** États atteignables depuis l'état initial.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.accessible_states()` → `('even', 'odd')`.
**Limite.** La collection retournée est un ensemble immuable; son ordre n'est
pas contractuel.

### 1.5 `is_accessible`

**Principe.** Vérifie l'appartenance d'un état à l'ensemble accessible.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.is_accessible('odd')` → `True`.
**Limite.** Un état inconnu est une erreur de validation, pas un état
inaccessible implicite.

### 1.6 `coaccessible_states`

**Principe.** Parcourt le graphe inversé depuis les états finaux.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.coaccessible_states()` → `('even', 'odd')`.
**Limite.** La propriété est structurelle : elle indique un chemin vers un
état final, pas qu'un mot particulier est accepté.

### 1.7 `is_coaccessible`

**Principe.** Vérifie qu'un état peut atteindre un état final.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.is_coaccessible('odd')` → `True`.
**Limite.** Un état non déclaré déclenche une erreur claire.

### 1.8 `useful_states`

**Principe.** Intersection des états accessibles et coaccessibles.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.useful_states()` → `('even', 'odd')`.
**Limite.** Ne supprime rien; utiliser `trim()` pour produire un automate neuf.

### 1.9 `trim`

**Principe.** Construit l'automate induit par les états utiles.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.trim().states` → `('even', 'odd')`.
**Limite.** Ne modifie pas l'automate source. Un langage vide conserve les
états nécessaires à sa représentation valide.

### 1.10 `is_trim`

**Principe.** Vérifie que chaque état est accessible et coaccessible.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.is_trim()` → `True`.
**Limite.** Un état puits non final rend généralement l'automate non trim.

### 1.11 `reachable_states_from`

**Principe.** Explore tous les successeurs d'un état fourni.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.reachable_states_from('odd')` → `('even', 'odd')`.
**Limite.** L'état de départ doit appartenir à l'automate.

### 1.12 `predecessor_states`

**Principe.** Renvoie les états ayant au moins une transition entrante vers
l'état cible.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.predecessor_states('odd')` → `('even', 'odd')`.
**Limite.** Résultat en états distincts; la multiplicité des arcs n'est pas
représentée.

### 1.13 `induced_subautomaton`

**Principe.** Garde les états demandés et les transitions dont les deux
extrémités sont gardées.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.induced_subautomaton(dfa.states).states` →
`('even', 'odd')`.
**Limite.** Les états initial/final nécessaires doivent être conservés pour
que l'automate résultant soit valide.

### 1.14 `strongly_connected_components`

**Principe.** Algorithme de Tarjan avec indices et liens bas.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.strongly_connected_components()` →
`(('even', 'odd'),)`.
**Limite.** L'ordre des composantes n'est pas un ordre sémantique.

### 1.15 `has_cycle`

**Principe.** Détecte un cycle dans le graphe dirigé.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.has_cycle()` → `True`.
**Limite.** Le cycle peut être inaccessible ou ne pas consommer de symbole;
ce prédicat seul ne détermine pas la finitude du langage.

### 1.16 `has_cycle_from`

**Principe.** Cherche un cycle atteignable depuis l'état demandé.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.has_cycle_from('even')` → `True`.
**Limite.** Retourne un booléen, pas le cycle témoin.

### 1.17 `is_empty`

**Principe.** Le langage est vide si aucun état final n'est atteignable.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.is_empty()` → `False`; `gnfa.is_empty()` → `False`.
**Limite.** Un état final inaccessible n'ajoute aucun mot au langage.

### 1.18 `is_finite`

**Principe.** Le langage est infini si un cycle consommant au moins un symbole
est accessible depuis l'initial et coaccessible vers un final.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `dfa.is_finite()` → `False`; `gnfa.is_finite()` → `False`.
**Limite.** Les cycles epsilon seuls ne rendent pas le langage infini.

### 1.19 `accepts`

**Principe.** Simule le mot, en propageant les configurations actives pour un
NFA.
**Complexité.** DFA `O(n)`; NFA jusqu'à `O(n(V + E))`.
**Exemple exécuté.** `dfa.accepts('aab')` et `nfa.accepts('aab')` → `True`.
**Limite.** L'alphabet doit contenir tous les symboles du mot.

### 1.20 `trace`

**Principe.** Renvoie la configuration initiale puis celle obtenue après
chaque symbole. DFA : états; NFA : ensembles actifs avec fermeture epsilon.
**Complexité.** DFA `O(n)`; NFA jusqu'à `O(n(V + E))`.
**Exemple exécuté.** `nfa.trace('aab')` →
`(('middle', 'start'), ('middle', 'start'), ('middle', 'start'), ('final',))`.
**Limite.** La trace représente les configurations, pas tous les chemins
individuels possibles.

# 2. Complétude, opérations et relations

Les opérations binaires exigent des alphabets exactement égaux. Une
transformation construit un nouvel automate; le complément totalise d'abord
l'automate.

### 2.1 `is_complete`

**Principe.** Vérifie qu'une transition existe pour chaque état et symbole.
Pour NFA, chaque couple doit avoir au moins une destination.
**Complexité.** `O(V|Σ|)`.
**Exemple exécuté.** `other_dfa.is_complete()` → `False`.
**Limite.** N'est pas défini pour les transitions regex d'un GNFA.

### 2.2 `complete`

**Principe.** Ajoute un état puits si des transitions manquent, puis dirige
vers lui les transitions absentes.
**Complexité.** `O(V|Σ| + E)`.
**Exemple exécuté.** `other_dfa.complete().is_complete()` → `True`.
**Limite.** Le puits est ajouté seulement si nécessaire; le langage reste
inchangé.

### 2.3 `cartesian_product`

**Principe.** Explore les paires d'états accessibles et applique un prédicat
aux propriétés finies des deux composantes.
**Complexité.** DFA complets : `O(R|Σ|)` temps et `O(R)` états.
**Exemple exécuté.** Produit XOR de `dfa` et `other_dfa`, accepté sur `'a'` →
`True`.
**Limite.** L'opérateur de produit requiert le même alphabet; le nombre de
paires peut atteindre le produit des nombres d'états.

### 2.4 `complement`

**Principe.** Complète, puis échange états finaux et non finaux. Pour un NFA,
déterminise avant l'échange.
**Complexité.** Linéaire en DFA complété; exponentielle au pire pour un NFA.
**Exemple exécuté.** `dfa.complement().accepts('')` → `False`.
**Limite.** Le complément est relatif à l'alphabet déclaré.

### 2.5 `union`

**Principe.** Construit un automate reconnaissant l'union des langages.
**Complexité.** DFA par produit `O(R|Σ|)`; NFA par construction linéaire en
taille des entrées.
**Exemple exécuté.** `dfa.union(other_dfa).accepts('')` → `True`.
**Limite.** Les alphabets doivent être identiques.

### 2.6 `intersection`

**Principe.** Construit l'intersection, en acceptant lorsque les deux
composantes sont finales.
**Complexité.** DFA `O(R|Σ|)`; construction NFA linéaire selon le produit
utilisé.
**Exemple exécuté.** `dfa.intersection(other_dfa).accepts('a')` → `False`.
**Limite.** Le résultat peut avoir jusqu'à `|Q1| × |Q2|` états.

### 2.7 `difference`

**Principe.** Accepte les mots du premier langage qui ne sont pas dans le
second; les entrées sont totalisées/déterminisées selon leur type.
**Complexité.** Produit DFA `O(R|Σ|)`; NFA au pire exponentiel.
**Exemple exécuté.** `dfa.difference(other_dfa).accepts('')` → `True`.
**Limite.** Exige des alphabets identiques.

### 2.8 `is_subset` et `issubset`

**Principe.** Cherche un mot accepté par le premier automate et rejeté par le
second; `issubset` est l'alias DFA.
**Complexité.** Recherche produit DFA `O(R|Σ|)`, après conversions requises.
**Exemple exécuté.** `dfa.is_subset(other_dfa)` et `dfa.issubset(other_dfa)`
→ `False`.
**Limite.** Les alphabets doivent être exactement identiques.

### 2.9 `is_equivalent`

**Principe.** Teste l'inclusion dans les deux sens.
**Complexité.** `O(R|Σ|)` après normalisation en DFA.
**Exemple exécuté.** `dfa.is_equivalent(other_dfa)` → `False`.
**Limite.** Requiert des alphabets identiques.

### 2.10 `counterexample`

**Principe.** BFS dans le produit et reconstruction du plus court mot qui
distingue l'acceptation des deux automates.
**Complexité.** `O(R|Σ|)` temps et `O(R)` mémoire.
**Exemple exécuté.** `dfa.counterexample(other_dfa)` → `''` (le mot vide).
**Limite.** Renvoie `None` si les langages sont équivalents.

### 2.11 `is_isomorphic`

**Principe.** Compare les graphes d'automates en préservant état initial,
états finaux et étiquettes des transitions.
**Complexité.** La recherche d'isomorphisme général peut être exponentielle.
**Exemple exécuté.** `dfa.is_isomorphic(other_dfa)` → `False`.
**Limite.** L'isomorphisme structurel ne signifie pas l'équivalence des
langages.

### 2.12 `is_universal`

**Principe.** Vérifie que le complément a un langage vide.
**Complexité.** DFA `O(V|Σ|)` après complétion; NFA inclut une déterminisation.
**Exemple exécuté.** `dfa.is_universal()` → `False`.
**Limite.** « Universel » signifie tous les mots sur l'alphabet de l'automate.

### 2.13 `is_deterministic`

**Principe.** Un DFA est déterministe même s'il est partiel; un NFA ne l'est
que sans epsilon et avec au plus une destination par symbole. Un GNFA ne lit
pas directement les symboles et renvoie `False`.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `nfa.is_deterministic()` → `False`.
**Limite.** Pour un GNFA, la notion de déterminisme d'un automate lisant des
symboles n'est pas définie; la méthode renvoie `False`.

### 2.14 `reverse`

**Principe.** Inverse les transitions et échange les rôles initial/final via
un NFA.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `nfa.reverse().accepts('baa')` → `True`.
**Limite.** Le résultat est un NFA même lorsque l'entrée est un DFA.

### 2.15 `is_prefix_closed`

**Principe.** Vérifie que tout préfixe d'un mot accepté est également accepté.
**Complexité.** Recherche de contre-exemples après normalisation en DFA.
**Exemple exécuté.** `dfa.is_prefix_closed()` → `False`.
**Limite.** L'alphabet reste celui de l'automate.

### 2.16 `largest_prefix_closed_sublanguage`

**Principe.** Produit le plus grand sous-langage préfixe-clos inclus dans le
langage source.
**Complexité.** Dominée par la conversion DFA, au pire exponentielle pour NFA.
**Exemple exécuté.** Le résultat accepte `''` → `True`.
**Limite.** Cette propriété maximale est définie par inclusion de langages,
pas par nombre d'états.

# 3. Minimisation et conversions NFA

### 3.1 `distinguishable_pairs`

**Principe.** Marque les paires d'états ayant des statuts finaux différents,
puis propage la distinction par les transitions.
**Complexité.** Table de paires : `O(V²|Σ|)` dans l'implémentation usuelle.
**Exemple exécuté.** `dfa.distinguishable_pairs()` → `(('even', 'odd'),)`.
**Limite.** Opération définie sur DFA.

### 3.2 `are_states_distinguishable`

**Principe.** Interroge la relation de distinction entre deux résiduels.
**Complexité.** Jusqu'à `O(V²|Σ|)` pour l'analyse des paires.
**Exemple exécuté.** `dfa.are_states_distinguishable('even', 'odd')` → `True`.
**Limite.** Les deux états doivent appartenir au DFA.

### 3.3 `myhill_nerode_classes`

**Principe.** Regroupe les états ayant le même langage résiduel.
**Complexité.** `O(V²|Σ|)` avec la méthode par paires.
**Exemple exécuté.** `dfa.myhill_nerode_classes()` →
`(('even',), ('odd',))`.
**Limite.** Les états inaccessibles ne représentent pas de résiduels utiles.

### 3.4 `is_minimal`

**Principe.** Vérifie accessibilité et distinction de chaque paire d'états.
**Complexité.** `O(V²|Σ|)` pour l'algorithme de paires.
**Exemple exécuté.** `dfa.is_minimal()` → `True`.
**Limite.** API DFA; l'équivalence est relative à l'alphabet fixé.

### 3.5 `minimize`

**Principe.** Wrapper pédagogique autour de la minimisation DFA
automata-lib, avec résultat étendu.
**Complexité.** Partitionnement Hopcroft `O(V|Σ| log V)` dans le cas standard.
**Exemple exécuté.** `len(dfa.minimize().states)` → `2`.
**Limite.** Les noms d'états résultants peuvent différer; le langage est
préservé.

### 3.6 `brzozowski_minimize`

**Principe.** Applique renversement, déterminisation, renversement,
déterminisation.
**Complexité.** Exponentielle au pire à chaque déterminisation.
**Exemple exécuté.** `len(dfa.brzozowski_minimize().states)` → `2`;
la minimisation du NFA fournit un DFA minimal (`True`).
**Limite.** Peut être coûteuse pour des ensembles de sous-ensembles importants.

### 3.7 `residual_automaton`

**Principe.** Construit le DFA des quotients gauches, minimal et complet.
**Complexité.** Exponentielle au pire pour la déterminisation, puis
minimisation polynomiale en la taille du DFA obtenu.
**Exemple exécuté.** `dfa.residual_automaton().is_complete()` → `True`.
**Limite.** La taille peut croître exponentiellement pour une entrée NFA.

### 3.8 `epsilon_closure`

**Principe.** Explore les seules transitions epsilon depuis un état, y
compris l'état de départ.
**Complexité.** `O(V + Eε)`.
**Exemple exécuté.** `nfa.epsilon_closure('start')` →
`('middle', 'start')`.
**Limite.** L'état de départ doit être un état déclaré.

### 3.9 `eliminate_lambda`

**Principe.** Propage transitions et statut final à travers les fermetures
epsilon pour retourner un NFA équivalent sans epsilon.
**Complexité.** Jusqu'à `O(V(V + Eε) + V|Σ|)` selon les arcs produits.
**Exemple exécuté.** `eliminate_lambda` ne contient plus epsilon → `False`.
**Limite.** La représentation peut contenir davantage de transitions.

### 3.10 `determinize`

**Principe.** Construction par sous-ensembles, fermeture epsilon comprise.
**Complexité.** Jusqu'à `O(2^V|Σ|)`.
**Exemple exécuté.** `nfa.determinize().accepts('aab')` → `True`.
**Limite.** Le nombre de sous-ensembles atteignables peut être exponentiel.

### 3.11 NFA `to_regex` / élimination d'états

**Principe.** Normalise en GNFA, puis élimine les états intermédiaires en
mettant à jour les expressions d'arêtes.
**Complexité.** Cubique en nombre d'états pour les mises à jour, avec taille
de regex potentiellement exponentielle.
**Exemple exécuté.** `nfa.to_regex()` → `'a*b'`.
**Limite.** La regex équivalente n'est pas forcément la plus courte.

### 3.12 NFA `union`

**Principe.** Combine les états et ajoute un nouveau choix initial epsilon.
**Complexité.** Linéaire en états et transitions, hors validation.
**Exemple exécuté.** `nfa.union(nfa).accepts('aab')` → `True`.
**Limite.** Les alphabets doivent être égaux.

### 3.13 NFA `intersection`

**Principe.** Produit les configurations des deux NFA et accepte les paires
finales.
**Complexité.** Produit pouvant atteindre `O(V1V2)` états, avec arcs sur
l'alphabet.
**Exemple exécuté.** `nfa.intersection(nfa).accepts('aab')` → `True`.
**Limite.** Les états du produit peuvent croître quadratiquement.

### 3.14 NFA `concatenate`

**Principe.** Relie par epsilon les états finaux du premier NFA à l'initial
du second.
**Complexité.** `O(V1 + V2 + E1 + E2)`.
**Exemple exécuté.** `nfa.concatenate(nfa).accepts('aabb')` → `True`.
**Limite.** Les alphabets doivent être compatibles et égaux.

### 3.15 NFA `kleene_star`

**Principe.** Ajoute un état initial/final et des retours epsilon pour
permettre zéro ou plusieurs facteurs.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** `nfa.kleene_star().accepts('')` → `True`.
**Limite.** Résultat NFA, pas nécessairement déterministe.

### 3.16 NFA `left_quotient`

**Principe.** `L(other) \ L(self)` au sens du quotient gauche :
les mots `w` tels qu'un mot de `other` préfixé à `w` appartient à `L(self)`.
**Complexité.** `O(V1 V2 |Σ|)` après élimination epsilon.
**Exemple exécuté.** `nfa.left_quotient(nfa).accepts('b')` → `False`.
**Limite.** Exige des alphabets identiques; vérifier l'ordre du diviseur dans
les appels binaires.

### 3.17 NFA `right_quotient`

**Principe.** `L(self) / L(other)` : les mots `w` tels qu'un suffixe de
`other` peut être ajouté à `w` pour obtenir un mot de `self`.
**Complexité.** `O(V1 V2 |Σ|)` temps et espace.
**Exemple exécuté.** `nfa.right_quotient(nfa).accepts('aab')` → `False`.
**Limite.** Les alphabets doivent être identiques; la sortie reste un NFA.

# 4. Expressions régulières

Les conversions ont été comparées à la source ou à l'expression produite par
force brute sur les mots jusqu'à la longueur six. La grammaire des expressions
acceptée dépend du parseur automata-lib; les répétitions bornées ne sont pas
supportées par les dérivées.

### 4.1 `regex_to_nfa`

**Principe.** Construction de Thompson à partir de fragments pour les
opérateurs regex.
**Complexité.** Linéaire en taille de l'expression pour la construction
fragmentaire.
**Exemple exécuté.** `regex_to_nfa('a*b').accepts('aab')` → `True`.
**Limite.** Respecter la syntaxe et l'alphabet exigés par le parseur.

### 4.2 `ExtendedNFA.from_regex`

**Principe.** Constructeur de classe exposant la conversion Thompson sous le
type étendu.
**Complexité.** `O(m)` états/transitions en fonction de la taille `m` de la
regex.
**Exemple exécuté.** `ExtendedNFA.from_regex('a*b').accepts('b')` → `True`.
**Limite.** Les symboles littéraux doivent correspondre à l'alphabet déclaré.

### 4.3 `nfa_to_dfa`

**Principe.** Conversion epsilon-aware du NFA vers un DFA par sous-ensembles.
**Complexité.** Exponentielle au pire en nombre d'états NFA.
**Exemple exécuté.** `nfa_to_dfa(regex_nfa).accepts('aab')` → `True`.
**Limite.** Le DFA peut être exponentiellement plus grand.

### 4.4 `dfa_to_regex_by_state_elimination` et `ExtendedDFA.to_regex`

**Principe.** Normalise en GNFA et élimine les états internes jusqu'à relier
l'initial au final.
**Complexité.** Cubique en nombre d'états pour le nombre d'opérations, mais
les expressions produites peuvent grossir exponentiellement.
**Exemple exécuté.** Les deux méthodes produisent `'a*b'`.
**Limite.** Résultat équivalent, pas une garantie de regex minimale.

### 4.5 `dfa_to_regex_by_arden` et `ExtendedDFA.to_regex_arden`

**Principe.** Écrit une équation par état et résout les équations en appliquant
le lemme d'Arden.
**Complexité.** Le système a une taille polynomiale en transitions; la regex
intermédiaire peut croître exponentiellement.
**Exemple exécuté.** Les deux méthodes produisent `'a*b'`.
**Limite.** La sortie peut varier en forme, sans changer le langage.

### 4.6 `regex_to_dfa_by_derivatives`

**Principe.** Explore les dérivées de Brzozowski et marque les résidus qui
contiennent epsilon.
**Complexité.** Jusqu'à exponentielle en taille de la regex (nombre de résidus).
**Exemple exécuté.** Le DFA dérivé accepte `'aab'` pour `a*b` → `True`.
**Limite.** Les répétitions bornées ne sont pas prises en charge par cette
conversion.

# 5. Grammaires et algèbre

Les grammaires régulières du projet sont droites et utilisent des terminaux
d'un caractère. `RegularGrammar` est immutable; les productions sont un
`frozenset`.

### 5.1 `to_regular_grammar`

**Principe.** Convertit états en non-terminaux, transitions en productions et
états finaux en règles epsilon.
**Complexité.** `O(V + E)`.
**Exemple exécuté.** Conversion de `nfa` → `3` productions.
**Limite.** DFA/NFA uniquement; les terminaux sont des caractères simples.

### 5.2 `ExtendedNFA.from_regular_grammar`

**Principe.** Utilise les non-terminaux comme états et les productions comme
transitions; un état puits représente les règles terminales.
**Complexité.** `O(P + N)` où `P` est le nombre de productions et `N` le
nombre de non-terminaux.
**Exemple exécuté.** NFA reconstruit depuis la grammaire → accepte `'aab'` :
`True`.
**Limite.** Les grammaires non régulières ou mal formées sont rejetées.

### 5.3 `RegularGrammar.derivation_trees`

**Principe.** Énumère récursivement toutes les dérivations gauches du mot,
avec mémoïsation des couples non-terminal/position.
**Complexité.** `O(Pn + T)` selon la documentation, `T` étant la taille totale
des arbres retournés.
**Exemple exécuté.** Nombre d'arbres pour `'aab'` → `1`.
**Limite.** Toutes les dérivations sont énumérées; une grammaire ambiguë peut
retourner plusieurs arbres.

### 5.4 `residual_automaton`

**Principe.** Les états représentent les quotients gauches distincts du
langage, obtenus par déterminisation puis minimisation.
**Complexité.** Exponentielle au pire pour les entrées non déterministes.
**Exemple exécuté.** Le DFA résiduel généré est complet → `True`.
**Limite.** L'explosion des sous-ensembles demeure possible.

### 5.5 Équations d'états DFA par Arden

**Principe.** La conversion `dfa_to_regex_by_arden` résout le système
d'équations rationnelles induit par les transitions.
**Complexité.** Dépend de la taille des expressions intermédiaires, qui peut
croître rapidement avec le nombre d'états.
**Exemple exécuté.** Regex issue du système pour `a*b` → `'a*b'`.
**Limite.** Ce n'est pas un solveur exposé de systèmes rationnels arbitraires.

### 5.6 Système rationnel général — non implémenté

**Principe visé.** Résoudre des systèmes d'équations rationnelles quelconques.
**Complexité.** Non évaluée.
**Exemple exécuté.** Aucun : l'API n'expose pas cette fonctionnalité.
**Limite.** Seul le système dérivé d'un DFA via Arden est livré.

### 5.7 Morphismes d'automates — non implémenté

**Principe visé.** Appliquer une application préservant structure et langage
selon une définition de morphisme choisie.
**Complexité.** Non évaluée.
**Exemple exécuté.** Aucun : méthode volontairement absente de l'API.
**Limite.** La définition et la préservation du langage ne sont pas validées.

### 5.8 Monoïde syntaxique — non implémenté

**Principe visé.** Construire le monoïde quotient associé à la congruence
syntaxique du langage.
**Complexité.** Non évaluée.
**Exemple exécuté.** Aucun : méthode volontairement absente de l'API.
**Limite.** Le calcul et les garanties algébriques ne sont pas validés.

# 6. Visualisation, sérialisation et application

Les exports graphiques utilisent `graph()` comme représentation commune;
Graphviz doit être installé pour le rendu. Les mesures de sortie ci-dessous
sont celles du lancement courant et peuvent varier avec la version de
Graphviz.

### 6.1 `graph`

**Principe.** Construit un `graphviz.Digraph`, avec flèche initiale, double
cercle final et possibilité de surligner des états.
**Complexité.** Préparation des nœuds/arcs `O(V log V + E log E)`.
**Exemple exécuté.** Type retourné → `'_AutomatonDigraph'`, sous-classe de
`Digraph`.
**Limite.** Le rendu exige Graphviz; seuls les états existants peuvent être
surlignés.

### 6.2 `dot`

**Principe.** Renvoie le texte DOT généré par `graph()`.
**Complexité.** `O(V log V + E log E)` plus la taille du texte.
**Exemple exécuté.** Première ligne → `'digraph automaton {'`.
**Limite.** Le texte est destiné au langage DOT.

### 6.3 `svg`

**Principe.** Rend le graphe commun en document SVG.
**Complexité.** Dépend du moteur Graphviz et de la taille de l'image.
**Exemple exécuté.** Longueur du SVG DFA dans cet environnement → `3478`
caractères.
**Limite.** Nécessite le programme Graphviz `dot`.

### 6.4 `png`

**Principe.** Rend le même graphe au format PNG.
**Complexité.** Dépend de Graphviz et de la résolution.
**Exemple exécuté.** La sortie commence par la signature PNG → `True`.
**Limite.** Nécessite `dot`; format raster.

### 6.5 `pdf`

**Principe.** Rend le graphe en PDF.
**Complexité.** Dépend du moteur Graphviz.
**Exemple exécuté.** La sortie commence par `%PDF` → `True`.
**Limite.** Nécessite `dot`.

### 6.6 `tikz`

**Principe.** Exporte directement une représentation TikZ depuis les données
du graphe commun, sans conversion DOT externe.
**Complexité.** `O(V + E)` après préparation des nœuds.
**Exemple exécuté.** Première ligne → `\begin{tikzpicture}[>=stealth,auto]`.
**Limite.** Le document LaTeX généré doit être intégré dans un projet qui
charge TikZ.

### 6.7 `load_automaton_json`

**Principe.** Valide le schéma et construit un DFA, NFA ou GNFA depuis JSON.
**Complexité.** Linéaire en taille du JSON et nombre de transitions.
**Exemple exécuté.** JSON sérialisé, rechargé avec `load_automaton_json`, puis
comparé à la source → `JSON round-trip equivalent: True`.
**Limite.** Les transitions epsilon NFA utilisent la chaîne vide `""`.

### 6.8 `serialize_automaton`

**Principe.** Sérialise un automate au format JSON documenté par le site.
**Complexité.** `O(V + E)` plus l'encodage JSON.
**Exemple exécuté.** Aller-retour DFA, puis équivalence des langages → `True`.
**Limite.** Les états non textuels ne sont pas représentables par le schéma
simple du site.

### 6.9 `parse_regular_grammar_json`

**Principe.** Valide et reconstruit une grammaire régulière depuis son objet
JSON.
**Complexité.** Linéaire en productions.
**Exemple exécuté.** `parse_regular_grammar_json` relit le JSON → `grammar JSON
round-trip: True`.
**Limite.** Les non-terminaux référencés sont encodés explicitement dans le
format de données.

### 6.10 `serialize_regular_grammar`

**Principe.** Encode les symboles et productions dans le schéma JSON de
grammaire.
**Complexité.** `O(P)` plus l'encodage.
**Exemple exécuté.** JSON de démonstration → `280` octets; aller-retour →
`True`.
**Limite.** Suit le schéma de `RegularGrammar`, pas une syntaxe de grammaire
arbitraire.

### 6.11 `execute_operation`

**Principe.** Résout une opération cataloguée, vérifie la compatibilité des
arguments, puis appelle l'API publique validée.
**Complexité.** Celle de l'algorithme sélectionné.
**Exemple exécuté.** `execute_operation(dfa, 'is_complete').value` → `True`.
**Limite.** L'interface n'expose que les entrées compatibles du catalogue
(61 opérations testées).

### 6.12 `simulate_word`

**Principe.** Fournit le résultat d'acceptation et les configurations de
simulation pour un mot.
**Complexité.** DFA `O(n)`; NFA dépend des configurations actives.
**Exemple exécuté.** `simulate_word(dfa, 'aab').accepted` → `True`.
**Limite.** L'affichage pas à pas est une fonctionnalité de l'application;
le service lui-même ne crée pas d'interface.

### 6.13 `compare_automata`

**Principe.** Compare les langages, teste l'isomorphisme et retourne le plus
court contre-exemple si les langages diffèrent.
**Complexité.** Recherche produit DFA `O(R|Σ|)` après normalisation.
**Exemple exécuté.** Comparaison de `dfa` et `other_dfa` → équivalents `False`,
contre-exemple `''`.
**Limite.** Les deux automates doivent déclarer le même alphabet.

### 6.14 `render_svg`

**Principe.** Service d'affichage SVG de l'automate, avec états de simulation
éventuellement surlignés.
**Complexité.** Complexité du rendu Graphviz.
**Exemple exécuté.** SVG de l'automate de démonstration → `3478` caractères.
**Limite.** Dépend de Graphviz installé localement.

### 6.15 Éditeur visuel FastAPI

**Principe.** Application web locale pour dessiner, valider, simuler, comparer
et transformer les automates, avec une palette filtrée sur le catalogue validé.
**Complexité.** Celle du service appelé; le navigateur sert uniquement les
fichiers statiques et appelle l'API FastAPI.
**Exemple exécuté.** Le catalogue expose `8` familles et `61` opérations;
commande de lancement : `python -m uvicorn app.server:app --reload`.
**Limite.** Une installation locale de Graphviz est nécessaire pour les
images. Les erreurs de saisie sont présentées dans l'interface sans traceback.

# 7. Résultats de validation

Les nombres ci-dessous sont ceux consignés dans `STATUS.md` après l'audit :

- `python -m pytest` : 639 tests réussis, avec les parcours Playwright.
- `python -m pytest --doctest-modules` : 715 tests réussis.
- `python -m ruff check automata_extensions tests app` : réussi.
- Couverture Python : 96 % pour `automata_extensions`, 87 % pour `app` et
  93 % au total.
- La suite émet deux avertissements non bloquants, détaillés dans `README.md`.
- Les conversions regex et automates sont vérifiées par force brute jusqu'à
  longueur six; les algorithmes indiqués dans `STATUS.md` ont aussi des
  comparaisons différentielles sur 200 entrées aléatoires.
- Le rendu Graphviz, les services JSON et les parcours Playwright de l'éditeur
  disposent de tests dédiés. Ils ne sont pas présentés comme des algorithmes de
  langage testés par oracle aléatoire.

La génération PDF n'a pas été vérifiée dans l'environnement de rédaction :
Pandoc et XeLaTeX n'y sont pas installés. Pour compiler après installation de
Pandoc et d'un moteur LaTeX :

```shell
pandoc docs/documentation.md --pdf-engine=xelatex -o docs/documentation.pdf
```
