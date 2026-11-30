"""Extended deterministic finite automata."""

from collections.abc import Hashable
from itertools import combinations

from automata.fa.dfa import DFA
from automata.fa.fa import FA

from .base import ExtendedFA
from .mixins.conversions import (
    _as_complete_dfa,
    _require_same_alphabet,
)


class ExtendedDFA(DFA, ExtendedFA):
    """A DFA with the shared extension mixins.

    DFA must precede ExtendedFA here so Python can consistently linearize
    their shared FA base class.
    """

    def complement(
        self, *, retain_names: bool = False, minify: bool = True
    ) -> "ExtendedDFA":
        """Return a DFA for the complement after explicitly completing this DFA.

        Parameters
        ----------
        retain_names : bool, default: False
            Whether to retain names through minimization.
        minify : bool, default: True
            Whether to minimize the complemented DFA.

        Returns
        -------
        ExtendedDFA
            A complete DFA accepting the complement language.

        Complexity
        ----------
        O(V * |Sigma|) time for completion and minimization.

        References
        ----------
        The automata-lib ``DFA.complement`` implementation.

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
        >>> dfa.complement().is_complete()
        True
        """
        completed = self.to_complete()
        return DFA.complement(
            completed, retain_names=retain_names, minify=minify
        )

    def union(
        self,
        other: FA,
        *,
        retain_names: bool = False,
        minify: bool = True,
    ) -> "ExtendedDFA":
        """Return a DFA accepting the union of two automata's languages.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.
        retain_names : bool, default: False
            Whether to retain names through minimization.
        minify : bool, default: True
            Whether to minimize the result.

        Returns
        -------
        ExtendedDFA
            A DFA accepting either input language.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and space for reachable product states.

        References
        ----------
        The automata-lib ``DFA.union`` product construction.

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
        >>> dfa.union(dfa).accepts("a")
        True
        """
        _require_same_alphabet(self, other)
        right = _as_complete_dfa(other)
        return DFA.union(
            self, right, retain_names=retain_names, minify=minify
        )

    def intersection(
        self,
        other: FA,
        *,
        retain_names: bool = False,
        minify: bool = True,
    ) -> "ExtendedDFA":
        """Return a DFA accepting the intersection of two languages.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.
        retain_names : bool, default: False
            Whether to retain names through minimization.
        minify : bool, default: True
            Whether to minimize the result.

        Returns
        -------
        ExtendedDFA
            A DFA accepting words accepted by both inputs.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and space for reachable product states.

        References
        ----------
        The automata-lib ``DFA.intersection`` product construction.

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
        >>> dfa.intersection(dfa).accepts("a")
        True
        """
        _require_same_alphabet(self, other)
        right = _as_complete_dfa(other)
        return DFA.intersection(
            self, right, retain_names=retain_names, minify=minify
        )

    def difference(
        self,
        other: FA,
        *,
        retain_names: bool = False,
        minify: bool = True,
    ) -> "ExtendedDFA":
        """Return a DFA accepting words unique to this language.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.
        retain_names : bool, default: False
            Whether to retain names through minimization.
        minify : bool, default: True
            Whether to minimize the result.

        Returns
        -------
        ExtendedDFA
            A DFA accepting ``self`` minus ``other``.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(R * |Sigma|) time and space for reachable product states.

        References
        ----------
        The automata-lib ``DFA.difference`` product construction.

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
        >>> dfa.difference(dfa).is_empty()
        True
        """
        _require_same_alphabet(self, other)
        right = _as_complete_dfa(other)
        return DFA.difference(
            self, right, retain_names=retain_names, minify=minify
        )

    def issubset(self, other: FA) -> bool:
        """Return whether this language is a subset of another automaton's.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.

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
        The automata-lib ``DFA.issubset`` product search.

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
        >>> dfa.issubset(dfa)
        True
        """
        _require_same_alphabet(self, other)
        right = _as_complete_dfa(other)
        return DFA.issubset(self, right)

    def minimize(self, retain_names: bool = False) -> "ExtendedDFA":
        """Return a new minimal DFA with the same language.

        This method delegates to automata-lib's Hopcroft minimization.

        Parameters
        ----------
        retain_names : bool, default: False
            Whether merged states retain names from the original DFA.

        Returns
        -------
        ExtendedDFA
            A state-minimal DFA accepting the same language.

        Complexity
        ----------
        O(V * |Sigma| * log(V)) time for Hopcroft minimization.

        References
        ----------
        Hopcroft, An n log n algorithm for minimizing states in a finite
        automaton, 1971.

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
        >>> dfa.minimize().is_minimal()
        True
        """
        return DFA.minify(self, retain_names=retain_names)

    def to_regex(self) -> str | None:
        """Return a regular expression using GNFA state elimination.

        Parameters
        ----------
        None

        Returns
        -------
        str or None
            An equivalent regular expression, or None for the empty language.

        Complexity
        ----------
        O(V**3) state-elimination updates; regex size may grow exponentially.

        References
        ----------
        Kleene, Representation of events in nerve nets and finite automata,
        1956.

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
        >>> dfa.to_regex() is not None
        True
        """
        from automata_extensions.regex.conversions import (
            dfa_to_regex_by_state_elimination,
        )

        return dfa_to_regex_by_state_elimination(self)

    def to_regex_arden(self) -> str | None:
        """Solve DFA state equations with Arden's lemma and return a regex.

        Parameters
        ----------
        None

        Returns
        -------
        str or None
            An equivalent regular expression, or None for the empty language.

        Complexity
        ----------
        O(V**3) symbolic equation updates; regex size may grow exponentially.

        References
        ----------
        Arden, Delayed-logic and finite-state machines, 1961.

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
        >>> dfa.to_regex_arden() is not None
        True
        """
        from automata_extensions.regex.conversions import dfa_to_regex_by_arden

        return dfa_to_regex_by_arden(self)

    def distinguishable_pairs(self) -> frozenset[frozenset[Hashable]]:
        """Return pairs of states with different right languages.

        Missing transitions in a partial DFA are treated as transitions to an
        implicit, nonfinal sink state. The sink is used during analysis but is
        not included in the returned pairs.

        Parameters
        ----------
        None

        Returns
        -------
        frozenset of frozenset
            Unordered two-state sets whose states are distinguishable.

        Complexity
        ----------
        O(V**2 * |Sigma| * V**2) time and O(V**2) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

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
        >>> pairs = dfa.distinguishable_pairs()
        >>> frozenset({"start", "final"}) in pairs
        True
        """
        implicit_sink = object()
        states: tuple[Hashable, ...] = tuple(self.states)
        if self.allow_partial:
            states += (implicit_sink,)

        def is_final(state: Hashable) -> bool:
            return state is not implicit_sink and state in self.final_states

        def destination(state: Hashable, symbol: str) -> Hashable:
            if state is implicit_sink:
                return implicit_sink
            return self.transitions[state].get(symbol, implicit_sink)

        marked = {
            frozenset((first, second))
            for first, second in combinations(states, 2)
            if is_final(first) != is_final(second)
        }

        changed = True
        while changed:
            changed = False
            for first, second in combinations(states, 2):
                pair = frozenset((first, second))
                if pair in marked:
                    continue
                if any(
                    frozenset(
                        (
                            destination(first, symbol),
                            destination(second, symbol),
                        )
                    )
                    in marked
                    for symbol in self.input_symbols
                ):
                    marked.add(pair)
                    changed = True

        return frozenset(pair for pair in marked if pair <= self.states)

    def are_states_distinguishable(
        self, first: Hashable, second: Hashable
    ) -> bool:
        """Return whether two states have different right languages.

        Parameters
        ----------
        first : Hashable
            First state to compare.
        second : Hashable
            Second state to compare.

        Returns
        -------
        bool
            True when some suffix is accepted from exactly one state.

        Raises
        ------
        ValueError
            If either state is not in this DFA.

        Complexity
        ----------
        O(V**2 * |Sigma| * V**2) time and O(V**2) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 4.4.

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
        >>> dfa.are_states_distinguishable("start", "final")
        True
        """
        if first not in self.states or second not in self.states:
            raise ValueError("both states must belong to this DFA")
        if first == second:
            return False
        return frozenset((first, second)) in self.distinguishable_pairs()

    def myhill_nerode_classes(self) -> tuple[frozenset[Hashable], ...]:
        """Return equivalence classes of states by their accepted suffixes.

        All declared states are included, including inaccessible states.

        Parameters
        ----------
        None

        Returns
        -------
        tuple of frozenset
            A partition of states; states in one class accept the same
            continuations.

        Complexity
        ----------
        O(V**2 * |Sigma| * V**2) time and O(V**2) space.

        References
        ----------
        Myhill, Finite automata and the representation of events, 1957;
        Nerode, Linear automaton transformations, 1958.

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
        >>> len(dfa.myhill_nerode_classes())
        2
        """
        distinguishable = self.distinguishable_pairs()
        unclassified = set(self.states)
        classes: list[frozenset[Hashable]] = []

        while unclassified:
            representative = min(unclassified, key=repr)
            equivalent = {
                state
                for state in unclassified
                if state == representative
                or frozenset((state, representative)) not in distinguishable
            }
            unclassified.difference_update(equivalent)
            classes.append(frozenset(equivalent))

        return tuple(
            sorted(
                classes,
                key=lambda group: tuple(sorted(map(repr, group))),
            )
        )

    def is_minimal(self) -> bool:
        """Return whether this DFA is accessible and has no removable states.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True when no equivalent DFA with fewer states exists.

        Complexity
        ----------
        O(V * |Sigma| * log(V)) time for minimization.

        References
        ----------
        Myhill, Finite automata and the representation of events, 1957;
        Nerode, Linear automaton transformations, 1958.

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
        >>> dfa.is_minimal()
        True
        """
        return (
            self.accessible_states() == self.states
            and len(self.minimize().states) == len(self.states)
        )
