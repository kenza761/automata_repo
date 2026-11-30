"""Tests for language conversions and comparisons."""

import random
from collections.abc import Callable
from itertools import product
from typing import Any

import networkx as nx
import pytest

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA
from automata_extensions import ExtendedDFA, ExtendedGNFA, ExtendedNFA
from automata_extensions.fa.mixins.conversions import _labelled_graph


def _dfa_a_plus(partial: bool = False) -> ExtendedDFA:
    transitions = {
        "start": {"a": "final", "b": "dead"},
        "final": {"a": "final", "b": "dead"},
        "dead": {"a": "dead", "b": "dead"},
    }
    if partial:
        transitions = {
            state: {"a": paths["a"]} for state, paths in transitions.items()
        }
    return ExtendedDFA(
        states=frozenset(transitions),
        input_symbols=frozenset({"a", "b"}),
        transitions=transitions,
        initial_state="start",
        final_states=frozenset({"final"}),
        allow_partial=partial,
    )


def _dfa_finite_ab() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"s0", "s1", "s2", "dead"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "s0": {"a": "s1", "b": "dead"},
            "s1": {"a": "dead", "b": "s2"},
            "s2": {"a": "dead", "b": "dead"},
            "dead": {"a": "dead", "b": "dead"},
        },
        initial_state="s0",
        final_states=frozenset({"s2"}),
    )


def _dfa_empty() -> ExtendedDFA:
    return ExtendedDFA.empty_language(frozenset({"a", "b"}))


def _dfa_universal() -> ExtendedDFA:
    return ExtendedDFA.universal_language(frozenset({"a", "b"}))


def _dfa_epsilon_and_ab() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"s0", "s1", "s2", "dead"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "s0": {"a": "s1", "b": "dead"},
            "s1": {"a": "dead", "b": "s2"},
            "s2": {"a": "dead", "b": "dead"},
            "dead": {"a": "dead", "b": "dead"},
        },
        initial_state="s0",
        final_states=frozenset({"s0", "s2"}),
    )


def _nfa_a_plus() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q0", "q1", "q2", "dead"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "q0": {"": {"q1"}},
            "q1": {"a": {"q2"}},
            "q2": {"a": {"q2"}, "b": {"dead"}},
            "dead": {"a": {"dead"}, "b": {"dead"}},
        },
        initial_state="q0",
        final_states=frozenset({"q2"}),
    )


def _nfa_ab() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q0", "q1", "q2", "dead"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "q0": {"a": {"q1", "dead"}},
            "q1": {"b": {"q2"}},
            "q2": {},
            "dead": {"a": {"dead"}, "b": {"dead"}},
        },
        initial_state="q0",
        final_states=frozenset({"q2"}),
    )


def _nfa_complete() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={"q": {"a": {"q"}, "b": {"q"}}},
        initial_state="q",
        final_states=frozenset({"q"}),
    )


def _nfa_universal() -> ExtendedNFA:
    return ExtendedNFA.from_dfa(_dfa_universal())


def _gnfa(machine: ExtendedDFA | ExtendedNFA) -> ExtendedGNFA:
    return ExtendedGNFA.from_dfa(
        machine
        if isinstance(machine, ExtendedDFA)
        else ExtendedDFA.from_nfa(machine)
    )


@pytest.fixture(
    params=(
        _dfa_a_plus,
        _dfa_finite_ab,
        _dfa_empty,
        _nfa_a_plus,
        _nfa_ab,
    ),
    ids=("dfa-infinite", "dfa-finite", "dfa-empty", "nfa-epsilon", "nfa-branching"),
)
def automaton(request: pytest.FixtureRequest) -> Any:
    return request.param()


@pytest.fixture(
    params=(
        (_dfa_a_plus, _dfa_finite_ab),
        (_dfa_a_plus, _nfa_ab),
        (_dfa_empty, _dfa_universal),
        (_dfa_universal, _nfa_a_plus),
        (_dfa_a_plus, lambda: _gnfa(_dfa_finite_ab())),
    ),
    ids=("dfa-dfa", "dfa-nfa", "empty-universal", "universal-nfa", "dfa-gnfa"),
)
def dfa_pair(request: pytest.FixtureRequest) -> tuple[Any, Any]:
    left_factory, right_factory = request.param
    return left_factory(), right_factory()


