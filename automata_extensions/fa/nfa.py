"""Extended nondeterministic finite automata."""

from automata.fa.nfa import NFA
from automata.fa.fa import FA

from .base import ExtendedFA
from .mixins.conversions import _as_nfa, _require_same_alphabet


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
