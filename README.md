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
