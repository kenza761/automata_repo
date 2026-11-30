"""Regular grammars and their finite-automaton representations."""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass
from functools import cache
from typing import TypeAlias

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA


@dataclass(frozen=True, order=True)
class Nonterminal:
    """A nonterminal symbol, kept distinct from terminal strings."""

    name: str

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("a nonterminal name must be a non-empty string")


GrammarSymbol: TypeAlias = str | Nonterminal
Production: TypeAlias = tuple[Nonterminal, tuple[GrammarSymbol, ...]]


@dataclass(frozen=True)
class DerivationTree:
    """One finite derivation of a regular grammar."""

    nonterminal: Nonterminal
    production: tuple[GrammarSymbol, ...]
    children: tuple[str | DerivationTree, ...]


@dataclass(frozen=True)
class RegularGrammar:
    """A right-linear grammar with terminal, terminal-plus-nonterminal,
    or epsilon rules.

    Parameters
    ----------
    nonterminals : frozenset of Nonterminal
        All nonterminal symbols in the grammar.
    terminals : frozenset of str
        Single-character terminal symbols.
    start_symbol : Nonterminal
        Initial nonterminal.
    productions : frozenset of Production
        Rules ``A -> aB``, ``A -> a``, or ``A -> epsilon``.

    Raises
    ------
    ValueError
        If the symbols or productions do not form a right-linear grammar.

    Examples
    --------
    >>> start = Nonterminal("S")
    >>> grammar = RegularGrammar(
    ...     frozenset({start}), frozenset({"a"}), start,
    ...     frozenset({(start, ("a", start)), (start, ())}),
    ... )
    >>> len(grammar.derivation_trees("aa"))
    1
    """

    nonterminals: frozenset[Nonterminal]
    terminals: frozenset[str]
    start_symbol: Nonterminal
    productions: frozenset[Production]

    def __post_init__(self) -> None:
        object.__setattr__(self, "nonterminals", frozenset(self.nonterminals))
        object.__setattr__(self, "terminals", frozenset(self.terminals))
        normalized_productions = frozenset(
            (left, tuple(right)) for left, right in self.productions
        )
        object.__setattr__(self, "productions", normalized_productions)

        if not all(isinstance(item, Nonterminal) for item in self.nonterminals):
            raise ValueError("nonterminals must be Nonterminal values")
        if self.start_symbol not in self.nonterminals:
            raise ValueError("the start symbol must be a declared nonterminal")
        if any(
            not isinstance(symbol, str) or len(symbol) != 1
            for symbol in self.terminals
        ):
            raise ValueError("regular grammar terminals must be single characters")

        for left, right in self.productions:
            if left not in self.nonterminals:
                raise ValueError("a production uses an undeclared nonterminal")
            if not right:
                continue
            if len(right) == 1:
                if not isinstance(right[0], str) or right[0] not in self.terminals:
                    raise ValueError(
                        "rules must have the form A -> aB, A -> a, or A -> epsilon"
                    )
                continue
            if (
                len(right) == 2
                and isinstance(right[0], str)
                and right[0] in self.terminals
                and isinstance(right[1], Nonterminal)
                and right[1] in self.nonterminals
            ):
                continue
            raise ValueError(
                "rules must have the form A -> aB, A -> a, or A -> epsilon"
            )

    def derivation_trees(self, word: str) -> tuple[DerivationTree, ...]:
        """Return all leftmost derivation trees that yield ``word``.

        Parameters
        ----------
        word : str
            Word to derive, including the empty word.

        Returns
        -------
        tuple of DerivationTree
            Every derivation of the word; empty when none exists.

        Raises
        ------
        TypeError
            If ``word`` is not a string.

        Complexity
        ----------
        O(P * n + T) time, where P is the number of productions, n is the
        word length, and T is the total size of returned trees.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, regular grammars chapter.

        Examples
        --------
        >>> start = Nonterminal("S")
        >>> grammar = RegularGrammar(
        ...     frozenset({start}), frozenset({"a"}), start,
        ...     frozenset({(start, ("a", start)), (start, ())}),
        ... )
        >>> len(grammar.derivation_trees("aa"))
        1
        """
        if not isinstance(word, str):
            raise TypeError("word must be a string")
        if any(symbol not in self.terminals for symbol in word):
            return ()

        rules: dict[Nonterminal, list[tuple[GrammarSymbol, ...]]] = {
            nonterminal: [] for nonterminal in self.nonterminals
        }
        for left, right in self.productions:
            rules[left].append(right)
        for alternatives in rules.values():
            alternatives.sort(key=repr)

        @cache
        def expand(
            nonterminal: Nonterminal, position: int
        ) -> tuple[DerivationTree, ...]:
            trees: list[DerivationTree] = []
            for production in rules[nonterminal]:
                if not production:
                    if position == len(word):
                        trees.append(DerivationTree(nonterminal, production, ()))
                    continue
                terminal = production[0]
                if position == len(word) or word[position] != terminal:
                    continue
                if len(production) == 1:
                    if position + 1 == len(word):
                        trees.append(
                            DerivationTree(
                                nonterminal, production, (terminal,)
                            )
                        )
                    continue
                next_nonterminal = production[1]
                for subtree in expand(next_nonterminal, position + 1):
                    trees.append(
                        DerivationTree(
                            nonterminal, production, (terminal, subtree)
                        )
                    )
            return tuple(trees)

        return expand(self.start_symbol, 0)