@pytest.fixture(
    params=(
        (_nfa_a_plus, _nfa_ab),
        (_nfa_a_plus, _dfa_finite_ab),
        (_nfa_ab, lambda: _gnfa(_dfa_a_plus())),
        (_nfa_a_plus, _nfa_universal),
        (_nfa_complete, _nfa_ab),
    ),
    ids=("nfa-nfa", "nfa-dfa", "nfa-gnfa", "nfa-universal", "nfa-complete"),
)
def nfa_pair(request: pytest.FixtureRequest) -> tuple[Any, Any]:
    left_factory, right_factory = request.param
    return left_factory(), right_factory()


@pytest.fixture(
    params=(
        (_dfa_a_plus, _nfa_ab),
        (_nfa_a_plus, lambda: _gnfa(_dfa_a_plus())),
        (lambda: _gnfa(_dfa_a_plus()), _dfa_finite_ab),
        (_dfa_empty, _dfa_universal),
        (_nfa_ab, _nfa_a_plus),
    ),
    ids=("dfa-nfa", "nfa-gnfa", "gnfa-dfa", "empty-universal", "nfa-nfa"),
)
def general_pair(request: pytest.FixtureRequest) -> tuple[Any, Any]:
    left_factory, right_factory = request.param
    return left_factory(), right_factory()


def _accepts(machine: Any, word: str) -> bool:
    if hasattr(machine, "final_state"):
        expression = machine.to_regex()
        if expression is None:
            return False
        return NFA.from_regex(
            expression, input_symbols=machine.input_symbols
        ).accepts_input(word)
    return machine.accepts_input(word)


def _all_words(alphabet: frozenset[str], maximum_length: int = 6) -> list[str]:
    symbols = tuple(sorted(alphabet))
    words = [""]
    for length in range(1, maximum_length + 1):
        words.extend(
            "".join(word_symbols)
            for word_symbols in product(symbols, repeat=length)
        )
    return words


def _snapshot(machine: Any) -> Any:
    return machine.input_parameters


@pytest.mark.parametrize(
    "factory,expected",
    (
        (lambda: _dfa_a_plus(partial=True), False),
        (_dfa_a_plus, True),
        (_nfa_a_plus, False),
        (_nfa_complete, True),
        (
            lambda: ExtendedDFA(
                states=frozenset({"q"}),
                input_symbols=frozenset(),
                transitions={"q": {}},
                initial_state="q",
                final_states=frozenset({"q"}),
            ),
            True,
        ),
    ),
)
def test_is_complete_for_partial_complete_and_empty_alphabets(
    factory: Callable[[], Any], expected: bool
) -> None:
    machine = factory()
    before = _snapshot(machine)

    assert machine.is_complete() is expected
    assert _snapshot(machine) == before


def test_complete_preserves_language_and_does_not_mutate_input(automaton: Any) -> None:
    before = _snapshot(automaton)
    completed = automaton.complete()

    assert completed is not automaton
    assert completed.is_complete()
    assert type(completed) is type(automaton)
    for word in _all_words(frozenset(automaton.input_symbols)):
        assert _accepts(completed, word) == _accepts(automaton, word)
    assert _snapshot(automaton) == before


@pytest.mark.parametrize(
    "factory",
    (
        _nfa_a_plus,
        _nfa_ab,
        _nfa_complete,
        _nfa_universal,
        lambda: ExtendedNFA.from_dfa(_dfa_empty()),
    ),
)
def test_nfa_complete_preserves_language_and_does_not_mutate_input(
    factory: Callable[[], ExtendedNFA],
) -> None:
    automaton = factory()
    before = _snapshot(automaton)
    completed = automaton.complete()

    assert completed is not automaton
    assert isinstance(completed, ExtendedNFA)
    assert completed.is_complete()
    for word in _all_words(frozenset(automaton.input_symbols)):
        assert _accepts(completed, word) is _accepts(automaton, word)
    assert _snapshot(automaton) == before


def test_complete_rejects_a_trap_state_name_that_already_exists() -> None:
    with pytest.raises(ValueError, match="already exists"):
        _nfa_a_plus().complete(trap_state="q0")


