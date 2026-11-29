"""Extended nondeterministic finite automata."""

from automata.fa.nfa import NFA

from .base import ExtendedFA


class ExtendedNFA(NFA, ExtendedFA):
    """An NFA with the shared extension mixins."""
