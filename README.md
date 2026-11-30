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
