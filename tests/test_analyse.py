"""Tests for finite-automaton graph and language analysis."""

import random
from itertools import product
from typing import Any

import networkx as nx
import pytest

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA
from automata_extensions import ExtendedDFA, ExtendedGNFA, ExtendedNFA


def _dfa() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"q0", "q1", "dead", "away"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "q0": {"a": "q1", "b": "dead"},
            "q1": {"a": "q1", "b": "dead"},
            "dead": {"a": "dead", "b": "dead"},
            "away": {"a": "away", "b": "away"},
        },
        initial_state="q0",
        final_states=frozenset({"q1"}),
    )


def _nfa() -> ExtendedNFA:
    return ExtendedNFA(
        states=frozenset({"q0", "q1", "q2", "dead", "away"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "q0": {"": {"q1"}, "b": {"dead"}},
            "q1": {"a": {"q2"}},
            "q2": {"a": {"q2"}},
            "dead": {"b": {"dead"}},
            "away": {"b": {"away"}},
        },
        initial_state="q0",
        final_states=frozenset({"q2"}),
    )


def _empty_dfa() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"only"}),
        input_symbols=frozenset({"a"}),
        transitions={"only": {"a": "only"}},
        initial_state="only",
        final_states=frozenset(),
    )


def _single_dfa() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"only"}),
        input_symbols=frozenset(),
        transitions={"only": {}},
        initial_state="only",
        final_states=frozenset({"only"}),
    )


@pytest.fixture(
    params=("dfa", "nfa", "empty", "single", "gnfa"),
    ids=("dfa", "nfa", "empty-language", "single-state", "gnfa"),
)
def automaton(request: pytest.FixtureRequest) -> Any:
    """Provide deterministic, nondeterministic, boundary, and GNFA examples."""
    if request.param == "dfa":
        return _dfa()
    if request.param == "nfa":
        return _nfa()
    if request.param == "empty":
        return _empty_dfa()
    if request.param == "single":
        return _single_dfa()
    return ExtendedGNFA.from_dfa(_dfa())


def _graph(automaton: Any) -> nx.DiGraph:
    graph = nx.DiGraph()
    graph.add_nodes_from(automaton.states)
    graph.add_edges_from(
        (source, target)
        for source, target, _ in automaton.iter_transitions()
    )
    return graph


def _language_accepts(automaton: Any, word: str) -> bool:
    if hasattr(automaton, "final_state"):
        expression = automaton.to_regex()
        if expression is None:
            return False
        reference = NFA.from_regex(
            expression, input_symbols=automaton.input_symbols
        )
        return reference.accepts_input(word)
    return automaton.accepts_input(word)


def _words(alphabet: frozenset[str], maximum_length: int = 6) -> list[str]:
    words = [""]
    symbols = tuple(alphabet)
    for length in range(1, maximum_length + 1):
        words.extend(
            "".join(symbols_for_word)
            for symbols_for_word in product(symbols, repeat=length)
        )
    return words


def _snapshot(automaton: Any) -> Any:
    return automaton.input_parameters


@pytest.mark.parametrize("method_name", ("dfs_iterative", "dfs_recursive", "bfs"))
def test_traversals_visit_exactly_the_reachable_component(
    automaton: Any, method_name: str
) -> None:
    before = _snapshot(automaton)
    traversal = getattr(automaton, method_name)()
    expected = nx.descendants(_graph(automaton), automaton.initial_state)
    expected.add(automaton.initial_state)

    assert traversal[0] == automaton.initial_state
    assert len(traversal) == len(set(traversal))
    assert set(traversal) == expected
    assert _snapshot(automaton) == before


def test_reachable_states_from_matches_graph_reachability(automaton: Any) -> None:
    before = _snapshot(automaton)
    state = automaton.initial_state
    expected = nx.descendants(_graph(automaton), state) | {state}

    assert automaton.reachable_states_from(state) == frozenset(expected)
    assert _snapshot(automaton) == before


