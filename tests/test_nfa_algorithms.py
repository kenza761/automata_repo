"""Tests for epsilon-NFA conversions and language constructions."""

import random
from collections.abc import Callable
from itertools import product

import networkx as nx
import pytest

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA
from automata_extensions import ExtendedDFA, ExtendedNFA

ALPHABET = frozenset({"a", "b"})


def _nfa_ab_with_epsilon() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q0", "q1", "q2", "q3"}),
        input_symbols=ALPHABET,
        transitions={
            "q0": {"": {"q1"}},
            "q1": {"a": {"q2"}},
            "q2": {"b": {"q3"}},
            "q3": {},
        },
        initial_state="q0",
        final_states=frozenset({"q3"}),
    )


def _nfa_epsilon_cycle() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q0", "q1", "q2"}),
        input_symbols=ALPHABET,
        transitions={
            "q0": {"": {"q1"}},
            "q1": {"": {"q0", "q2"}},
            "q2": {},
        },
        initial_state="q0",
        final_states=frozenset({"q2"}),
    )


def _nfa_epsilon_only() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"start", "final"}),
        input_symbols=ALPHABET,
        transitions={"start": {"": {"final"}}, "final": {}},
        initial_state="start",
        final_states=frozenset({"final"}),
    )


def _nfa_a_plus() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"start", "final"}),
        input_symbols=ALPHABET,
        transitions={
            "start": {"a": {"final"}},
            "final": {"a": {"final"}},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
    )


def _nfa_branching() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"start", "left", "right", "final"}),
        input_symbols=ALPHABET,
        transitions={
            "start": {"a": {"left", "right"}, "b": {"start"}},
            "left": {"b": {"final"}},
            "right": {"a": {"final"}},
            "final": {},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
    )


def _nfa_complete() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q"}),
        input_symbols=ALPHABET,
        transitions={"q": {"a": {"q"}, "b": {"q"}}},
        initial_state="q",
        final_states=frozenset({"q"}),
    )


def _nfa_empty() -> ExtendedNFA:
    return ExtendedNFA.from_dfa(ExtendedDFA.empty_language(ALPHABET))


@pytest.fixture(
    params=(
        _nfa_ab_with_epsilon,
        _nfa_epsilon_cycle,
        _nfa_epsilon_only,
        _nfa_a_plus,
        _nfa_empty,
    ),
    ids=("epsilon-chain", "epsilon-cycle", "epsilon-only", "partial", "empty"),
)
def nfa(request: pytest.FixtureRequest) -> ExtendedNFA:
    return request.param()


def _words(maximum_length: int = 6) -> list[str]:
    words = [""]
    for length in range(1, maximum_length + 1):
        words.extend(
            "".join(symbols) for symbols in product(sorted(ALPHABET), repeat=length)
        )
    return words


def _snapshot(machine: ExtendedNFA) -> object:
    return machine.input_parameters


def _base_nfa(machine: ExtendedNFA) -> NFA:
    return NFA(
        states=machine.states,
        input_symbols=machine.input_symbols,
        transitions=machine.transitions,
        initial_state=machine.initial_state,
        final_states=machine.final_states,
    )


def _regex_accepts(expression: str | None, word: str) -> bool:
    if expression is None:
        return False
    return NFA.from_regex(expression, input_symbols=ALPHABET).accepts_input(word)


@pytest.mark.parametrize(
    "factory,state,expected",
    (
        (_nfa_ab_with_epsilon, "q0", frozenset({"q0", "q1"})),
        (_nfa_ab_with_epsilon, "q1", frozenset({"q1"})),
        (_nfa_epsilon_cycle, "q0", frozenset({"q0", "q1", "q2"})),
        (_nfa_epsilon_only, "final", frozenset({"final"})),
        (_nfa_a_plus, "start", frozenset({"start"})),
    ),
)
def test_epsilon_closure_is_reflexive_and_transitive(
    factory: Callable[[], ExtendedNFA],
    state: str,
    expected: frozenset[str],
) -> None:
    machine = factory()
    before = _snapshot(machine)
    graph = nx.DiGraph()
    graph.add_nodes_from(machine.states)
    graph.add_edges_from(
        (source, destination)
        for source, paths in machine.transitions.items()
        for destination in paths.get("", set())
    )
    oracle = frozenset({state}) | frozenset(nx.descendants(graph, state))

    assert machine.epsilon_closure(state) == expected
    assert machine.epsilon_closure(state) == oracle
    assert _snapshot(machine) == before


