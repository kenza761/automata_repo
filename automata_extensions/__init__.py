"""Extensions to automata-lib."""

from automata.base.exceptions import AutomatonException, RegexException

from .fa import (
    DerivationTree,
    ExtendedDFA,
    ExtendedFA,
    ExtendedGNFA,
    ExtendedNFA,
    Nonterminal,
    RegularGrammar,
)
from .regex import (
    dfa_to_regex_by_arden,
    dfa_to_regex_by_state_elimination,
    nfa_to_dfa,
    regex_to_dfa_by_derivatives,
    regex_to_nfa,
)

__all__ = [
    "AutomatonException",
    "DerivationTree",
    "ExtendedDFA",
    "ExtendedFA",
    "ExtendedGNFA",
    "ExtendedNFA",
    "Nonterminal",
    "RegexException",
    "RegularGrammar",
    "dfa_to_regex_by_arden",
    "dfa_to_regex_by_state_elimination",
    "nfa_to_dfa",
    "regex_to_dfa_by_derivatives",
    "regex_to_nfa",
]