def test_accessible_states_matches_graph_reachability(automaton: Any) -> None:
    before = _snapshot(automaton)
    expected = nx.descendants(_graph(automaton), automaton.initial_state)
    expected.add(automaton.initial_state)

    assert automaton.accessible_states() == frozenset(expected)
    assert _snapshot(automaton) == before


def test_is_accessible_matches_graph_oracle(automaton: Any) -> None:
    before = _snapshot(automaton)
    graph = _graph(automaton)
    state = "away" if "away" in automaton.states else automaton.initial_state
    expected = nx.has_path(graph, automaton.initial_state, state)

    assert automaton.is_accessible(state) is expected
    assert _snapshot(automaton) == before


def test_coaccessible_states_matches_reverse_graph_reachability(
    automaton: Any,
) -> None:
    before = _snapshot(automaton)
    graph = _graph(automaton).reverse(copy=True)
    expected: set[Any] = set()
    for final_state in automaton.final_states:
        expected.update(nx.descendants(graph, final_state))
        expected.add(final_state)

    assert automaton.coaccessible_states() == frozenset(expected)
    assert _snapshot(automaton) == before


def test_is_coaccessible_matches_graph_oracle(automaton: Any) -> None:
    before = _snapshot(automaton)
    graph = _graph(automaton)
    state = "away" if "away" in automaton.states else automaton.initial_state
    expected = any(
        nx.has_path(graph, state, final_state)
        for final_state in automaton.final_states
    )

    assert automaton.is_coaccessible(state) is expected
    assert _snapshot(automaton) == before


def test_useful_states_matches_accessible_and_coaccessible_intersection(
    automaton: Any,
) -> None:
    before = _snapshot(automaton)
    graph = _graph(automaton)
    accessible = nx.descendants(graph, automaton.initial_state)
    accessible.add(automaton.initial_state)
    reverse_graph = graph.reverse(copy=True)
    coaccessible: set[Any] = set()
    for final_state in automaton.final_states:
        coaccessible.update(nx.descendants(reverse_graph, final_state))
        coaccessible.add(final_state)

    assert automaton.useful_states() == frozenset(accessible & coaccessible)
    assert _snapshot(automaton) == before


def test_trim_preserves_language_and_returns_a_new_trim_automaton(
    automaton: Any,
) -> None:
    before = _snapshot(automaton)
    trimmed = automaton.trim()

    for word in _words(frozenset(automaton.input_symbols)):
        assert _language_accepts(trimmed, word) == _language_accepts(automaton, word)
    assert trimmed is not automaton
    assert trimmed.is_trim()
    assert _snapshot(automaton) == before


def test_is_trim_matches_expected_trimmed_and_untrimmed_examples(
    automaton: Any,
) -> None:
    before = _snapshot(automaton)

    assert automaton.trim().is_trim()
    if "away" in automaton.states:
        assert not automaton.is_trim()
    else:
        assert automaton.is_trim()
    assert _snapshot(automaton) == before


def test_predecessor_states_matches_direct_incoming_edges(automaton: Any) -> None:
    before = _snapshot(automaton)
    target = next(iter(automaton.final_states), automaton.initial_state)
    expected = {
        source
        for source, destination in _graph(automaton).edges
        if destination == target
    }

    assert automaton.predecessor_states(target) == frozenset(expected)
    assert _snapshot(automaton) == before


def test_induced_subautomaton_restricts_states_and_edges(automaton: Any) -> None:
    before = _snapshot(automaton)
    retained = set(automaton.states)
    retained.discard("away")
    induced = automaton.induced_subautomaton(frozenset(retained))

    assert induced is not automaton
    assert induced.states == frozenset(retained)
    assert all(
        source in retained and target in retained
        for source, target, _ in induced.iter_transitions()
    )
    assert _snapshot(automaton) == before


def test_tarjan_components_match_networkx_oracle(automaton: Any) -> None:
    before = _snapshot(automaton)
    expected = {
        frozenset(component)
        for component in nx.strongly_connected_components(_graph(automaton))
    }

    assert set(automaton.strongly_connected_components()) == expected
    assert _snapshot(automaton) == before


