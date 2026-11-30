"""Conversions, products, and language operations for finite automata."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Hashable
from typing import TYPE_CHECKING

import networkx as nx
from typing_extensions import Self

from automata.fa.fa import FA

if TYPE_CHECKING:
    from automata.fa.dfa import DFA
    from automata.fa.nfa import NFA
    from automata_extensions.fa.dfa import ExtendedDFA
    from automata_extensions.fa.nfa import ExtendedNFA


def _require_same_alphabet(first: FA, second: FA) -> None:
    """Validate an automaton operand and require exactly matching alphabets."""
    if not isinstance(second, FA):
        raise TypeError("other must be a finite automaton")
    if first.input_symbols != second.input_symbols:
        raise ValueError(
            "automata must have identical input alphabets: "
            f"{set(first.input_symbols)!r} != {set(second.input_symbols)!r}"
        )


def _as_nfa(automaton: FA) -> NFA:
    """Return a fresh base NFA equivalent to a DFA, NFA, or GNFA."""
    from automata.fa.dfa import DFA
    from automata.fa.gnfa import GNFA
    from automata.fa.nfa import NFA

    if isinstance(automaton, NFA):
        return NFA(
            states=automaton.states,
            input_symbols=automaton.input_symbols,
            transitions=automaton.transitions,
            initial_state=automaton.initial_state,
            final_states=automaton.final_states,
        )
    if isinstance(automaton, DFA):
        return NFA.from_dfa(automaton)
    if isinstance(automaton, GNFA):
        marker = object()
        states: set[Hashable] = set(automaton.states)
        transitions: dict[Hashable, dict[str, set[Hashable]]] = {
            state: {} for state in automaton.states
        }

        def add_transition(
            source: Hashable, symbol: str, destination: Hashable
        ) -> None:
            transitions.setdefault(source, {}).setdefault(symbol, set()).add(
                destination
            )

        for source, paths in automaton.transitions.items():
            for destination, expression in paths.items():
                if expression is None:
                    continue
                fragment = NFA.from_regex(
                    expression, input_symbols=automaton.input_symbols
                )
                renamed = {
                    state: (marker, source, destination, index, state)
                    for index, state in enumerate(fragment.states)
                }
                states.update(renamed.values())
                for fragment_source, fragment_paths in fragment.transitions.items():
                    for symbol, fragment_destinations in fragment_paths.items():
                        for fragment_destination in fragment_destinations:
                            add_transition(
                                renamed[fragment_source],
                                symbol,
                                renamed[fragment_destination],
                            )
                add_transition(
                    source, "", renamed[fragment.initial_state]
                )
                for final_state in fragment.final_states:
                    add_transition(renamed[final_state], "", destination)

        return NFA(
            states=states,
            input_symbols=automaton.input_symbols,
            transitions=transitions,
            initial_state=automaton.initial_state,
            final_states={automaton.final_state},
        )
    raise TypeError("expected a DFA, NFA, or GNFA")


def _as_complete_dfa(automaton: FA) -> ExtendedDFA:
    """Return a fresh, complete ExtendedDFA equivalent to the input."""
    from automata.fa.dfa import DFA
    from automata.fa.gnfa import GNFA
    from automata.fa.nfa import NFA
    from automata_extensions.fa.dfa import ExtendedDFA

    if isinstance(automaton, DFA):
        result = ExtendedDFA(
            states=automaton.states,
            input_symbols=automaton.input_symbols,
            transitions=automaton.transitions,
            initial_state=automaton.initial_state,
            final_states=automaton.final_states,
            allow_partial=automaton.allow_partial,
        )
    elif isinstance(automaton, NFA):
        result = ExtendedDFA.from_nfa(_as_nfa(automaton))
    elif isinstance(automaton, GNFA):
        nfa = _as_nfa(automaton)
        result = ExtendedDFA.from_nfa(nfa)
    else:
        raise TypeError("expected a DFA, NFA, or GNFA")
    return result.to_complete()


def _product_witness(
    left: DFA,
    right: DFA,
    accepting_condition: Callable[[bool, bool], bool],
) -> str | None:
    """Find a shortest word accepted by a predicate over product states."""
    initial_pair = (left.initial_state, right.initial_state)
    parents: dict[
        tuple[Hashable, Hashable],
        tuple[tuple[Hashable, Hashable], str] | None,
    ] = {initial_pair: None}
    pending = deque([initial_pair])
    while pending:
        left_state, right_state = pending.popleft()
        pair = (left_state, right_state)
        if accepting_condition(
            left_state in left.final_states,
            right_state in right.final_states,
        ):
            reversed_word: list[str] = []
            while parents[pair] is not None:
                previous_pair, symbol = parents[pair]
                reversed_word.append(symbol)
                pair = previous_pair
            return "".join(reversed(reversed_word))

        for symbol in sorted(left.input_symbols):
            next_pair = (
                left.transitions[left_state][symbol],
                right.transitions[right_state][symbol],
            )
            if next_pair not in parents:
                parents[next_pair] = (pair, symbol)
                pending.append(next_pair)
    return None


def _labelled_graph(automaton: FA) -> nx.DiGraph:
    """Build a directed graph carrying initial, final, and transition labels."""
    graph = nx.DiGraph()
    graph.add_nodes_from(
        (
            state,
            {
                "initial": state == automaton.initial_state,
                "final": state in automaton.final_states,
            },
        )
        for state in automaton.states
    )
    labels: dict[tuple[Hashable, Hashable], set[str]] = {}
    for source, target, symbol in automaton.iter_transitions():
        labels.setdefault((source, target), set()).add(symbol)
    graph.add_edges_from(
        (source, target, {"labels": frozenset(edge_labels)})
        for (source, target), edge_labels in labels.items()
    )
    return graph


def _example_partial_dfa() -> ExtendedDFA:
    """Create the partial DFA used in conversion doctests."""
    from automata_extensions import ExtendedDFA

    return ExtendedDFA(
        states=frozenset({"start", "final"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={"start": {"a": "final"}, "final": {"a": "final"}},
        initial_state="start",
        final_states=frozenset({"final"}),
        allow_partial=True,
    )


class ConversionMixin:
    """Mixin providing stateless conversions and language operations."""

    def is_complete(self) -> bool:
        """Return whether every state has a transition for each input symbol.

        For an NFA, each state/symbol pair must have at least one destination.
        GNFAs have regex-labelled edges rather than input-symbol transitions.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True when the automaton has no missing input transitions.

        Raises
        ------
        TypeError
            If called on a GNFA.

        Complexity
        ----------
        O(V * |Sigma|) time and O(1) additional space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.2.

        Examples
        --------
        >>> _example_partial_dfa().is_complete()
        False
        """
        if hasattr(self, "final_state"):
            raise TypeError("completeness is not defined for GNFA transitions")
        if hasattr(self, "allow_partial"):
            return all(
                symbol in self.transitions[state]
                for state in self.states
                for symbol in self.input_symbols
            )
        for state in self.states:
            paths = self.transitions[state]
            for symbol in self.input_symbols:
                if not paths.get(symbol):
                    return False
        return True

    def residual_automaton(self) -> ExtendedDFA:
        """Return the complete minimal DFA of the automaton's residuals.

        The input is converted to a complete DFA and minimized. The minimized
        result is completed again because DFA minimization may omit its sink.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedDFA
            A complete minimal DFA equivalent to this automaton.

        Raises
        ------
        TypeError
            If the automaton type cannot be converted to a DFA.

        Complexity
        ----------
        Exponential in the NFA state count for subset construction, followed
        by DFA minimization.

        References
        ----------
        Myhill, Finite automata and the representation of events, 1957;
        Nerode, Linear automaton transformations, 1958.

        Examples
        --------
        >>> residuals = _example_partial_dfa().residual_automaton()
        >>> residuals.is_complete() and residuals.is_minimal()
        True
        """
        return _as_complete_dfa(self).minimize().complete()

    def complete(self, trap_state: Hashable | None = None) -> Self:
        """Return a new automaton with all input transitions defined.

        DFA completion delegates to automata-lib. NFA completion adds a
        nonfinal sink for missing transitions without changing its language.

        Parameters
        ----------
        trap_state : Hashable, optional
            Name for an added sink state. If omitted, an unused negative
            integer is selected when an NFA needs a sink.

        Returns
        -------
        Self
            A complete automaton of the same deterministic or nondeterministic
            type.

        Raises
        ------
        TypeError
            If called on a GNFA.
        ValueError
            If the requested trap-state name already exists.

        Complexity
        ----------
        O(V * |Sigma| + E) time and O(V * |Sigma|) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.2.

        Examples
        --------
        >>> _example_partial_dfa().complete().is_complete()
        True
        """
        if hasattr(self, "final_state"):
            raise TypeError("GNFA transitions cannot be completed")
        if hasattr(self, "allow_partial"):
            return self.to_complete(trap_state=trap_state)

        missing = any(
            not self.transitions[state].get(symbol)
            for state in self.states
            for symbol in self.input_symbols
        )
        if not missing:
            return type(self)(
                states=self.states,
                input_symbols=self.input_symbols,
                transitions=self.transitions,
                initial_state=self.initial_state,
                final_states=self.final_states,
            )

        if trap_state is None:
            trap_state = -1
            while trap_state in self.states:
                trap_state -= 1
        elif trap_state in self.states:
            raise ValueError(f"trap state {trap_state!r} already exists")

        transitions = {
            state: {
                symbol: set(destinations)
                for symbol, destinations in self.transitions[state].items()
            }
            for state in self.states
        }
        for state in self.states:
            for symbol in self.input_symbols:
                if not transitions[state].get(symbol):
                    transitions[state][symbol] = {trap_state}
        transitions[trap_state] = {
            symbol: {trap_state} for symbol in self.input_symbols
        }
        return type(self)(
            states=self.states | {trap_state},
            input_symbols=self.input_symbols,
            transitions=transitions,
            initial_state=self.initial_state,
            final_states=self.final_states,
        )

    def cartesian_product(
        self,
        other: FA,
        final_state_predicate: Callable[[bool, bool], bool],
    ) -> ExtendedDFA:
        """Build a complete DFA from reachable pairs of component states.

        Product states are explored lazily with a queue; unreachable pairs are
        never generated or stored. Both operands may be DFAs, NFAs, or GNFAs.

        Parameters
        ----------
        other : FA
            Second automaton, with the same input alphabet.
        final_state_predicate : Callable[[bool, bool], bool]
            Predicate applied to each component's final-state membership.

        Returns
        -------
        ExtendedDFA
            Complete product DFA whose states are pairs of converted states.

        Raises
        ------
        TypeError
            If an operand is not a supported finite automaton.
        ValueError
            If the operand alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and space, where R is the number of reachable
        product states.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.1.

        Examples
        --------
        >>> product = _example_partial_dfa().cartesian_product(
        ...     _example_partial_dfa(), lambda left, right: left and right
        ... )
        >>> product.accepts("a")
        True
        """
        _require_same_alphabet(self, other)
        left = _as_complete_dfa(self)
        right = _as_complete_dfa(other)
        initial_pair = (left.initial_state, right.initial_state)
        states = {initial_pair}
        final_states: set[tuple[Hashable, Hashable]] = set()
        transitions: dict[
            tuple[Hashable, Hashable], dict[str, tuple[Hashable, Hashable]]
        ] = {}
        pending = deque([initial_pair])
        symbols = sorted(left.input_symbols)

        while pending:
            pair = pending.popleft()
            left_state, right_state = pair
            if final_state_predicate(
                left_state in left.final_states,
                right_state in right.final_states,
            ):
                final_states.add(pair)
            paths: dict[str, tuple[Hashable, Hashable]] = {}
            for symbol in symbols:
                target = (
                    left.transitions[left_state][symbol],
                    right.transitions[right_state][symbol],
                )
                paths[symbol] = target
                if target not in states:
                    states.add(target)
                    pending.append(target)
            transitions[pair] = paths

        from automata_extensions.fa.dfa import ExtendedDFA

        return ExtendedDFA(
            states=frozenset(states),
            input_symbols=left.input_symbols,
            transitions=transitions,
            initial_state=initial_pair,
            final_states=frozenset(final_states),
        )

    def complement(
        self, *, retain_names: bool = False, minify: bool = True
    ) -> ExtendedDFA:
        """Return a DFA accepting the complement over this automaton's alphabet.

        NFA and GNFA operands are determinized first. The resulting DFA is
        completed before its accepting states are complemented.

        Parameters
        ----------
        retain_names : bool, default: False
            Whether the underlying DFA minimization retains state names.
        minify : bool, default: True
            Whether to minimize the complemented DFA.

        Returns
        -------
        ExtendedDFA
            A complete DFA accepting the complement language.

        Complexity
        ----------
        Conversion-dependent; DFA complementation is O(V * |Sigma|).

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.2.

        Examples
        --------
        >>> _example_partial_dfa().complement().is_complete()
        True
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        complete_dfa = _as_complete_dfa(self)
        return ExtendedDFA.complement(
            complete_dfa, retain_names=retain_names, minify=minify
        )

    def difference(
        self,
        other: FA,
        *,
        retain_names: bool = False,
        minify: bool = True,
    ) -> ExtendedDFA:
        """Return the language difference ``self \\ other`` as a DFA.

        Parameters
        ----------
        other : FA
            Automaton whose language is removed.
        retain_names : bool, default: False
            Whether to retain names through DFA minimization.
        minify : bool, default: True
            Whether to minimize the result.

        Returns
        -------
        ExtendedDFA
            A DFA accepting words in this language but not ``other``.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and O(R * |Sigma|) space for reachable product
        states.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.1.

        Examples
        --------
        >>> _example_partial_dfa().difference(_example_partial_dfa()).is_empty()
        True
        """
        _require_same_alphabet(self, other)
        left = _as_complete_dfa(self)
        right = _as_complete_dfa(other)
        return left.difference(
            right, retain_names=retain_names, minify=minify
        )

    def is_subset(self, other: FA) -> bool:
        """Return whether this automaton's language is a subset of ``other``.

        Parameters
        ----------
        other : FA
            Automaton whose language is the proposed superset.

        Returns
        -------
        bool
            True when every word accepted here is accepted by ``other``.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and O(R) space for reachable product states.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.1.

        Examples
        --------
        >>> _example_partial_dfa().is_subset(_example_partial_dfa())
        True
        """
        _require_same_alphabet(self, other)
        left = _as_complete_dfa(self)
        right = _as_complete_dfa(other)
        return _product_witness(
            left,
            right,
            lambda left_final, right_final: left_final and not right_final,
        ) is None

    def is_equivalent(self, other: FA) -> bool:
        """Return whether two automata accept exactly the same language.

        Parameters
        ----------
        other : FA
            Automaton to compare with this one.

        Returns
        -------
        bool
            True when the accepted languages are equal.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and O(R) space for reachable product states.

        References
        ----------
        Hopcroft and Karp, An n log n algorithm for deciding equivalence of
        finite automata, 1971.

        Examples
        --------
        >>> _example_partial_dfa().is_equivalent(_example_partial_dfa())
        True
        """
        return self.counterexample(other) is None

    def is_isomorphic(self, other: FA) -> bool:
        """Return whether automata are structurally isomorphic.

        Isomorphism preserves the initial state, final states, and each
        transition label, but may rename states.

        Parameters
        ----------
        other : FA
            Automaton to compare with this one.

        Returns
        -------
        bool
            True when a label-preserving state bijection exists.

        Raises
        ------
        TypeError
            If ``other`` is not a finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        Exponential in the worst case; uses directed graph isomorphism.

        References
        ----------
        Ullmann, An Algorithm for Subgraph Isomorphism, 1976.

        Examples
        --------
        >>> _example_partial_dfa().is_isomorphic(_example_partial_dfa())
        True
        """
        _require_same_alphabet(self, other)
        matcher = nx.algorithms.isomorphism.DiGraphMatcher(
            _labelled_graph(self),
            _labelled_graph(other),
            node_match=lambda left, right: left == right,
            edge_match=lambda left, right: left["labels"] == right["labels"],
        )
        return matcher.is_isomorphic()

    def is_universal(self) -> bool:
        """Return whether this automaton accepts every word over its alphabet.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True when its language is the full ``input_symbols*`` language.

        Complexity
        ----------
        Conversion-dependent; O(V * |Sigma|) for a DFA.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.2.

        Examples
        --------
        >>> _example_partial_dfa().is_universal()
        False
        """
        return self.complement().is_empty()

    def is_deterministic(self) -> bool:
        """Return whether transitions define a deterministic automaton.

        A DFA is deterministic even when partial. An NFA is deterministic only
        when it has no epsilon transitions and at most one destination per
        state and symbol; GNFAs are not input-reading automata.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if the automaton is deterministic.

        Complexity
        ----------
        O(E) time and O(1) additional space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.2.

        Examples
        --------
        >>> _example_partial_dfa().is_deterministic()
        True
        """
        if hasattr(self, "final_state"):
            return False
        if hasattr(self, "allow_partial"):
            return True
        return all(
            not paths.get("") and all(len(targets) <= 1 for targets in paths.values())
            for paths in self.transitions.values()
        )

    def reverse(self) -> ExtendedNFA:
        """Return an NFA accepting the reversals of this language's words.

        DFAs and GNFAs are converted to an NFA before using automata-lib's
        reverse operation.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedNFA
            An NFA accepting the reversed language.

        Raises
        ------
        TypeError
            If this object is not a supported finite automaton.

        Complexity
        ----------
        O(V + E) time and space after conversion.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.3.

        Examples
        --------
        >>> _example_partial_dfa().reverse().accepts("a")
        True
        """
        from automata_extensions.fa.nfa import ExtendedNFA

        nfa = _as_nfa(self)
        extended_nfa = ExtendedNFA(
            states=nfa.states,
            input_symbols=nfa.input_symbols,
            transitions=nfa.transitions,
            initial_state=nfa.initial_state,
            final_states=nfa.final_states,
        )
        return extended_nfa.reverse()

    def brzozowski_minimize(self) -> ExtendedDFA:
        """Minimize the language using reverse-determinize twice.

        Each reverse is represented as an NFA; subset construction after each
        reversal produces the next DFA.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedDFA
            A minimal DFA accepting the same language.

        Complexity
        ----------
        Exponential in the worst case due to subset construction.

        References
        ----------
        Brzozowski, Canonical regular expressions and minimal state graphs
        for definite events, 1962.

        Examples
        --------
        >>> _example_partial_dfa().brzozowski_minimize().is_minimal()
        True
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        first_determinization = ExtendedDFA.from_nfa(self.reverse())
        second_reversal = first_determinization.reverse()
        return ExtendedDFA.from_nfa(second_reversal)

    def is_prefix_closed(self) -> bool:
        """Return whether every prefix of every accepted word is accepted.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True when the language is prefix-closed; the empty language is
            considered prefix-closed.

        Complexity
        ----------
        Conversion-dependent; O(V + E) after determinization.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> _example_partial_dfa().is_prefix_closed()
        False
        """
        deterministic = _as_complete_dfa(self)
        return deterministic.useful_states() <= deterministic.final_states

    def largest_prefix_closed_sublanguage(self) -> ExtendedDFA:
        """Return a DFA for the largest prefix-closed sublanguage.

        A word is retained precisely when every one of its prefixes,
        including the empty word, belongs to the original language.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedDFA
            A DFA accepting the largest prefix-closed subset of the language.

        Complexity
        ----------
        O(V * |Sigma|) time and space after determinization.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

        Examples
        --------
        >>> sublanguage = _example_partial_dfa().largest_prefix_closed_sublanguage()
        >>> sublanguage.is_prefix_closed()
        True
        """
        deterministic = _as_complete_dfa(self)
        initial_pair = (
            deterministic.initial_state,
            deterministic.initial_state in deterministic.final_states,
        )
        states = {initial_pair}
        final_states: set[tuple[Hashable, bool]] = set()
        transitions: dict[tuple[Hashable, bool], dict[str, tuple[Hashable, bool]]] = {}
        pending = deque([initial_pair])
        symbols = sorted(deterministic.input_symbols)

        while pending:
            state, prefixes_accepted = pending.popleft()
            pair = (state, prefixes_accepted)
            if prefixes_accepted and state in deterministic.final_states:
                final_states.add(pair)
            paths: dict[str, tuple[Hashable, bool]] = {}
            for symbol in symbols:
                target = deterministic.transitions[state][symbol]
                target_pair = (
                    target,
                    prefixes_accepted and target in deterministic.final_states,
                )
                paths[symbol] = target_pair
                if target_pair not in states:
                    states.add(target_pair)
                    pending.append(target_pair)
            transitions[pair] = paths

        from automata_extensions.fa.dfa import ExtendedDFA

        return ExtendedDFA(
            states=frozenset(states),
            input_symbols=deterministic.input_symbols,
            transitions=transitions,
            initial_state=initial_pair,
            final_states=frozenset(final_states),
        )

    def counterexample(self, other: FA) -> str | None:
        """Return a shortest word distinguishing two automata, if one exists.

        The breadth-first product search explores states lazily and orders
        symbols lexicographically, so the returned witness is shortest and,
        among shortest words, lexicographically first.

        Parameters
        ----------
        other : FA
            Second automaton to compare.

        Returns
        -------
        str or None
            A word accepted by exactly one automaton, or None if equivalent.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and O(R) space for reachable product states.

        References
        ----------
        Hopcroft and Karp, An n log n algorithm for deciding equivalence of
        finite automata, 1971.

        Examples
        --------
        >>> _example_partial_dfa().counterexample(
        ...     _example_partial_dfa().complement()
        ... )
        ''
        """
        _require_same_alphabet(self, other)
        left = _as_complete_dfa(self)
        right = _as_complete_dfa(other)
        return _product_witness(
            left,
            right,
            lambda left_final, right_final: left_final != right_final,
        )