def test_complement_accepts_exactly_the_rejected_words(automaton: Any) -> None:
    before = _snapshot(automaton)
    complemented = automaton.complement()

    assert complemented.is_complete()
    for word in _all_words(frozenset(automaton.input_symbols)):
        assert complemented.accepts(word) is not _accepts(automaton, word)
    assert _snapshot(automaton) == before


def test_cartesian_product_explores_only_reachable_pairs(
    general_pair: tuple[Any, Any],
) -> None:
    left, right = general_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    product_dfa = left.cartesian_product(
        right, lambda left_final, right_final: left_final ^ right_final
    )

    assert isinstance(product_dfa, ExtendedDFA)
    assert product_dfa.is_complete()
    graph = nx.DiGraph()
    graph.add_nodes_from(product_dfa.states)
    graph.add_edges_from(
        (source, target)
        for source, target, _ in product_dfa.iter_transitions()
    )
    assert nx.descendants(graph, product_dfa.initial_state) | {
        product_dfa.initial_state
    } == set(product_dfa.states)
    for word in _all_words(frozenset(left.input_symbols)):
        assert product_dfa.accepts(word) is (
            _accepts(left, word) ^ _accepts(right, word)
        )
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


@pytest.mark.parametrize("operation", ("union", "intersection"))
def test_nfa_boolean_operations_preserve_language_and_require_equal_alphabets(
    nfa_pair: tuple[Any, Any], operation: str
) -> None:
    left, right = nfa_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    result = getattr(left, operation)(right)

    assert isinstance(result, type(left))
    for word in _all_words(frozenset(left.input_symbols)):
        expected = (
            _accepts(left, word) or _accepts(right, word)
            if operation == "union"
            else _accepts(left, word) and _accepts(right, word)
        )
        assert _accepts(result, word) is expected
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


@pytest.mark.parametrize(
    "operation,expected",
    (
        ("union", lambda left, right: left or right),
        ("intersection", lambda left, right: left and right),
        ("difference", lambda left, right: left and not right),
    ),
)
def test_dfa_boolean_operations_match_brute_force_oracle(
    dfa_pair: tuple[Any, Any],
    operation: str,
    expected: Callable[[bool, bool], bool],
) -> None:
    left, right = dfa_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    result = getattr(left, operation)(right)

    for word in _all_words(frozenset(left.input_symbols)):
        assert _accepts(result, word) is expected(
            _accepts(left, word), _accepts(right, word)
        )
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


def test_nfa_difference_and_language_subset_match_dfa_oracle(
    general_pair: tuple[Any, Any],
) -> None:
    left, right = general_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    result = left.difference(right)
    left_dfa = DFA.from_nfa(
        NFA(
            states=left.states,
            input_symbols=left.input_symbols,
            transitions=left.transitions,
            initial_state=left.initial_state,
            final_states=left.final_states,
        )
    ) if isinstance(left, NFA) else None
    right_dfa = DFA.from_nfa(
        NFA(
            states=right.states,
            input_symbols=right.input_symbols,
            transitions=right.transitions,
            initial_state=right.initial_state,
            final_states=right.final_states,
        )
    ) if isinstance(right, NFA) else None

    for word in _all_words(frozenset(left.input_symbols)):
        assert _accepts(result, word) is (
            _accepts(left, word) and not _accepts(right, word)
        )
    if left_dfa is not None and right_dfa is not None:
        assert left_dfa.issubset(right_dfa) is left.is_subset(right)
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


def test_subset_and_equivalence_match_language_oracles(
    general_pair: tuple[Any, Any],
) -> None:
    left, right = general_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    left_language = [_accepts(left, word) for word in _all_words(left.input_symbols)]
    right_language = [
        _accepts(right, word) for word in _all_words(right.input_symbols)
    ]

    assert left.is_subset(right) is all(
        not left_word or right_word
        for left_word, right_word in zip(left_language, right_language)
    )
    assert left.is_equivalent(right) is (left_language == right_language)
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


def test_counterexample_is_shortest_and_distinguishes_languages(
    general_pair: tuple[Any, Any],
) -> None:
    left, right = general_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    witness = left.counterexample(right)

    if witness is None:
        assert left.is_equivalent(right)
    else:
        assert _accepts(left, witness) is not _accepts(right, witness)
        shorter_words = (
            []
            if not witness
            else _all_words(
                frozenset(left.input_symbols), len(witness) - 1
            )
        )
        assert all(
            _accepts(left, word) == _accepts(right, word)
            for word in shorter_words
        )
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


