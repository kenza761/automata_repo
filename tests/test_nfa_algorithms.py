"""Tests for epsilon-NFA conversions and language constructions."""

import random
from collections.abc import Callable
from itertools import product

import networkx as nx
import pytest

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA
from automata_extensions import ExtendedDFA, ExtendedGNFA, ExtendedNFA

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


def _epsilon_closure(
    machine: ExtendedNFA, states: frozenset[str]
) -> frozenset[str]:
    reached = set(states)
    pending = list(states)
    while pending:
        state = pending.pop()
        for destination in machine.transitions[state].get("", ()):
            if destination not in reached:
                reached.add(destination)
                pending.append(destination)
    return frozenset(reached)


def _advance(
    machine: ExtendedNFA, states: frozenset[str], symbol: str
) -> frozenset[str]:
    destinations = {
        destination
        for state in states
        for destination in machine.transitions[state].get(symbol, ())
    }
    return _epsilon_closure(machine, frozenset(destinations))


def _accepts_from_active(
    machine: ExtendedNFA, states: frozenset[str], word: str
) -> bool:
    active = states
    for symbol in word:
        active = _advance(machine, active, symbol)
    return bool(active & machine.final_states)


def _exact_left_quotient_oracle(
    numerator: ExtendedNFA, divisor: ExtendedNFA, word: str
) -> bool:
    initial = (
        _epsilon_closure(divisor, frozenset({divisor.initial_state})),
        _epsilon_closure(numerator, frozenset({numerator.initial_state})),
    )
    reached = {initial}
    pending = [initial]
    while pending:
        divisor_states, numerator_states = pending.pop()
        if (
            divisor_states & divisor.final_states
            and _accepts_from_active(numerator, numerator_states, word)
        ):
            return True
        for symbol in ALPHABET:
            next_pair = (
                _advance(divisor, divisor_states, symbol),
                _advance(numerator, numerator_states, symbol),
            )
            if next_pair not in reached:
                reached.add(next_pair)
                pending.append(next_pair)
    return False


def _exact_right_quotient_oracle(
    numerator: ExtendedNFA, divisor: ExtendedNFA, word: str
) -> bool:
    initial = (
        _epsilon_closure(
            numerator,
            frozenset({numerator.initial_state}),
        ),
        _epsilon_closure(divisor, frozenset({divisor.initial_state})),
    )
    for symbol in word:
        initial = (
            _advance(numerator, initial[0], symbol),
            initial[1],
        )

    reached = {initial}
    pending = [initial]
    while pending:
        numerator_states, divisor_states = pending.pop()
        if (
            numerator_states & numerator.final_states
            and divisor_states & divisor.final_states
        ):
            return True
        for symbol in ALPHABET:
            next_pair = (
                _advance(numerator, numerator_states, symbol),
                _advance(divisor, divisor_states, symbol),
            )
            if next_pair not in reached:
                reached.add(next_pair)
                pending.append(next_pair)
    return False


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