def test_global_cycle_detection_matches_networkx_oracle(automaton: Any) -> None:
    before = _snapshot(automaton)

    assert automaton.has_cycle() is not nx.is_directed_acyclic_graph(
        _graph(automaton)
    )
    assert _snapshot(automaton) == before


def test_cycle_detection_from_state_matches_reachable_subgraph_oracle(
    automaton: Any,
) -> None:
    before = _snapshot(automaton)
    graph = _graph(automaton)
    start_state = automaton.initial_state
    reachable = nx.descendants(graph, start_state) | {start_state}

    assert automaton.has_cycle_from(start_state) is not nx.is_directed_acyclic_graph(
        graph.subgraph(reachable)
    )
    assert _snapshot(automaton) == before


def test_is_empty_matches_reachable_final_state_oracle(automaton: Any) -> None:
    before = _snapshot(automaton)
    graph = _graph(automaton)
    expected = not any(
        nx.has_path(graph, automaton.initial_state, final_state)
        for final_state in automaton.final_states
    )

    assert automaton.is_empty() is expected
    assert _snapshot(automaton) == before


def test_is_finite_matches_automata_lib_oracle(automaton: Any) -> None:
    before = _snapshot(automaton)
    if hasattr(automaton, "final_state"):
        if automaton.is_empty():
            expected = True
        else:
            expression = automaton.to_regex()
            assert isinstance(expression, str)
            reference = DFA.from_nfa(
                NFA.from_regex(
                    expression, input_symbols=automaton.input_symbols
                )
            )
            expected = reference.isfinite()
    elif isinstance(automaton, NFA):
        reference = DFA.from_nfa(automaton)
        expected = reference.isfinite()
    else:
        expected = automaton.isfinite()

    assert automaton.is_finite() is expected
    assert _snapshot(automaton) == before


@pytest.mark.parametrize(
    "automaton_factory",
    (_dfa, _nfa, _empty_dfa, _single_dfa),
    ids=("dfa", "nfa", "empty", "single"),
)
@pytest.mark.parametrize("word", ("", "a", "aa", "b", "ab"))
def test_accepts_wraps_automata_lib_behavior(
    automaton_factory: Any, word: str
) -> None:
    automaton = automaton_factory()
    before = _snapshot(automaton)
    assert automaton.accepts(word) is automaton.accepts_input(word)
    assert _snapshot(automaton) == before


@pytest.mark.parametrize("automaton_factory", (_dfa, _nfa), ids=("dfa", "nfa"))
@pytest.mark.parametrize("word", ("", "a", "aa", "aaa", "b"))
def test_trace_matches_automata_lib_stepwise_configurations(
    automaton_factory: Any, word: str
) -> None:
    automaton = automaton_factory()
    before = _snapshot(automaton)

    if isinstance(automaton, ExtendedDFA):
        expected = tuple(
            automaton.read_input_stepwise(word, ignore_rejection=True)
        )
    else:
        active = automaton._get_lambda_closures()[automaton.initial_state]
        expected_states = [active]
        for symbol in word:
            active = automaton._get_next_current_states(active, symbol)
            expected_states.append(active)
        expected = tuple(expected_states)

    assert automaton.trace(word) == expected
    assert len(automaton.trace(word)) == len(word) + 1
    assert _snapshot(automaton) == before


def test_dfa_word_predecessors_remain_the_original_language_operation() -> None:
    automaton = _dfa()

    assert automaton.predecessors.__func__ is DFA.predecessors