def test_dfa_issubset_wrapper_matches_brute_force_oracle(
    dfa_pair: tuple[Any, Any],
) -> None:
    dfa, other = dfa_pair
    before_dfa = _snapshot(dfa)
    before_other = _snapshot(other)
    expected = all(
        not _accepts(dfa, word) or _accepts(other, word)
        for word in _all_words(frozenset(dfa.input_symbols))
    )

    assert dfa.issubset(other) is expected
    assert _snapshot(dfa) == before_dfa
    assert _snapshot(other) == before_other


@pytest.mark.parametrize(
    "factory",
    (
        _nfa_a_plus,
        _nfa_ab,
        _nfa_complete,
        _nfa_universal,
        lambda: ExtendedNFA.from_dfa(_dfa_empty()),
    ),
)
def test_nfa_reverse_matches_reversed_words_and_preserves_input(
    factory: Callable[[], ExtendedNFA],
) -> None:
    machine = factory()
    before = _snapshot(machine)
    reversed_machine = machine.reverse()

    for word in _all_words(frozenset(machine.input_symbols)):
        assert _accepts(reversed_machine, word) is _accepts(
            machine, word[::-1]
        )
    assert _snapshot(machine) == before


def test_isomorphism_is_structural_and_ignores_state_names() -> None:
    original = _dfa_a_plus()
    renamed = ExtendedDFA(
        states=frozenset({"x", "y", "z"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "x": {"a": "y", "b": "z"},
            "y": {"a": "y", "b": "z"},
            "z": {"a": "z", "b": "z"},
        },
        initial_state="x",
        final_states=frozenset({"y"}),
    )

    assert original.is_isomorphic(renamed)
    assert not original.is_isomorphic(_dfa_a_plus(partial=True))
    assert original.is_equivalent(_dfa_a_plus(partial=True))


def test_isomorphism_matches_networkx_node_and_edge_labels(
    general_pair: tuple[Any, Any],
) -> None:
    left, right = general_pair
    before_left = _snapshot(left)
    before_right = _snapshot(right)
    expected = nx.algorithms.isomorphism.DiGraphMatcher(
        _labelled_graph(left),
        _labelled_graph(right),
        node_match=lambda lhs, rhs: lhs == rhs,
        edge_match=lambda lhs, rhs: lhs["labels"] == rhs["labels"],
    ).is_isomorphic()

    assert left.is_isomorphic(right) is expected
    assert _snapshot(left) == before_left
    assert _snapshot(right) == before_right


@pytest.mark.parametrize(
    "factory,expected",
    (
        (_dfa_universal, True),
        (_dfa_empty, False),
        (_dfa_a_plus, False),
        (_nfa_universal, True),
        (lambda: _gnfa(_dfa_universal()), True),
    ),
)
def test_is_universal_matches_dfa_complement_oracle(
    factory: Callable[[], Any], expected: bool
) -> None:
    machine = factory()
    before = _snapshot(machine)
    reference = machine.complement().is_empty()

    assert machine.is_universal() is expected
    assert machine.is_universal() is reference
    assert _snapshot(machine) == before


@pytest.mark.parametrize(
    "factory,expected",
    (
        (lambda: _dfa_a_plus(partial=True), True),
        (_dfa_a_plus, True),
        (_nfa_a_plus, False),
        (
            lambda: ExtendedNFA(
                states=frozenset({"s", "a", "b"}),
                input_symbols=frozenset({"x"}),
                transitions={"s": {"x": {"a", "b"}}, "a": {}, "b": {}},
                initial_state="s",
                final_states=frozenset({"a"}),
            ),
            False,
        ),
        (lambda: _gnfa(_dfa_a_plus()), False),
    ),
)
def test_is_deterministic_handles_dfa_nfa_and_gnfa(
    factory: Callable[[], Any], expected: bool
) -> None:
    machine = factory()
    before = _snapshot(machine)

    assert machine.is_deterministic() is expected
    assert _snapshot(machine) == before


def test_reverse_matches_reversed_words(automaton: Any) -> None:
    before = _snapshot(automaton)
    reversed_automaton = automaton.reverse()

    for word in _all_words(frozenset(automaton.input_symbols)):
        assert _accepts(reversed_automaton, word) is _accepts(
            automaton, word[::-1]
        )
    assert _snapshot(automaton) == before


def test_is_prefix_closed_matches_prefix_membership(automaton: Any) -> None:
    before = _snapshot(automaton)
    expected = all(
        not _accepts(automaton, word)
        or all(_accepts(automaton, word[:index]) for index in range(len(word) + 1))
        for word in _all_words(frozenset(automaton.input_symbols))
    )

    assert automaton.is_prefix_closed() is expected
    assert _snapshot(automaton) == before


def test_largest_prefix_closed_sublanguage_is_maximal(automaton: Any) -> None:
    before = _snapshot(automaton)
    largest = automaton.largest_prefix_closed_sublanguage()

    assert isinstance(largest, ExtendedDFA)
    assert largest.is_prefix_closed()
    for word in _all_words(frozenset(automaton.input_symbols)):
        expected = _accepts(automaton, word) and all(
            _accepts(automaton, word[:index])
            for index in range(len(word) + 1)
        )
        assert largest.accepts(word) is expected
    assert _snapshot(automaton) == before


def test_is_prefix_closed_gnfa_and_is_complete_gnfa_scope() -> None:
    machine = _gnfa(_dfa_universal())

    assert machine.is_prefix_closed()
    with pytest.raises(TypeError, match="GNFA"):
        machine.is_complete()
    with pytest.raises(TypeError, match="GNFA"):
        machine.complete()


def test_different_alphabets_raise_clear_errors() -> None:
    left = _dfa_a_plus()
    right = ExtendedDFA(
        states=frozenset({"q"}),
        input_symbols=frozenset({"a"}),
        transitions={"q": {"a": "q"}},
        initial_state="q",
        final_states=frozenset({"q"}),
    )

    operations = (
        lambda: left.cartesian_product(
            right, lambda left_final, right_final: left_final and right_final
        ),
        lambda: left.union(right),
        lambda: left.intersection(right),
        lambda: left.difference(right),
        lambda: left.issubset(right),
        lambda: left.is_subset(right),
        lambda: left.is_equivalent(right),
        lambda: left.is_isomorphic(right),
        lambda: left.counterexample(right),
    )
    for operation in operations:
        with pytest.raises(ValueError, match="identical input alphabets"):
            operation()

    with pytest.raises(ValueError, match="identical input alphabets"):
        _nfa_a_plus().union(
            ExtendedNFA(
                states=frozenset({"q"}),
                input_symbols=frozenset({"a"}),
                transitions={"q": {"a": {"q"}}},
                initial_state="q",
                final_states=frozenset({"q"}),
            )
        )


def test_universal_language_classmethod_builds_extended_dfa() -> None:
    machine = ExtendedDFA.universal_language(frozenset({"a", "b"}))

    assert isinstance(machine, ExtendedDFA)
    assert machine.is_universal()
    assert machine.is_complete()


def test_all_conversion_operations_against_200_random_dfa_pairs() -> None:
    generator = random.Random(9202)
    symbols = frozenset({"a", "b"})
    sample_words = _all_words(symbols)
    sink = object()

    def random_dfa() -> ExtendedDFA:
        state_names = tuple(
            f"s{index}" for index in range(generator.randint(1, 4))
        )
        transitions = {
            state: {
                symbol: generator.choice(state_names)
                for symbol in symbols
                if generator.random() < 0.8
            }
            for state in state_names
        }
        return ExtendedDFA(
            states=frozenset(state_names),
            input_symbols=symbols,
            transitions=transitions,
            initial_state=state_names[0],
            final_states=frozenset(
                state for state in state_names if generator.random() < 0.4
            ),
            allow_partial=True,
        )

    def is_subset_oracle(left: ExtendedDFA, right: ExtendedDFA) -> bool:
        initial = (left.initial_state, right.initial_state)
        reached = {initial}
        pending = [initial]
        while pending:
            left_state, right_state = pending.pop()
            if (
                left_state in left.final_states
                and right_state not in right.final_states
            ):
                return False
            for symbol in symbols:
                next_pair = (
                    left.transitions.get(left_state, {}).get(symbol, sink),
                    right.transitions.get(right_state, {}).get(symbol, sink),
                )
                if next_pair not in reached:
                    reached.add(next_pair)
                    pending.append(next_pair)
        return True

    def is_universal_oracle(machine: ExtendedDFA) -> bool:
        reached = {machine.initial_state}
        pending = [machine.initial_state]
        while pending:
            state = pending.pop()
            if state not in machine.final_states:
                return False
            for symbol in symbols:
                destination = machine.transitions.get(state, {}).get(symbol, sink)
                if destination not in reached:
                    reached.add(destination)
                    pending.append(destination)
        return True

    def isomorphic_oracle(left: ExtendedDFA, right: ExtendedDFA) -> bool:
        def labelled_graph(machine: ExtendedDFA) -> nx.MultiDiGraph:
            graph = nx.MultiDiGraph()
            for state in machine.states:
                graph.add_node(
                    state,
                    initial=state == machine.initial_state,
                    final=state in machine.final_states,
                )
            for source, paths in machine.transitions.items():
                for symbol, destination in paths.items():
                    graph.add_edge(source, destination, symbol=symbol)
            return graph

        node_match = nx.algorithms.isomorphism.categorical_node_match(
            ("initial", "final"), (False, False)
        )
        edge_match = nx.algorithms.isomorphism.categorical_multiedge_match(
            "symbol", None
        )
        return nx.is_isomorphic(
            labelled_graph(left),
            labelled_graph(right),
            node_match=node_match,
            edge_match=edge_match,
        )

    for case_number in range(200):
        left = random_dfa()
        right = random_dfa()
        before_left = _snapshot(left)
        before_right = _snapshot(right)
        completed = left.complete()
        complement = left.complement()
        union = left.union(right)
        intersection = left.intersection(right)
        difference = left.difference(right)
        product_dfa = left.cartesian_product(
            right, lambda left_final, right_final: left_final ^ right_final
        )
        witness = left.counterexample(right)
        equivalent = left.is_equivalent(right)

        assert left.is_complete() is all(
            symbol in left.transitions[state]
            for state in left.states
            for symbol in left.input_symbols
        )
        assert left.is_subset(right) is is_subset_oracle(left, right), case_number
        assert left.issubset(right) is is_subset_oracle(left, right), case_number
        assert left.is_equivalent(right) is (
            is_subset_oracle(left, right) and is_subset_oracle(right, left)
        ), case_number
        assert left.is_universal() is is_universal_oracle(left), case_number
        assert left.is_isomorphic(right) is isomorphic_oracle(left, right), (
            case_number,
        )
        assert completed.is_complete()
        assert left.is_subset(left)
        assert left.is_equivalent(left)
        assert left.is_deterministic()
        assert complement.is_complete()
        assert equivalent is (witness is None)

        if witness is None:
            assert equivalent
        else:
            assert _accepts(left, witness) is not _accepts(right, witness)

        for word in sample_words:
            lhs = _accepts(left, word)
            rhs = _accepts(right, word)
            assert _accepts(completed, word) is lhs, case_number
            assert _accepts(complement, word) is not lhs, case_number
            assert _accepts(union, word) is (lhs or rhs), case_number
            assert _accepts(intersection, word) is (lhs and rhs), case_number
            assert _accepts(difference, word) is (lhs and not rhs), case_number
            assert product_dfa.accepts(word) is (lhs ^ rhs), case_number
            assert _accepts(left.reverse(), word) is _accepts(left, word[::-1]), (
                case_number,
                word,
            )
        assert left.is_prefix_closed() is all(
            not _accepts(left, word)
            or all(
                _accepts(left, word[:index])
                for index in range(len(word) + 1)
            )
            for word in sample_words
        ), case_number
        largest = left.largest_prefix_closed_sublanguage()
        assert all(
            largest.accepts(word)
            is (
                _accepts(left, word)
                and all(
                    _accepts(left, word[:index])
                    for index in range(len(word) + 1)
                )
            )
            for word in sample_words
        ), case_number
        assert _snapshot(left) == before_left
        assert _snapshot(right) == before_right