def test_epsilon_closure_rejects_unknown_state() -> None:
    with pytest.raises(ValueError, match="unknown state"):
        _nfa_a_plus().epsilon_closure("missing")


def test_eliminate_lambda_removes_epsilon_and_preserves_language(
    nfa: ExtendedNFA,
) -> None:
    before = _snapshot(nfa)
    eliminated = nfa.eliminate_lambda()
    oracle = NFA.eliminate_lambda(_base_nfa(nfa))

    assert isinstance(eliminated, ExtendedNFA)
    assert eliminated is not nfa
    assert all(
        "" not in paths for paths in eliminated.transitions.values()
    )
    for word in _words():
        assert eliminated.accepts(word) is nfa.accepts(word)
        assert eliminated.accepts(word) is oracle.accepts_input(word)
    assert _snapshot(nfa) == before


def test_determinize_matches_automata_lib_and_brute_force(
    nfa: ExtendedNFA,
) -> None:
    before = _snapshot(nfa)
    deterministic = nfa.determinize()
    oracle = DFA.from_nfa(_base_nfa(nfa))

    assert isinstance(deterministic, ExtendedDFA)
    assert deterministic is not nfa
    for word in _words():
        assert deterministic.accepts(word) is nfa.accepts(word)
        assert deterministic.accepts(word) is oracle.accepts_input(word)
    assert _snapshot(nfa) == before


def test_determinization_matches_oracle_for_200_random_nfas() -> None:
    generator = random.Random(33104)

    for case_number in range(200):
        names = tuple(
            f"q{index}" for index in range(generator.randint(1, 4))
        )
        transitions: dict[str, dict[str, set[str]]] = {}
        for state in names:
            paths: dict[str, set[str]] = {}
            for symbol in ("", *sorted(ALPHABET)):
                destinations = {
                    target
                    for target in names
                    if generator.random() < 0.28
                }
                if destinations:
                    paths[symbol] = destinations
            transitions[state] = paths
        machine = ExtendedNFA(
            states=frozenset(names),
            input_symbols=ALPHABET,
            transitions=transitions,
            initial_state=names[0],
            final_states=frozenset(
                state for state in names if generator.random() < 0.4
            ),
        )
        before = _snapshot(machine)
        deterministic = machine.determinize()
        oracle = DFA.from_nfa(_base_nfa(machine))

        assert deterministic.is_deterministic(), case_number
        for word in _words():
            assert deterministic.accepts(word) is machine.accepts(word), (
                case_number,
                word,
            )
            assert deterministic.accepts(word) is oracle.accepts_input(word), (
                case_number,
                word,
            )
        assert _snapshot(machine) == before, case_number


def test_state_elimination_to_regex_matches_nfa_oracle(
    nfa: ExtendedNFA,
) -> None:
    before = _snapshot(nfa)
    expression = nfa.to_regex()

    for word in _words():
        assert _regex_accepts(expression, word) is nfa.accepts(word)
    assert _snapshot(nfa) == before


@pytest.mark.parametrize(
    "factory",
    (
        _nfa_ab_with_epsilon,
        _nfa_epsilon_cycle,
        _nfa_epsilon_only,
        _nfa_a_plus,
        _nfa_empty,
    ),
)
def test_brzozowski_minimization_preserves_language(
    factory: Callable[[], ExtendedNFA],
) -> None:
    machine = factory()
    before = _snapshot(machine)
    minimized = machine.brzozowski_minimize()

    assert isinstance(minimized, ExtendedDFA)
    assert minimized.is_minimal()
    for word in _words():
        assert minimized.accepts(word) is machine.accepts(word)
    assert _snapshot(machine) == before


