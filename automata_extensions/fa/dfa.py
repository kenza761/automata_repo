"""Extended deterministic finite automata."""

from automata.fa.dfa import DFA

from .base import ExtendedFA


class ExtendedDFA(DFA, ExtendedFA):
    """A DFA with the shared extension mixins.

    DFA must precede ExtendedFA here so Python can consistently linearize
    their shared FA base class.
    """
