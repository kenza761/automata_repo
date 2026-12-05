"""Tests for the Streamlit application's automata service layer."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.services import (
    OPERATION_CATALOG,
    OperationSpec,
    compare_automata,
    execute_operation,
    load_automaton_json,
    parse_regular_grammar_json,
    render_svg,
    serialize_automaton,
    serialize_regular_grammar,
    simulate_word,
)
from automata_extensions import ExtendedDFA, ExtendedGNFA, ExtendedNFA

_DFA_JSON = json.dumps(
    {
        "type": "DFA",
        "states": ["q0", "q1"],
        "input_symbols": ["a", "b"],
        "initial_state": "q0",
        "final_states": ["q1"],
        "allow_partial": False,
        "transitions": {
            "q0": {"a": "q1", "b": "q0"},
            "q1": {"a": "q1", "b": "q0"},
        },
    }
)

_NFA_JSON = json.dumps(
    {
        "type": "NFA",
        "states": ["start", "final"],
        "input_symbols": ["a"],
        "initial_state": "start",
        "final_states": ["final"],
        "transitions": {
            "start": {"": ["final"], "a": ["start", "final"]},
            "final": {"a": ["final"]},
        },
    }
)

_GRAMMAR_JSON = json.dumps(
    {
        "nonterminals": ["S"],
        "terminals": ["a"],
        "start_symbol": "S",
        "productions": [
            {"left": "S", "right": []},
            {"left": "S", "right": ["a", {"nonterminal": "S"}]},
        ],
    }
)


def _dfa() -> ExtendedDFA:
    automaton = load_automaton_json(_DFA_JSON)
    assert isinstance(automaton, ExtendedDFA)
    return automaton


def _nfa() -> ExtendedNFA:
    automaton = load_automaton_json(_NFA_JSON)
    assert isinstance(automaton, ExtendedNFA)
    return automaton


def test_load_and_serialize_dfa_round_trip() -> None:
    automaton = _dfa()

    restored = load_automaton_json(serialize_automaton(automaton))

    assert isinstance(restored, ExtendedDFA)
    assert automaton.is_equivalent(restored)
    assert restored.states == automaton.states


def test_load_and_serialize_nfa_preserves_epsilon_language() -> None:
    automaton = load_automaton_json(_NFA_JSON)

    restored = load_automaton_json(serialize_automaton(automaton))

    assert isinstance(restored, ExtendedNFA)
    assert restored.accepts("")
    assert restored.accepts("aaa")
    assert not restored.accepts("b")


def test_load_and_serialize_gnfa_round_trip() -> None:
    gnfa = ExtendedGNFA.from_dfa(_dfa())

    restored = load_automaton_json(serialize_automaton(gnfa))

    assert isinstance(restored, ExtendedGNFA)
    assert len(gnfa.states) == len(restored.states)
    assert gnfa.is_equivalent(restored)


@pytest.mark.parametrize(
    ("source", "message"),
    (
        ("{bad json", "JSON invalide"),
        ("[]", "objet automate"),
        ('{"type":[]}', "type"),
        ('{"type":"PDA"}', "type"),
        (
            json.dumps(
                {
                    "type": "DFA",
                    "states": [],
                    "input_symbols": [],
                    "initial_state": "q",
                    "final_states": [],
                    "transitions": {},
                }
            ),
            "au moins un état",
        ),
    ),
)
def test_load_automaton_reports_invalid_json(source: str, message: str) -> None:
    with pytest.raises((TypeError, ValueError), match=message):
        load_automaton_json(source)


def test_regular_grammar_json_round_trip_and_conversion() -> None:
    grammar = parse_regular_grammar_json(_GRAMMAR_JSON)
    restored = parse_regular_grammar_json(serialize_regular_grammar(grammar))
    nfa = ExtendedNFA.from_regular_grammar(restored)

    assert restored == grammar
    assert nfa.accepts("")
    assert nfa.accepts("aaa")
    assert not nfa.accepts("b")


def test_regular_grammar_parser_reports_malformed_production() -> None:
    with pytest.raises(ValueError, match="production"):
        parse_regular_grammar_json(
            json.dumps(
                {
                    "nonterminals": ["S"],
                    "terminals": ["a"],
                    "start_symbol": "S",
                    "productions": [{"left": "missing", "right": ["a"]}],
                }
            )
        )


def test_execute_operation_uses_only_validated_catalogue() -> None:
    result = execute_operation(_dfa(), "is_complete")

    assert result.value is True
    assert result.automaton is None
    assert "True" in result.text
    assert {spec.key for spec in OPERATION_CATALOG} >= {
        "minimize",
        "regex_to_nfa",
        "counterexample",
    }


def test_execute_operation_returns_automaton_and_rejects_unknown_key() -> None:
    result = execute_operation(_dfa(), "trim")

    assert isinstance(result.automaton, ExtendedDFA)
    assert result.automaton is not None
    assert _dfa().is_equivalent(result.automaton)
    with pytest.raises(ValueError, match="non autorisée"):
        execute_operation(_dfa(), "unvalidated_operation")


def test_execute_operation_aligns_different_alphabets() -> None:
    other = ExtendedDFA(
        states=frozenset({"p"}),
        input_symbols=frozenset({"x"}),
        transitions={"p": {}},
        initial_state="p",
        final_states=frozenset(),
        allow_partial=True,
    )
    left = _dfa()

    result = execute_operation(left, "union", other=other)

    assert result.automaton is not None
    assert result.automaton.input_symbols == frozenset({"a", "b", "x"})
    assert result.automaton.accepts("a")
    assert not result.automaton.accepts("x")
    assert left.input_symbols == frozenset({"a", "b"})
    assert other.input_symbols == frozenset({"x"})


def test_execute_operation_runs_regex_conversion() -> None:
    result = execute_operation(
        _dfa(),
        "regex_to_nfa",
        parameters={"regex": "a", "input_symbols": frozenset({"a"})},
    )

    assert isinstance(result.automaton, ExtendedNFA)
    assert result.automaton.accepts("a")
    assert not result.automaton.accepts("aa")


@pytest.mark.parametrize(
    "spec",
    OPERATION_CATALOG,
    ids=lambda spec: spec.key,
)
def test_every_catalogued_operation_is_runnable(spec: OperationSpec) -> None:
    dfa = _dfa()
    second_data = json.loads(_DFA_JSON)
    second_data["final_states"] = ["q0"]
    second_dfa = load_automaton_json(json.dumps(second_data))
    nfa = _nfa()
    automata = {
        ExtendedDFA: dfa,
        ExtendedNFA: nfa,
        ExtendedGNFA: ExtendedGNFA.from_dfa(dfa),
    }
    others = {
        ExtendedDFA: second_dfa,
        ExtendedNFA: nfa,
        ExtendedGNFA: ExtendedGNFA.from_dfa(second_dfa),
    }
    grammar = parse_regular_grammar_json(_GRAMMAR_JSON)

    for automaton_type in spec.automaton_types:
        automaton = automata[automaton_type]
        parameters: dict[str, object] = {
            "state": next(iter(automaton.states)),
            "first_state": "q0",
            "second_state": "q1",
            "states": automaton.states,
            "word": "a",
            "regex": "a*",
            "input_symbols": frozenset({"a", "b"}),
            "trap_state": None,
            "predicate": "intersection",
            "grammar": grammar,
        }
        result = execute_operation(
            automaton,
            spec.key,
            parameters=parameters,
            other=others[automaton_type],
        )

        assert result.text


def test_simulate_word_returns_configurations_and_acceptance() -> None:
    result = simulate_word(_dfa(), "ba")

    assert result.configurations == ("q0", "q0", "q1")
    assert result.accepted


def test_simulate_word_rejects_gnfa() -> None:
    with pytest.raises(TypeError, match="DFA et NFA"):
        simulate_word(ExtendedGNFA.from_dfa(_dfa()), "a")


def test_compare_automata_returns_shortest_counterexample() -> None:
    first = _dfa()
    second_data = json.loads(_DFA_JSON)
    second_data["final_states"] = ["q0"]
    second = load_automaton_json(json.dumps(second_data))

    comparison = compare_automata(first, second)

    assert not comparison.equivalent
    assert comparison.counterexample is not None
    assert first.accepts(comparison.counterexample) != second.accepts(
        comparison.counterexample
    )
    assert isinstance(comparison.isomorphic, bool)


def test_render_svg_calls_public_visualization_api() -> None:
    svg = render_svg(_dfa(), frozenset({"q0"}))

    assert "<svg" in svg
    assert "gold" in svg


def test_streamlit_application_smoke_loads() -> None:
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "main.py"))

    app.run(timeout=60)

    assert not app.exception
    assert any("Laboratoire d'automates" in title.value for title in app.title)
    app.selectbox(key="preset_choice").select("nfa_contains_aa")
    app.button(key="load_preset").click()
    app.run(timeout=60)

    assert not app.exception
    assert any("ExtendedNFA" in heading.value for heading in app.subheader)
    app.selectbox(key="preset_choice").select("gnfa_recognizes_a")
    app.button(key="load_preset").click()
    app.run(timeout=60)

    assert not app.exception
    assert any("ExtendedGNFA" in heading.value for heading in app.subheader)


def test_streamlit_shows_validation_error_without_traceback() -> None:
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "main.py"))
    app.run(timeout=60)
    app.text_area(key="automaton_json").set_value("{invalid")
    submit = next(
        button
        for button in app.button
        if button.key.startswith("FormSubmitter:automaton_form-")
    )
    submit.click()
    app.run(timeout=60)

    assert not app.exception
    assert any("JSON invalide" in item.value for item in app.error)