@dataclass(frozen=True)
class _TerminalSink:
    """Private final state used for terminal-only grammar productions."""


def _regular_grammar_nfa_components(
    grammar: RegularGrammar,
) -> tuple[
    frozenset[Hashable],
    frozenset[str],
    dict[Hashable, dict[str, set[Hashable]]],
    Nonterminal,
    frozenset[Hashable],
]:
    """Convert productions to NFA states, transitions, and final states."""
    if not isinstance(grammar, RegularGrammar):
        raise TypeError("grammar must be a RegularGrammar")

    sink = _TerminalSink()
    has_terminal_rule = any(
        len(right) == 1 for _, right in grammar.productions
    )
    states: set[Hashable] = set(grammar.nonterminals)
    if has_terminal_rule:
        states.add(sink)

    transitions: dict[Hashable, dict[str, set[Hashable]]] = {
        state: {} for state in states
    }
    final_states: set[Hashable] = set()
    if has_terminal_rule:
        final_states.add(sink)

    for left, right in grammar.productions:
        if not right:
            final_states.add(left)
            continue
        terminal = right[0]
        destination = sink if len(right) == 1 else right[1]
        transitions[left].setdefault(terminal, set()).add(destination)

    return (
        frozenset(states),
        grammar.terminals,
        transitions,
        grammar.start_symbol,
        frozenset(final_states),
    )


class GrammaireMixin:
    """Mixin providing stateless regular-grammar conversions."""

    def to_regular_grammar(self) -> RegularGrammar:
        """Return an equivalent right-linear grammar for a DFA or NFA.

        Epsilon transitions in an NFA are eliminated on a fresh automaton
        before one production is emitted for each labelled transition.

        Parameters
        ----------
        None

        Returns
        -------
        RegularGrammar
            Grammar generating the automaton's language.

        Raises
        ------
        TypeError
            If called on a GNFA or a non-finite-automaton object.
        ValueError
            If an alphabet symbol is not a single character.

        Complexity
        ----------
        O(V + E) time and space after epsilon elimination.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, regular grammars chapter.

        Examples
        --------
        >>> from automata_extensions.fa import ExtendedDFA
        >>> dfa = ExtendedDFA(
        ...     states=frozenset({"start", "final"}),
        ...     input_symbols=frozenset({"a", "b"}),
        ...     transitions={"start": {"a": "final"}, "final": {"a": "final"}},
        ...     initial_state="start",
        ...     final_states=frozenset({"final"}),
        ...     allow_partial=True,
        ... )
        >>> len(dfa.to_regular_grammar().productions)
        3
        """
        if not isinstance(self, (DFA, NFA)):
            raise TypeError("regular grammars can be built from DFAs and NFAs")

        automaton = self.eliminate_lambda() if isinstance(self, NFA) else self
        alphabet = frozenset(automaton.input_symbols)
        if any(
            not isinstance(symbol, str) or len(symbol) != 1
            for symbol in alphabet
        ):
            raise ValueError(
                "regular grammar conversion requires single-character symbols"
            )

        ordered_states = sorted(
            automaton.states,
            key=lambda state: (type(state).__qualname__, repr(state)),
        )
        nonterminal_for = {
            state: Nonterminal(f"Q{index}")
            for index, state in enumerate(ordered_states)
        }
        productions: set[Production] = set()
        for state in ordered_states:
            left = nonterminal_for[state]
            if state in automaton.final_states:
                productions.add((left, ()))
            for symbol, destinations in automaton.transitions[state].items():
                if isinstance(automaton, DFA):
                    targets = (destinations,)
                else:
                    targets = destinations
                for destination in targets:
                    productions.add(
                        (left, (symbol, nonterminal_for[destination]))
                    )

        return RegularGrammar(
            nonterminals=frozenset(nonterminal_for.values()),
            terminals=alphabet,
            start_symbol=nonterminal_for[automaton.initial_state],
            productions=frozenset(productions),
        )
