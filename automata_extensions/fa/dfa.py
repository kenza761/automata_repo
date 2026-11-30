"""Extended deterministic finite automata."""

from automata.fa.dfa import DFA
from automata.fa.fa import FA

from .base import ExtendedFA
from .mixins.conversions import (
    _as_complete_dfa,
    _example_partial_dfa,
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
        >>> _example_partial_dfa().complement().is_complete()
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
        >>> _example_partial_dfa().union(_example_partial_dfa()).accepts("a")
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
        >>> _example_partial_dfa().intersection(_example_partial_dfa()).accepts("a")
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
        >>> _example_partial_dfa().difference(_example_partial_dfa()).is_empty()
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
        >>> _example_partial_dfa().issubset(_example_partial_dfa())
        True
        """
        _require_same_alphabet(self, other)
        right = _as_complete_dfa(other)
        return DFA.issubset(self, right)