@pytest.fixture(
    params=(
        (_nfa_ab_with_epsilon, _nfa_a_plus),
        (_nfa_empty, _nfa_branching),
        (_nfa_epsilon_only, _nfa_a_plus),
        (_nfa_a_plus, _nfa_epsilon_only),
        (_nfa_branching, _nfa_complete),
    ),
    ids=("epsilon", "empty", "left-epsilon", "right-epsilon", "branching"),
)
def nfa_pair(request: pytest.FixtureRequest) -> tuple[ExtendedNFA, ExtendedNFA]:
    left_factory, right_factory = request.param
    return left_factory(), right_factory()


def test_concatenate_matches_split_language_oracle(
    nfa_pair: tuple[ExtendedNFA, ExtendedNFA],
) -> None:
    left, right = nfa_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    concatenated = left.concatenate(right)

    assert isinstance(concatenated, ExtendedNFA)
    for word in _words():
        expected = any(
            left.accepts(word[:index]) and right.accepts(word[index:])
            for index in range(len(word) + 1)
        )
        assert concatenated.accepts(word) is expected
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


@pytest.mark.parametrize(
    "factory",
    (
        _nfa_ab_with_epsilon,
        _nfa_epsilon_cycle,
        _nfa_epsilon_only,
        _nfa_a_plus,
        _nfa_empty,
    ),
)
def test_kleene_star_matches_bounded_concatenation_oracle(
    factory: Callable[[], ExtendedNFA],
) -> None:
    machine = factory()
    before = _snapshot(machine)
    starred = machine.kleene_star()

    assert isinstance(starred, ExtendedNFA)
    for word in _words():
        reachable_positions = {0}
        for start in range(len(word) + 1):
            if start not in reachable_positions:
                continue
            for end in range(start + 1, len(word) + 1):
                if machine.accepts(word[start:end]):
                    reachable_positions.add(end)
        expected = len(word) == 0 or len(word) in reachable_positions
        assert starred.accepts(word) is expected
    assert _snapshot(machine) == before


def _right_quotient_oracle(
    numerator: ExtendedNFA, divisor: ExtendedNFA, word: str
) -> bool:
    return any(
        divisor.accepts(suffix) and numerator.accepts(word + suffix)
        for suffix in _words()
    )


def _left_quotient_oracle(
    numerator: ExtendedNFA, divisor: ExtendedNFA, word: str
) -> bool:
    return any(
        divisor.accepts(prefix) and numerator.accepts(prefix + word)
        for prefix in _words()
    )


def test_right_quotient_matches_definition_and_automata_lib(
    nfa_pair: tuple[ExtendedNFA, ExtendedNFA],
) -> None:
    numerator, divisor = nfa_pair
    before_numerator = _snapshot(numerator)
    before_divisor = _snapshot(divisor)
    quotient = numerator.right_quotient(divisor)
    oracle = NFA.right_quotient(_base_nfa(numerator), _base_nfa(divisor))

    for word in _words(4):
        assert quotient.accepts(word) is _right_quotient_oracle(
            numerator, divisor, word
        )
        assert quotient.accepts(word) is oracle.accepts_input(word)
    assert _snapshot(numerator) == before_numerator
    assert _snapshot(divisor) == before_divisor


def test_left_quotient_matches_definition_and_automata_lib(
    nfa_pair: tuple[ExtendedNFA, ExtendedNFA],
) -> None:
    numerator, divisor = nfa_pair
    before_numerator = _snapshot(numerator)
    before_divisor = _snapshot(divisor)
    quotient = numerator.left_quotient(divisor)

    for word in _words(4):
        assert quotient.accepts(word) is _left_quotient_oracle(
            numerator, divisor, word
        )
    assert _snapshot(numerator) == before_numerator
    assert _snapshot(divisor) == before_divisor


def test_binary_nfa_operations_reject_different_alphabets() -> None:
    first = _nfa_a_plus()
    second = ExtendedNFA(
        states=frozenset({"q"}),
        input_symbols=frozenset({"a"}),
        transitions={"q": {"a": {"q"}}},
        initial_state="q",
        final_states=frozenset({"q"}),
    )

    for operation in (
        first.concatenate,
        first.left_quotient,
        first.right_quotient,
        first.union,
    ):
        with pytest.raises(ValueError, match="identical input alphabets"):
            operation(second)
