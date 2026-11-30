"""Extended generalized nondeterministic finite automata."""

from automata.fa.gnfa import GNFA

from .base import ExtendedFA


class ExtendedGNFA(GNFA, ExtendedFA):
    """A GNFA with the shared extension mixins."""

    def to_regex(self) -> str | None:
        """Return a parser-compatible regex for this generalized automaton.

        Regex-labelled transitions are expanded into an equivalent NFA,
        determinized, and converted using the shared DFA state-elimination
        implementation.

        Parameters
        ----------
        None

        Returns
        -------
        str or None
            An equivalent regular expression, or None for the empty language.

        Complexity
        ----------
        Exponential subset construction followed by O(V**3) state-elimination
        updates; regex size may grow exponentially.

        References
        ----------
        Kleene, Representation of events in nerve nets and finite automata,
        1956.

        Examples
        --------
        >>> from automata_extensions.fa import ExtendedDFA, ExtendedGNFA
        >>> dfa = ExtendedDFA.universal_language(frozenset({"a"}))
        >>> ExtendedGNFA.from_dfa(dfa).to_regex() is not None
        True
        """
        from automata_extensions.fa.dfa import ExtendedDFA
        from automata_extensions.fa.mixins.conversions import _as_nfa

        return ExtendedDFA.from_nfa(_as_nfa(self)).to_regex()
