# automata-extensions

Extensions for the locally vendored [automata-lib 9.2.0](https://github.com/caleb531/automata).
The original library is kept unchanged in `automata/`; project code belongs in
`automata_extensions/`.

## Installation

```shell
python -m pip install -e .
python -m pytest
```

The package exposes `ExtendedFA`, `ExtendedDFA`, `ExtendedNFA`, and
`ExtendedGNFA`. Their existing automata-lib behavior is inherited; additional
algorithms will be added only with focused tests and oracle validation.

The analysis mixin provides iterative and recursive DFS, BFS, accessible and
coaccessible/useful-state queries, trimming, induced subautomata, Tarjan
components, cycle detection, emptiness/finiteness checks, acceptance, and
execution traces. Graph analysis includes GNFAs; input acceptance and traces
apply to DFAs and NFAs only. `predecessor_states(state)` reports immediate
incoming states; the existing `DFA.predecessors(word)` remains unchanged and
continues to enumerate lexicographically preceding words.

Python cannot linearize `ExtendedDFA(ExtendedFA, DFA)` because both branches
place their shared `FA` base in conflicting orders. The extended concrete
classes therefore put the corresponding automata-lib class first
(`ExtendedDFA(DFA, ExtendedFA)`, likewise for NFA and GNFA); this preserves
both inheritance branches and gives a valid method resolution order.

## Regular-expression conversions

`regex_to_nfa` (also available as `ExtendedNFA.from_regex`) constructs a
Thompson NFA using automata-lib's regex parser. `nfa_to_dfa` performs
epsilon-aware subset construction. For a DFA, `to_regex()` uses GNFA state
elimination and `to_regex_arden()` solves the state equations with Arden's
lemma; both return `None` for the empty language.

`regex_to_dfa_by_derivatives` constructs a complete DFA using Brzozowski
derivatives. It supports literals, escapes, character classes, wildcards,
union, intersection, shuffle, concatenation, grouping, and the `*`, `+`, and
`?` operators. Bounded repetition is not supported by this conversion.
LOT 4 conversion tests compare languages by enumerating every word through
length six.

## LOT 5: grammar and algebraic constructions

The work is ordered by implementation difficulty: (1) DFA/NFA and regular
grammar conversions, (2) regular-grammar derivation trees, (3) residual
automata, (4) general rational-equation systems and automata morphisms, and
(5) syntactic monoids. The first three are exposed and tested. DFA state
equations solved by Arden's lemma were already implemented in LOT 4; no
generic equation-system solver is exposed. Morphisms and syntactic monoids
remain unimplemented rather than exposing unvalidated APIs.

Regular grammars use `Nonterminal` objects, single-character terminal strings,
and productions of the forms `A -> aB`, `A -> a`, and `A -> epsilon`.
`ExtendedDFA` and `ExtendedNFA` provide `to_regular_grammar()`, while
`ExtendedNFA.from_regular_grammar(grammar)` converts in the other direction.
`RegularGrammar.derivation_trees(word)` returns every derivation tree for the
word. `residual_automaton()` returns a complete minimal DFA equivalent to a
DFA, NFA, or GNFA.

## Visualisation et application locale

Les automates étendus exposent `graph()` (Graphviz), `dot()`, `svg()`, `png()`,
`pdf()` et `tikz()`. Les exports SVG, PNG et PDF nécessitent l'exécutable
Graphviz (`dot`) installé sur la machine, en plus du paquet Python `graphviz`.

L'interface Streamlit permet de charger les exemples ou un automate JSON,
d'exécuter les algorithmes validés, de comparer deux automates et de simuler
un mot pas à pas. Depuis la racine du projet :

```shell
python -m pip install -e .
streamlit run app/main.py
```

Le format JSON utilise `type` (`DFA`, `NFA` ou `GNFA`), `states`,
`input_symbols`, `initial_state`, `transitions`, puis `final_states` (DFA/NFA)
ou `final_state` (GNFA). Pour un NFA, chaque destination est une liste et la
chaîne vide `""` représente une transition epsilon. Les grammaires régulières
de l'onglet correspondant sont importées/exportées en JSON; un non-terminal
dans une production est encodé sous la forme `{"nonterminal": "A"}`.
