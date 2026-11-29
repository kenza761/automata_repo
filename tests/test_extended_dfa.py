"""Tests for the extended DFA skeleton."""

from automata_extensions import ExtendedDFA


def test_extended_dfa_can_be_constructed_and_accepts_input() -> None:
    """Construct an extended DFA and exercise its inherited behavior."""
    automaton = ExtendedDFA(
        states=frozenset({"q0", "q1"}),
        input_symbols=frozenset({"a"}),
        transitions={"q0": {"a": "q1"}, "q1": {"a": "q1"}},
        initial_state="q0",
        final_states=frozenset({"q1"}),
    )

    assert automaton.accepts_input("a")
    assert not automaton.accepts_input("")