def test_single_nfa_conversions_against_200_random_nfas() -> None:
    generator = random.Random(33105)
    sample_words = _words()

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
        base = _base_nfa(machine)
        eliminated = machine.eliminate_lambda()
        eliminated_oracle = NFA.eliminate_lambda(base)
        reversed_machine = machine.reverse()
        minimized = machine.brzozowski_minimize()
        trimmed = machine.trim()
        completed = machine.complete()
        complement = machine.complement()
        residual = machine.residual_automaton()
        prefix_closed_part = machine.largest_prefix_closed_sublanguage()
        expression = machine.to_regex()
        grammar = machine.to_regular_grammar()
        grammar_automaton = ExtendedNFA.from_regular_grammar(grammar)
        dfa_oracle = DFA.from_nfa(base)
        generalized = ExtendedGNFA.from_nfa(base)
        generalized_before = _snapshot(generalized)
        generalized_expression = generalized.to_regex()
        generalized_oracle = (
            NFA.from_regex(
                generalized_expression, input_symbols=ALPHABET
            )
            if generalized_expression is not None
            else NFA.from_dfa(DFA.empty_language(ALPHABET))
        )

        epsilon_graph = nx.DiGraph()
        epsilon_graph.add_nodes_from(machine.states)
        epsilon_graph.add_edges_from(
            (source, target)
            for source, paths in machine.transitions.items()
            for target in paths.get("", ())
        )
        for state in machine.states:
            expected_closure = {state} | nx.descendants(epsilon_graph, state)
            assert machine.epsilon_closure(state) == frozenset(
                expected_closure
            ), (case_number, state)

        oracle_graph = nx.DiGraph()
        oracle_graph.add_nodes_from(generalized_oracle.states)
        oracle_graph.add_edges_from(
            (source, destination)
            for source, paths in generalized_oracle.transitions.items()
            for destinations in paths.values()
            for destination in destinations
        )
        oracle_accessible = nx.descendants(
            oracle_graph, generalized_oracle.initial_state
        ) | {generalized_oracle.initial_state}
        dfa_graph = nx.DiGraph()
        dfa_graph.add_nodes_from(dfa_oracle.states)
        dfa_graph.add_edges_from(
            (source, destination)
            for source, paths in dfa_oracle.transitions.items()
            for destination in paths.values()
        )
        dfa_accessible = nx.descendants(
            dfa_graph, dfa_oracle.initial_state
        ) | {dfa_oracle.initial_state}
        reverse_dfa_graph = dfa_graph.reverse(copy=True)
        dfa_coaccessible: set[str] = set()
        for final_state in dfa_oracle.final_states:
            dfa_coaccessible.update(
                nx.descendants(reverse_dfa_graph, final_state)
            )
            dfa_coaccessible.add(final_state)
        dfa_useful = dfa_accessible & dfa_coaccessible
        expected_prefix_closed = all(
            state in dfa_oracle.final_states for state in dfa_useful
        )
        expected_deterministic = all(
            "" not in paths
            and all(len(paths.get(symbol, ())) <= 1 for symbol in ALPHABET)
            for paths in machine.transitions.values()
        )
        assert all(
            "" not in paths for paths in eliminated.transitions.values()
        ), case_number
        assert minimized.is_minimal(), case_number
        assert trimmed.is_trim(), case_number
        assert machine.is_complete() is all(
            machine.transitions[state].get(symbol)
            for state in machine.states
            for symbol in ALPHABET
        ), case_number
        assert completed.is_complete(), case_number
        assert machine.is_deterministic() is expected_deterministic, case_number
        assert machine.is_universal() is dfa_oracle.complement().isempty(), (
            case_number,
        )
        assert machine.is_prefix_closed() is expected_prefix_closed, case_number
        assert residual.is_complete() and residual.is_minimal(), case_number
        assert machine.is_empty() is dfa_oracle.isempty(), case_number
        assert machine.is_finite() is dfa_oracle.isfinite(), case_number
        assert generalized.is_empty() is generalized_oracle.final_states.isdisjoint(
            oracle_accessible
        ), case_number
        assert generalized.is_finite() is DFA.from_nfa(
            generalized_oracle
        ).isfinite(), case_number
        for word in sample_words:
            expected = machine.accepts(word)
            assert machine.accepts(word) is base.accepts_input(word), (
                case_number,
                word,
            )
            active = _epsilon_closure(
                machine, frozenset({machine.initial_state})
            )
            expected_trace = [active]
            for symbol in word:
                active = _advance(machine, active, symbol)
                expected_trace.append(active)
            assert machine.trace(word) == tuple(expected_trace), (
                case_number,
                word,
            )
            assert eliminated.accepts(word) is expected, (case_number, word)
            assert eliminated.accepts(word) is eliminated_oracle.accepts_input(
                word
            ), (case_number, word)
            assert reversed_machine.accepts(word) is machine.accepts(
                word[::-1]
            ), (case_number, word)
            assert minimized.accepts(word) is expected, (case_number, word)
            assert trimmed.accepts(word) is expected, (case_number, word)
            assert completed.accepts(word) is expected, (case_number, word)
            assert complement.accepts(word) is not expected, (case_number, word)
            assert residual.accepts(word) is expected, (case_number, word)
            assert prefix_closed_part.accepts(word) is (
                expected
                and all(
                    machine.accepts(word[:index])
                    for index in range(len(word) + 1)
                )
            ), (case_number, word)
            assert _regex_accepts(expression, word) is expected, (
                case_number,
                word,
                expression,
            )
            assert bool(grammar.derivation_trees(word)) is expected, (
                case_number,
                word,
            )
            assert grammar_automaton.accepts(word) is expected, (
                case_number,
                word,
            )
            assert generalized_oracle.accepts_input(word) is expected, (
                case_number,
                word,
                generalized_expression,
            )
        assert _snapshot(machine) == before, case_number
        assert _snapshot(generalized) == generalized_before, case_number


