"""Exhaustive language-preservation tests for regex conversions."""

import random
from itertools import product
from typing import Any

import pytest

from automata.fa.nfa import NFA
from automata_extensions import (
    ExtendedDFA,
    ExtendedNFA,
    dfa_to_regex_by_arden,
    dfa_to_regex_by_state_elimination,
    nfa_to_dfa,
    regex_to_dfa_by_derivatives,
    regex_to_nfa,
)


@pytest.fixture(
    params=(
        ("a", frozenset({"a", "b"})),
        ("a|b", frozenset({"a", "b"})),
        ("ab", frozenset({"a", "b"})),
        ("(a|b)*", frozenset({"a", "b"})),
        ("a+b?", frozenset({"a", "b"})),
        ("[ab]a?", frozenset({"a", "b"})),
        ("a^b", frozenset({"a", "b"})),
        ("a&b", frozenset({"a", "b"})),
        (r"\|", frozenset({"|"})),
        ("", frozenset({"a", "b"})),
    ),
    ids=(
        "literal",
        "union",
        "concatenation",
        "star",
        "plus-option",
        "class",
        "shuffle",
        "intersection",
        "escaped-meta",
        "epsilon",
    ),
)
def regex_case(request: pytest.FixtureRequest) -> tuple[str, frozenset[str]]:
    return request.param


@pytest.fixture(
    params=(
        lambda: _dfa_from_regex("a", {"a", "b"}),
        lambda: _dfa_from_regex("(a|b)*", {"a", "b"}),
        lambda: _dfa_from_regex("a+b?", {"a", "b"}),
        lambda: _dfa_from_regex("", {"a", "b"}),
        lambda: _dfa_from_regex(r"\|", {"|"}),
        lambda: ExtendedDFA.empty_language(frozenset({"a", "b"})),
        lambda: ExtendedDFA.universal_language(frozenset({"a", "b"})),
    ),
    ids=(
        "single-word",
        "universal-over-alphabet",
        "plus-option",
        "epsilon",
        "escaped-meta",
        "empty",
        "universal",
    ),
)
def dfa_case(request: pytest.FixtureRequest) -> ExtendedDFA:
    return request.param()


def _dfa_from_regex(regex: str, input_symbols: set[str]) -> ExtendedDFA:
    nfa = NFA.from_regex(regex, input_symbols=input_symbols)
    return ExtendedDFA.from_nfa(nfa)


def _words(alphabet: frozenset[str], maximum_length: int = 6) -> list[str]:
    words = [""]
    symbols = tuple(sorted(alphabet))
    for length in range(1, maximum_length + 1):
        words.extend(
            "".join(symbols_in_word)
            for symbols_in_word in product(symbols, repeat=length)
        )
    return words


def _regex_accepts(regex: str | None, alphabet: frozenset[str], word: str) -> bool:
    if regex is None:
        return False
    return NFA.from_regex(regex, input_symbols=alphabet).accepts_input(word)


def _snapshot(automaton: Any) -> Any:
    return automaton.input_parameters


def test_regex_to_nfa_preserves_language_by_thompson(
    regex_case: tuple[str, frozenset[str]],
) -> None:
    regex, alphabet = regex_case
    result = regex_to_nfa(regex, input_symbols=alphabet)
    oracle = NFA.from_regex(regex, input_symbols=alphabet)

    assert isinstance(result, ExtendedNFA)
    assert result is not oracle
    for word in _words(result.input_symbols):
        assert result.accepts(word) is oracle.accepts_input(word)


def test_nfa_to_dfa_preserves_language(
    regex_case: tuple[str, frozenset[str]],
) -> None:
    regex, alphabet = regex_case
    source = regex_to_nfa(regex, input_symbols=alphabet)
    before = _snapshot(source)
    result = nfa_to_dfa(source)

    assert isinstance(result, ExtendedDFA)
    assert result is not source
    for word in _words(source.input_symbols):
        assert result.accepts(word) is source.accepts(word)
    assert _snapshot(source) == before


def test_dfa_to_regex_by_state_elimination_preserves_language(
    dfa_case: ExtendedDFA,
) -> None:
    before = _snapshot(dfa_case)
    result = dfa_to_regex_by_state_elimination(dfa_case)

    assert result == dfa_case.to_regex()
    for word in _words(frozenset(dfa_case.input_symbols)):
        assert _regex_accepts(result, dfa_case.input_symbols, word) is (
            dfa_case.accepts(word)
        )
    assert _snapshot(dfa_case) == before


