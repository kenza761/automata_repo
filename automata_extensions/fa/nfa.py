"""Extended nondeterministic finite automata."""

from collections.abc import Hashable
from collections.abc import Set as AbstractSet
from typing import TYPE_CHECKING

from typing_extensions import Self

from automata.fa.fa import FA
from automata.fa.nfa import NFA

from .base import ExtendedFA
from .mixins.conversions import _as_nfa, _require_same_alphabet

if TYPE_CHECKING:
    from .dfa import ExtendedDFA


def _example_nfa() -> "ExtendedNFA":
    """Create the two-symbol NFA used in conversion doctests."""
    return ExtendedNFA(
        states=frozenset({"start", "middle", "final"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "start": {"a": {"middle"}},
            "middle": {"b": {"final"}},
            "final": {},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
    )


class ExtendedNFA(NFA, ExtendedFA):
    """An NFA with the shared extension mixins."""

    @classmethod
    def from_regex(
        cls, regex: str, *, input_symbols: AbstractSet[str] | None = None
    ) -> Self:
        """Construct an NFA from a regular expression using Thompson's method.

        Parsing and fragment construction delegate to automata-lib's
        ``NFARegexBuilder``; this wrapper preserves the extended NFA type.

        Parameters
        ----------
        regex : str
            Regular expression in automata-lib syntax.
        input_symbols : Set of str, optional
            Alphabet for the expression. If omitted, symbols are inferred.

        Returns
        -------
        Self
            An NFA accepting the regular-expression language.

        Raises
        ------
        InvalidRegexError
            If the expression is invalid.

        Complexity
        ----------
        O(V + E) for the constructed Thompson NFA, excluding parser overhead.

        References
        ----------
        Thompson, Programming Techniques: Regular expression search
        algorithm, 1968.

        Examples
        --------
        >>> ExtendedNFA.from_regex("(a|b)*", input_symbols={"a", "b"}).accepts("abba")
        True
        """
        base_nfa = NFA.from_regex(regex, input_symbols=input_symbols)
        return cls(
            states=base_nfa.states,
            input_symbols=base_nfa.input_symbols,
            transitions=base_nfa.transitions,
            initial_state=base_nfa.initial_state,
            final_states=base_nfa.final_states,
        )

    def union(self, other: FA) -> "ExtendedNFA":
        """Return an NFA accepting the union of two languages.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.

        Returns
        -------
        ExtendedNFA
            An NFA accepting either input language.

        Raises
        ------
        TypeError
            If ``other`` is not a supported finite automaton.
        ValueError
            If the alphabets differ.

        Complexity
        ----------
        O(V + E) time and space for the disjoint-union construction.

        References
        ----------
        The automata-lib ``NFA.union`` construction.

        Examples
        --------
        >>> _example_nfa().union(_example_nfa()).accepts("ab")
        True
        """
        _require_same_alphabet(self, other)
        return NFA.union(self, _as_nfa(other))

    def intersection(self, other: FA) -> "ExtendedNFA":
        """Return an NFA accepting the intersection of two languages.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.

        Returns
        -------
        ExtendedNFA
            An NFA accepting words accepted by both inputs.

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
        The automata-lib ``NFA.intersection`` construction.

        Examples
        --------
        >>> _example_nfa().intersection(_example_nfa()).accepts("ab")
        True
        """
        _require_same_alphabet(self, other)
        return NFA.intersection(self, _as_nfa(other))

    def reverse(self) -> "ExtendedNFA":
        """Return an NFA accepting the reversed language.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedNFA
            An NFA accepting the reversals of this language's words.

        Complexity
        ----------
        O(V + E) time and space.

        References
        ----------
        The automata-lib ``NFA.reverse`` construction.

        Examples
        --------
        >>> _example_nfa().reverse().accepts("ba")
        True
        """
        return NFA.reverse(self)

    def epsilon_closure(self, state: Hashable) -> frozenset[Hashable]:
        """Return all states reachable from ``state`` using only epsilon edges.

        Parameters
        ----------
        state : Hashable
            State whose epsilon closure is requested.

        Returns
        -------
        frozenset
            The state itself and every state reachable from it through
            epsilon transitions.

        Raises
        ------
        ValueError
            If ``state`` does not belong to this NFA.

        Complexity
        ----------
        O(V + E_epsilon) time to compute all closures; automata-lib caches
        that computation for this immutable NFA.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.5.

        Examples
        --------
        >>> _example_nfa().epsilon_closure("start")
        frozenset({'start'})
        """
        if state not in self.states:
            raise ValueError(f"unknown state: {state!r}")
        return self._get_lambda_closures()[state]

    def eliminate_lambda(self) -> "ExtendedNFA":
        """Return an equivalent NFA with epsilon transitions removed.

        The transformation delegates to automata-lib and preserves this
        instance unchanged.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedNFA
            A fresh equivalent NFA with no epsilon-labeled transitions.

        Complexity
        ----------
        O(V * (V + E) + V * |Sigma|) time and O(V * |Sigma| + E) space.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.5.

        Examples
        --------
        >>> nfa_without_epsilon = _example_nfa().eliminate_lambda()
        >>> not any("" in paths for paths in nfa_without_epsilon.transitions.values())
        True
        """
        return NFA.eliminate_lambda(self)

    def determinize(self) -> "ExtendedDFA":
        """Return an equivalent DFA using subset construction.

        Epsilon closures are included in the initial subset and after every
        consumed symbol. Automata-lib minimizes the resulting DFA by default.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedDFA
            A DFA accepting the same language.

        Complexity
        ----------
        O(2**V * |Sigma| * V) time and O(2**V) space in the worst case.

        References
        ----------
        Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
        Languages, and Computation, section 2.5.

        Examples
        --------
        >>> _example_nfa().determinize().accepts("ab")
        True
        """
        from automata_extensions.fa.dfa import ExtendedDFA

        return ExtendedDFA.from_nfa(self)

    def to_regex(self) -> str | None:
        """Convert this epsilon-NFA to a regular expression by state elimination.

        The NFA is normalized to a GNFA with a single initial and final state;
        automata-lib then eliminates intermediate states.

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
        >>> expression = _example_nfa().to_regex()
        >>> expression is not None
        True
        """
        from automata_extensions.fa.gnfa import ExtendedGNFA

        return ExtendedGNFA.from_nfa(self).to_regex()

    def concatenate(self, other: FA) -> "ExtendedNFA":
        """Return an NFA accepting concatenated words from both languages.

        Parameters
        ----------
        other : FA
            A DFA, NFA, or GNFA over the same alphabet.

        Returns
        -------
        ExtendedNFA
            An NFA accepting ``L(self)L(other)``.

        Raises
        ------
        TypeError
            If ``other`` is not a finite automaton.
        ValueError
            If the input alphabets differ.

        Complexity
        ----------
        O(V1 + V2 + E1 + E2) time and space.

        References
        ----------
        The automata-lib ``NFA.concatenate`` construction.

        Examples
        --------
        >>> _example_nfa().concatenate(_example_nfa()).accepts("abab")
        True
        """
        _require_same_alphabet(self, other)
        return NFA.concatenate(self, _as_nfa(other))

    def kleene_star(self) -> "ExtendedNFA":
        """Return an NFA accepting zero or more repetitions of this language.

        Parameters
        ----------
        None

        Returns
        -------
        ExtendedNFA
            An NFA accepting ``L(self)*``.

        Complexity
        ----------
        O(V + E) time and space.

        References
        ----------
        The automata-lib ``NFA.kleene_star`` construction.

        Examples
        --------
        >>> _example_nfa().kleene_star().accepts("")
        True
        """
        return NFA.kleene_star(self)

    def left_quotient(self, other: FA) -> "ExtendedNFA":
        """Return the left quotient of this language by ``other``.

        The result contains words ``w`` for which some word in ``other`` may
        be prepended to ``w`` to obtain a word accepted by this NFA.

        Parameters
        ----------
        other : FA
            Automaton defining the quotient language over the same alphabet.

        Returns
        -------
        ExtendedNFA
            An NFA accepting the left quotient.

        Raises
        ------
        TypeError
            If ``other`` is not a finite automaton.
        ValueError
            If the input alphabets differ.

        Complexity
        ----------
        O(V1 * V2 * |Sigma|) time and space.

        References
        ----------
        The automata-lib ``NFA.left_quotient`` construction.

        Examples
        --------
        >>> _example_nfa().left_quotient(_example_nfa()).accepts("ab")
        False
        """
        _require_same_alphabet(self, other)
        other_nfa = _as_nfa(other)
        (
            self_states,
            self_transitions,
            self_final_states,
        ) = self._eliminate_lambda()
        (
            _other_states,
            other_transitions,
            other_final_states,
        ) = other_nfa._eliminate_lambda()

        reverse_edges: dict[Hashable, set[Hashable]] = {
            state: set() for state in self_states
        }
        for source, paths in self_transitions.items():
            for destinations in paths.values():
                for destination in destinations:
                    reverse_edges[destination].add(source)
        coaccessible = set(self_final_states)
        pending = list(self_final_states)
        while pending:
            state = pending.pop()
            for predecessor in reverse_edges[state]:
                if predecessor not in coaccessible:
                    coaccessible.add(predecessor)
                    pending.append(predecessor)

        initial_pair = (self.initial_state, other_nfa.initial_state)
        reachable_pairs = {initial_pair}
        pending_pairs = [initial_pair]
        quotient_is_nonempty = False
        while pending_pairs:
            self_state, other_state = pending_pairs.pop()
            if (
                self_state in coaccessible
                and other_state in other_final_states
            ):
                quotient_is_nonempty = True
                break
            self_paths = self_transitions.get(self_state, {})
            other_paths = other_transitions.get(other_state, {})
            for symbol in self.input_symbols:
                for next_self in self_paths.get(symbol, ()):
                    for next_other in other_paths.get(symbol, ()):
                        pair = (next_self, next_other)
                        if pair not in reachable_pairs:
                            reachable_pairs.add(pair)
                            pending_pairs.append(pair)

        if not quotient_is_nonempty:
            return ExtendedNFA(
                states=frozenset({0}),
                input_symbols=self.input_symbols,
                transitions={0: {}},
                initial_state=0,
                final_states=frozenset(),
            )
        return NFA.left_quotient(self, other_nfa)

    def right_quotient(self, other: FA) -> "ExtendedNFA":
        """Return the right quotient ``L(self) / L(other)``.

        The result contains words ``w`` for which some word in ``other`` may
        be appended to ``w`` to obtain a word accepted by this NFA.

        Parameters
        ----------
        other : FA
            Automaton defining the divisor language over the same alphabet.

        Returns
        -------
        ExtendedNFA
            An NFA accepting the right quotient.

        Raises
        ------
        TypeError
            If ``other`` is not a finite automaton.
        ValueError
            If the input alphabets differ.

        Complexity
        ----------
        O(V1 * V2 * |Sigma|) time and space.

        References
        ----------
        The automata-lib ``NFA.right_quotient`` construction.

        Examples
        --------
        >>> _example_nfa().right_quotient(_example_nfa()).accepts("ab")
        False
        """
        _require_same_alphabet(self, other)
        return NFA.right_quotient(self, _as_nfa(other))