def test_binary_nfa_operations_against_200_random_pairs() -> None:
    generator = random.Random(33106)
    sample_words = _words()

    def random_nfa() -> ExtendedNFA:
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
        return ExtendedNFA(
            states=frozenset(names),
            input_symbols=ALPHABET,
            transitions=transitions,
            initial_state=names[0],
            final_states=frozenset(
                state for state in names if generator.random() < 0.4
            ),
        )

    for case_number in range(200):
        left, right = random_nfa(), random_nfa()
        before_left, before_right = _snapshot(left), _snapshot(right)
        union = left.union(right)
        intersection = left.intersection(right)
        difference = left.difference(right)
        product = left.cartesian_product(
            right, lambda left_final, right_final: left_final ^ right_final
        )
        concatenated = left.concatenate(right)
        starred = left.kleene_star()
        left_quotient = left.left_quotient(right)
        right_quotient = left.right_quotient(right)
        left_dfa_oracle = DFA.from_nfa(_base_nfa(left))
        right_dfa_oracle = DFA.from_nfa(_base_nfa(right))
        expected_subset = left_dfa_oracle.issubset(right_dfa_oracle)
        expected_equivalent = (
            expected_subset and right_dfa_oracle.issubset(left_dfa_oracle)
        )
        witness = left.counterexample(right)

        assert left.is_subset(right) is expected_subset, case_number
        assert left.is_equivalent(right) is expected_equivalent, case_number
        assert (witness is None) is expected_equivalent, case_number
        if witness is not None:
            assert left.accepts(witness) is not right.accepts(witness), (
                case_number,
                witness,
            )

        for word in sample_words:
            left_accepts = left.accepts(word)
            right_accepts = right.accepts(word)
            assert union.accepts(word) is (left_accepts or right_accepts), (
                case_number,
                word,
            )
            assert intersection.accepts(word) is (
                left_accepts and right_accepts
            ), (case_number, word)
            assert difference.accepts(word) is (
                left_accepts and not right_accepts
            ), (case_number, word)
            assert product.accepts(word) is (left_accepts ^ right_accepts), (
                case_number,
                word,
            )
            assert concatenated.accepts(word) is any(
                left.accepts(word[:index])
                and right.accepts(word[index:])
                for index in range(len(word) + 1)
            ), (case_number, word)
            assert left_quotient.accepts(word) is (
                _exact_left_quotient_oracle(left, right, word)
            ), (case_number, word)
            assert right_quotient.accepts(word) is (
                _exact_right_quotient_oracle(left, right, word)
            ), (case_number, word)

            if not word:
                expected_star = True
            else:
                reachable_positions = {0}
                for start in range(len(word)):
                    if start not in reachable_positions:
                        continue
                    for end in range(start + 1, len(word) + 1):
                        if left.accepts(word[start:end]):
                            reachable_positions.add(end)
                expected_star = len(word) in reachable_positions
            assert starred.accepts(word) is expected_star, (
                case_number,
                word,
            )

        assert _snapshot(left) == before_left, case_number
        assert _snapshot(right) == before_right, case_number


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
