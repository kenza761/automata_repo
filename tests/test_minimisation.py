"""Tests for distinguishability and DFA minimization."""

import random
from itertools import combinations, product

import pytest

from automata.fa.dfa import DFA
from automata_extensions import ExtendedDFA

ALPHABET = frozenset({"a", "b"})


def _dfa_partial_a_plus() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"start", "final"}),
        input_symbols=ALPHABET,
        transitions={
            "start": {"a": "final"},
            "final": {"a": "final"},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
        allow_partial=True,
    )


def _dfa_empty() -> ExtendedDFA:
    return ExtendedDFA.empty_language(ALPHABET)


def _dfa_universal() -> ExtendedDFA:
    return ExtendedDFA.universal_language(ALPHABET)


def _dfa_equivalent_states() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"start", "p", "q"}),
        input_symbols=ALPHABET,
        transitions={
            "start": {"a": "p", "b": "q"},
            "p": {"a": "p", "b": "p"},
            "q": {"a": "q", "b": "q"},
        },
        initial_state="start",
        final_states=frozenset({"p", "q"}),
    )


def _dfa_unreachable_state() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"start", "final", "unused"}),
        input_symbols=ALPHABET,
        transitions={
            "start": {"a": "final", "b": "start"},
            "final": {"a": "final", "b": "start"},
            "unused": {"a": "unused", "b": "unused"},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
    )


@pytest.fixture(
    params=(
        _dfa_partial_a_plus,
        _dfa_empty,
        _dfa_universal,
        _dfa_equivalent_states,
        _dfa_unreachable_state,
    ),
    ids=("partial", "empty", "universal", "equivalent", "unreachable"),
)
def dfa(request: pytest.FixtureRequest) -> ExtendedDFA:
    return request.param()


def _words(maximum_length: int = 6) -> list[str]:
    words = [""]
    for length in range(1, maximum_length + 1):
        words.extend(
            "".join(symbols) for symbols in product(sorted(ALPHABET), repeat=length)
        )
    return words


def _accepts_from(machine: ExtendedDFA, state: object, word: str) -> bool:
    current = state
    for symbol in word:
        paths = machine.transitions[current]
        if symbol not in paths:
            return False
        current = paths[symbol]
    return current in machine.final_states


def _snapshot(machine: ExtendedDFA) -> object:
    return machine.input_parameters


def _reference_distinguishable_pairs(
    machine: ExtendedDFA,
) -> frozenset[frozenset[object]]:
    return frozenset(
        frozenset((first, second))
        for first, second in combinations(machine.states, 2)
        if any(
            _accepts_from(machine, first, word)
            != _accepts_from(machine, second, word)
            for word in _words()
        )
    )


def _reference_classes(
    machine: ExtendedDFA,
) -> frozenset[frozenset[object]]:
    distinguishable = _reference_distinguishable_pairs(machine)
    remaining = set(machine.states)
    classes: set[frozenset[object]] = set()
    while remaining:
        representative = remaining.pop()
        equivalent = {
            state
            for state in remaining
            if frozenset((state, representative)) not in distinguishable
        }
        remaining.difference_update(equivalent)
        classes.add(frozenset(equivalent | {representative}))
    return frozenset(classes)


def test_distinguishable_pairs_match_bounded_language_oracle(
    dfa: ExtendedDFA,
) -> None:
    before = _snapshot(dfa)

    assert dfa.distinguishable_pairs() == _reference_distinguishable_pairs(dfa)
    assert _snapshot(dfa) == before


@pytest.mark.parametrize(
    "first,second,expected",
    (
        ("start", "p", True),
        ("start", "q", True),
        ("p", "q", False),
        ("p", "p", False),
        ("q", "q", False),
    ),
)
def test_are_states_distinguishable(
    first: str, second: str, expected: bool
) -> None:
    machine = _dfa_equivalent_states()
    before = _snapshot(machine)

    assert machine.are_states_distinguishable(first, second) is expected
    assert _snapshot(machine) == before


def test_are_states_distinguishable_rejects_unknown_states() -> None:
    with pytest.raises(ValueError, match="belong to this DFA"):
        _dfa_partial_a_plus().are_states_distinguishable("start", "missing")


def test_myhill_nerode_classes_match_bounded_language_oracle(
    dfa: ExtendedDFA,
) -> None:
    before = _snapshot(dfa)

    assert frozenset(dfa.myhill_nerode_classes()) == _reference_classes(dfa)
    assert _snapshot(dfa) == before


def test_is_minimal_matches_automata_lib_minification(dfa: ExtendedDFA) -> None:
    before = _snapshot(dfa)
    reference = DFA.minify(dfa)

    assert dfa.is_minimal() is (len(reference.states) == len(dfa.states))
    assert _snapshot(dfa) == before


def test_minimize_matches_automata_lib_and_preserves_language(
    dfa: ExtendedDFA,
) -> None:
    before = _snapshot(dfa)
    minimized = dfa.minimize()
    reference = DFA.minify(dfa)

    assert isinstance(minimized, ExtendedDFA)
    assert minimized is not dfa
    assert len(minimized.states) == len(reference.states)
    assert minimized.is_minimal()
    for word in _words():
        assert minimized.accepts(word) is dfa.accepts(word)
    assert _snapshot(dfa) == before


def test_minimization_matches_oracle_for_200_random_dfas() -> None:
    generator = random.Random(33103)

    for case_number in range(200):
        names = tuple(
            f"q{index}" for index in range(generator.randint(1, 5))
        )
        transitions = {
            state: {
                symbol: generator.choice(names)
                for symbol in ALPHABET
                if generator.random() < 0.78
            }
            for state in names
        }
        machine = ExtendedDFA(
            states=frozenset(names),
            input_symbols=ALPHABET,
            transitions=transitions,
            initial_state=names[0],
            final_states=frozenset(
                state for state in names if generator.random() < 0.4
            ),
            allow_partial=True,
        )
        before = _snapshot(machine)
        minimized = machine.minimize()
        oracle = DFA.minify(machine)
        distinguishable = _reference_distinguishable_pairs(machine)

        assert len(minimized.states) == len(oracle.states), case_number
        assert minimized.is_minimal(), case_number
        assert machine.is_minimal() is (
            len(machine.states) == len(oracle.states)
        ), case_number
        assert machine.distinguishable_pairs() == distinguishable, case_number
        assert set(machine.myhill_nerode_classes()) == set(
            _reference_classes(machine)
        ), case_number
        for first, second in combinations(machine.states, 2):
            expected = frozenset((first, second)) in distinguishable
            assert machine.are_states_distinguishable(first, second) is expected, (
                case_number,
                first,
                second,
            )

        brzozowski = machine.brzozowski_minimize()
        residual = machine.residual_automaton()
        assert brzozowski.is_minimal(), case_number
        assert residual.is_minimal() and residual.is_complete(), case_number
        for word in _words():
            assert minimized.accepts(word) is machine.accepts(word), (
                case_number,
                word,
            )
            assert brzozowski.accepts(word) is machine.accepts(word), (
                case_number,
                word,
            )
            assert residual.accepts(word) is machine.accepts(word), (
                case_number,
                word,
            )
        assert _snapshot(machine) == before, case_number
