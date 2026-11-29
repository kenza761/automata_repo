"""Extended generalized nondeterministic finite automata."""

from automata.fa.gnfa import GNFA

from .base import ExtendedFA


class ExtendedGNFA(GNFA, ExtendedFA):
    """A GNFA with the shared extension mixins."""