def test_dfa_to_regex_by_arden_preserves_language(
    dfa_case: ExtendedDFA,
) -> None:
    before = _snapshot(dfa_case)
    result = dfa_to_regex_by_arden(dfa_case)

    assert result == dfa_case.to_regex_arden()
    for word in _words(frozenset(dfa_case.input_symbols)):
        assert _regex_accepts(result, dfa_case.input_symbols, word) is (
            dfa_case.accepts(word)
        )
    assert _snapshot(dfa_case) == before


def test_regex_to_dfa_by_derivatives_preserves_language(
    regex_case: tuple[str, frozenset[str]],
) -> None:
    regex, alphabet = regex_case
    oracle = NFA.from_regex(regex, input_symbols=alphabet)
    result = regex_to_dfa_by_derivatives(regex, input_symbols=alphabet)

    assert isinstance(result, ExtendedDFA)
    assert result.is_complete()
    for word in _words(result.input_symbols):
        assert result.accepts(word) is oracle.accepts_input(word)


def test_regex_conversions_against_200_random_expressions() -> None:
    generator = random.Random(33107)
    alphabet = frozenset({"a", "b"})

    def random_regex(depth: int) -> str:
        if depth == 0 or generator.random() < 0.3:
            return generator.choice(("a", "b", "()"))
        operation = generator.choice(("union", "concatenate", "star"))
        if operation == "star":
            return f"({random_regex(depth - 1)})*"
        left = random_regex(depth - 1)
        right = random_regex(depth - 1)
        if operation == "union":
            return f"({left}|{right})"
        return f"({left}{right})"

    words = _words(alphabet)
    for case_number in range(200):
        regex = random_regex(3)
        oracle = NFA.from_regex(regex, input_symbols=alphabet)
        thompson = regex_to_nfa(regex, input_symbols=alphabet)
        wrapped = ExtendedNFA.from_regex(regex, input_symbols=alphabet)
        deterministic = nfa_to_dfa(thompson)
        derivatives = regex_to_dfa_by_derivatives(
            regex, input_symbols=alphabet
        )
        before = thompson.input_parameters

        assert isinstance(thompson, ExtendedNFA), case_number
        assert isinstance(wrapped, ExtendedNFA), case_number
        assert isinstance(deterministic, ExtendedDFA), case_number
        assert derivatives.is_complete(), case_number
        for word in words:
            expected = oracle.accepts_input(word)
            assert thompson.accepts(word) is expected, (
                case_number,
                regex,
                word,
            )
            assert wrapped.accepts(word) is expected, (
                case_number,
                regex,
                word,
            )
            assert deterministic.accepts(word) is expected, (
                case_number,
                regex,
                word,
            )
            assert derivatives.accepts(word) is expected, (
                case_number,
                regex,
                word,
            )
        assert thompson.input_parameters == before, case_number


def test_dfa_regex_converters_against_200_random_dfas() -> None:
    generator = random.Random(33108)
    alphabet = frozenset({"a", "b"})
    words = _words(alphabet)

    for case_number in range(200):
        names = tuple(
            f"q{index}" for index in range(generator.randint(1, 4))
        )
        transitions = {
            state: {
                symbol: generator.choice(names)
                for symbol in alphabet
                if generator.random() < 0.8
            }
            for state in names
        }
        machine = ExtendedDFA(
            states=frozenset(names),
            input_symbols=alphabet,
            transitions=transitions,
            initial_state=names[0],
            final_states=frozenset(
                state for state in names if generator.random() < 0.4
            ),
            allow_partial=True,
        )
        before = machine.input_parameters
        state_elimination = dfa_to_regex_by_state_elimination(machine)
        arden = dfa_to_regex_by_arden(machine)

        assert state_elimination == machine.to_regex(), case_number
        assert arden == machine.to_regex_arden(), case_number
        for word in words:
            expected = machine.accepts(word)
            assert _regex_accepts(
                state_elimination, alphabet, word
            ) is expected, (case_number, word)
            assert _regex_accepts(arden, alphabet, word) is expected, (
                case_number,
                word,
            )
        assert machine.input_parameters == before, case_number


def test_derivative_conversion_rejects_bounded_repetition_explicitly() -> None:
    with pytest.raises(ValueError, match="not supported"):
        regex_to_dfa_by_derivatives("a{2}", input_symbols={"a"})


def test_regex_conversion_rejects_unknown_automaton_types() -> None:
    with pytest.raises(TypeError, match="automaton must be an NFA"):
        nfa_to_dfa(object())  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="automaton must be a DFA"):
        dfa_to_regex_by_arden(object())  # type: ignore[arg-type]