def test_all_analysis_methods_against_200_random_dfas() -> None:
    generator = random.Random(9200)
    sample_words = _words(frozenset({"a", "b"}))
    for case_number in range(200):
        state_names = tuple(
            f"s{index}" for index in range(generator.randint(1, 5))
        )
        states = frozenset(state_names)
        transitions = {
            state: {
                symbol: generator.choice(state_names)
                for symbol in ("a", "b")
            }
            for state in state_names
        }
        final_states = frozenset(
            state for state in state_names if generator.random() < 0.35
        )
        machine = ExtendedDFA(
            states=states,
            input_symbols=frozenset({"a", "b"}),
            transitions=transitions,
            initial_state=state_names[0],
            final_states=final_states,
        )
        before = _snapshot(machine)
        graph = _graph(machine)
        initial = machine.initial_state
        accessible = nx.descendants(graph, initial) | {initial}
        reverse_graph = graph.reverse(copy=True)
        coaccessible: set[Any] = set()
        for final_state in final_states:
            coaccessible.update(nx.descendants(reverse_graph, final_state))
            coaccessible.add(final_state)
        useful = accessible & coaccessible

        assert set(machine.dfs_iterative()) == accessible, case_number
        assert set(machine.dfs_recursive()) == accessible, case_number
        assert set(machine.bfs()) == accessible, case_number
        assert machine.accessible_states() == frozenset(accessible), case_number
        assert machine.coaccessible_states() == frozenset(coaccessible), case_number
        assert machine.useful_states() == frozenset(useful), case_number
        assert machine.is_empty() is (not bool(final_states & accessible)), case_number
        assert machine.is_finite() is machine.isfinite(), case_number

        for state in state_names:
            reached = nx.descendants(graph, state) | {state}
            assert machine.reachable_states_from(state) == frozenset(reached), (
                case_number,
                state,
            )
            assert machine.is_accessible(state) is (state in accessible), (
                case_number,
                state,
            )
            assert machine.is_coaccessible(state) is (state in coaccessible), (
                case_number,
                state,
            )
            assert machine.predecessor_states(state) == frozenset(
                graph.predecessors(state)
            ), (case_number, state)
            subgraph = graph.subgraph(reached)
            assert machine.has_cycle_from(state) is not nx.is_directed_acyclic_graph(
                subgraph
            ), (case_number, state)

        expected_components = {
            frozenset(component)
            for component in nx.strongly_connected_components(graph)
        }
        assert set(machine.strongly_connected_components()) == expected_components
        assert machine.has_cycle() is not nx.is_directed_acyclic_graph(graph)

        retained = {initial}
        retained.update(
            state for state in state_names[1:] if generator.random() < 0.5
        )
        induced = machine.induced_subautomaton(frozenset(retained))
        assert induced.states == frozenset(retained)
        assert induced.transitions == {
            state: {
                symbol: target
                for symbol, target in machine.transitions[state].items()
                if target in retained
            }
            for state in retained
        }
        trimmed = machine.trim()
        assert trimmed.is_trim()
        expected_trim = (
            machine.states == useful
            if useful
            else machine.states == frozenset({initial})
        )
        assert machine.is_trim() is expected_trim, case_number

        for word in sample_words:
            assert machine.accepts(word) is machine.accepts_input(word)
            assert machine.trace(word) == tuple(
                machine.read_input_stepwise(word, ignore_rejection=True)
            )
            assert _language_accepts(machine, word) == _language_accepts(
                trimmed, word
            ), (case_number, word)

        assert _snapshot(machine) == before


@pytest.mark.parametrize("cycle", ("", "a", "b", "ab", "ba"))
def test_epsilon_cycles_do_not_make_nfa_language_infinite(cycle: str) -> None:
    transitions = {
        "start": {"": {"loop"}, "a": {"final"}},
        "loop": {"": {"loop", "start"}},
        "final": {},
    }
    if cycle:
        transitions["loop"][cycle[0]] = {"loop"}
    input_symbols = frozenset({"a", "b"})
    automaton = ExtendedNFA(
        states=frozenset({"start", "loop", "final"}),
        input_symbols=input_symbols,
        transitions=transitions,
        initial_state="start",
        final_states=frozenset({"final"}),
    )
    reference = DFA.from_nfa(automaton)

    assert automaton.is_finite() is reference.isfinite()


def test_gnfa_input_methods_report_that_input_execution_is_unsupported() -> None:
    automaton = ExtendedGNFA.from_dfa(_dfa())

    with pytest.raises(TypeError, match="does not read input strings"):
        automaton.accepts("a")
    with pytest.raises(TypeError, match="does not read input strings"):
        automaton.trace("a")
