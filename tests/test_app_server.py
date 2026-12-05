"""HTTP API and editor-format tests for the visual editor backend."""

from __future__ import annotations

from copy import deepcopy
from time import perf_counter
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.editor_format import automaton_to_editor, editor_to_automaton
from app.server import app
from app.services import OPERATION_CATALOG
from automata_extensions import (
    DerivationTree,
    ExtendedDFA,
    ExtendedGNFA,
    ExtendedNFA,
    Nonterminal,
    RegularGrammar,
    dfa_to_regex_by_arden,
    dfa_to_regex_by_state_elimination,
    nfa_to_dfa,
    regex_to_dfa_by_derivatives,
    regex_to_nfa,
)

client = TestClient(app)

_DFA = {
    "type": "DFA",
    "states": [
        {"id": "q0", "x": 0, "y": 0},
        {"id": "q1", "x": 100, "y": 0},
    ],
    "input_symbols": ["a", "b"],
    "initial_state": "q0",
    "final_states": ["q1"],
    "transitions": [
        {"source": "q0", "target": "q1", "symbols": ["a"]},
        {"source": "q0", "target": "q0", "symbols": ["b"]},
        {"source": "q1", "target": "q1", "symbols": ["a"]},
        {"source": "q1", "target": "q0", "symbols": ["b"]},
    ],
}

_NFA = {
    "type": "NFA",
    "states": [
        {"id": "start", "x": 0, "y": 0},
        {"id": "final", "x": 100, "y": 0},
    ],
    "input_symbols": ["a"],
    "initial_state": "start",
    "final_states": ["final"],
    "transitions": [
        {"source": "start", "target": "final", "symbols": ["ε"]},
        {"source": "start", "target": "start", "symbols": ["a"]},
        {"source": "start", "target": "final", "symbols": ["a"]},
        {"source": "final", "target": "final", "symbols": ["a"]},
    ],
}


def _examples() -> dict[type, dict[str, Any]]:
    dfa = editor_to_automaton(_DFA)
    gnfa = ExtendedGNFA.from_dfa(dfa)
    return {
        ExtendedDFA: _DFA,
        ExtendedNFA: _NFA,
        ExtendedGNFA: automaton_to_editor(gnfa),
    }


def _make_editor_document(
    states: tuple[str, ...],
    alphabet: tuple[str, ...],
    initial: str,
    finals: tuple[str, ...],
    transitions: tuple[tuple[str, str, str], ...],
) -> dict[str, Any]:
    return {
        "type": "DFA",
        "states": [
            {"id": state, "x": index * 120, "y": 0}
            for index, state in enumerate(states)
        ],
        "input_symbols": list(alphabet),
        "initial_state": initial,
        "final_states": list(finals),
        "transitions": [
            {"source": source, "target": target, "symbols": [symbol]}
            for source, target, symbol in transitions
        ],
    }


def _direct_catalog_result(
    spec: Any,
    automaton: Any,
    other: Any,
    parameters: dict[str, Any],
) -> Any:
    if spec.executor == "regex_to_nfa":
        return regex_to_nfa(
            parameters["regex"], input_symbols=parameters["input_symbols"]
        )
    if spec.executor == "from_regex":
        return ExtendedNFA.from_regex(
            parameters["regex"], input_symbols=parameters["input_symbols"]
        )
    if spec.executor == "regex_to_dfa_by_derivatives":
        return regex_to_dfa_by_derivatives(
            parameters["regex"], input_symbols=parameters["input_symbols"]
        )
    if spec.executor == "nfa_to_dfa":
        return nfa_to_dfa(automaton)
    if spec.executor == "dfa_to_regex_by_state_elimination":
        return dfa_to_regex_by_state_elimination(automaton)
    if spec.executor == "dfa_to_regex_by_arden":
        return dfa_to_regex_by_arden(automaton)
    if spec.executor == "from_regular_grammar":
        start = Nonterminal("S")
        grammar = RegularGrammar(
            nonterminals=frozenset({start}),
            terminals=frozenset({"a", "b"}),
            start_symbol=start,
            productions=frozenset(
                {
                    (start, ("a", start)),
                    (start, ("b",)),
                    (start, ()),
                }
            ),
        )
        return ExtendedNFA.from_regular_grammar(grammar)
    if spec.executor == "derivation_trees":
        return automaton.to_regular_grammar().derivation_trees(parameters["word"])

    method = getattr(automaton, spec.method)
    if spec.argument == "optional_state":
        return method(parameters["state"])
    if spec.argument == "state":
        return method(parameters["state"])
    if spec.argument == "state_pair":
        return method(parameters["first_state"], parameters["second_state"])
    if spec.argument == "states":
        return method(frozenset(parameters["states"]))
    if spec.argument == "word":
        return method(parameters["word"])
    if spec.argument == "trap_state":
        return method(parameters["trap_state"])
    if spec.argument == "other":
        return method(other)
    if spec.argument == "product":
        return method(other, lambda left, right: left and right)
    return method()


def _catalog_json_value(value: Any) -> Any:
    if isinstance(value, DerivationTree):
        return {
            "label": value.nonterminal.name,
            "children": [
                {"label": child, "terminal": True}
                if isinstance(child, str)
                else _catalog_json_value(child)
                for child in value.children
            ],
        }
    if isinstance(value, RegularGrammar):
        return None
    if isinstance(value, (set, frozenset)):
        return [_catalog_json_value(item) for item in sorted(value, key=repr)]
    if isinstance(value, (tuple, list)):
        return [_catalog_json_value(item) for item in value]
    return value


def _words(alphabet: tuple[str, ...], maximum_length: int = 6):
    from itertools import product

    yield ""
    for length in range(1, maximum_length + 1):
        for symbols in product(alphabet, repeat=length):
            yield "".join(symbols)


def _accepts(automaton: Any, word: str) -> bool:
    if isinstance(automaton, ExtendedGNFA):
        expression = automaton.to_regex()
        if expression is None:
            return False
        automaton = regex_to_nfa(
            expression, input_symbols=automaton.input_symbols
        )
    return automaton.accepts(word)


def test_static_assets_are_served() -> None:
    response = client.get("/static/styles.css")

    assert response.status_code == 200
    assert ".canvas" in response.text


def test_root_serves_visual_editor_page() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "vendor/cytoscape.min.js" in response.text


def test_catalog_lists_families_and_approved_operations() -> None:
    response = client.get("/api/catalog")

    assert response.status_code == 200
    operations = [
        operation
        for family in response.json()["families"]
        for operation in family["operations"]
    ]
    assert len(operations) == len(OPERATION_CATALOG)
    assert operations[0]["explanation"]
    assert operations[0]["argument_type"]
    assert operations[0]["automaton_types"]


def test_unknown_route_returns_standard_json_error() -> None:
    response = client.get("/api/not-a-route")

    assert response.status_code == 404
    assert set(response.json()) == {"error"}


def test_validate_reports_ok_and_incomplete_dfa_warning() -> None:
    document = deepcopy(_DFA)
    document["transitions"].pop()

    response = client.post("/api/validate", json={"automaton": document})

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["errors"] == []
    assert "incomplet" in response.json()["warnings"][0]


def test_validate_returns_readable_validation_errors() -> None:
    response = client.post("/api/validate", json={"automaton": {"type": "PDA"}})

    assert response.status_code == 200
    assert response.json()["status"] == "invalid"
    assert response.json()["errors"]
    assert response.json()["warnings"] == []


def test_execute_returns_text_svg_and_editor_automaton() -> None:
    response = client.post(
        "/api/execute",
        json={"automaton": _DFA, "operation": "trim"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["text"]
    assert "<svg" in result["svg"]
    assert result["automaton"]["type"] == "DFA"
    assert result["automaton"]["states"]


def test_execute_returns_state_highlights_for_structure_results() -> None:
    response = client.post(
        "/api/execute",
        json={"automaton": _DFA, "operation": "accessible_states"},
    )

    assert response.status_code == 200
    assert response.json()["value"] == ["q0", "q1"]
    assert response.json()["highlighted_states"] == ["q0", "q1"]


def test_execute_compares_automata_with_different_alphabets() -> None:
    second = deepcopy(_DFA)
    second["input_symbols"] = ["a"]
    second["transitions"] = [
        transition
        for transition in second["transitions"]
        if transition["symbols"] != ["b"]
    ]

    response = client.post(
        "/api/execute",
        json={
            "automaton": _DFA,
            "other": second,
            "operation": "is_equivalent",
        },
    )

    assert response.status_code == 200
    assert response.json()["value"] is False


def test_execute_returns_derivation_tree_structure() -> None:
    response = client.post(
        "/api/execute",
        json={
            "automaton": _DFA,
            "operation": "derivation_trees",
            "parameters": {"word": "a"},
        },
    )

    assert response.status_code == 200
    trees = response.json()["value"]
    assert len(trees) == 1
    assert trees[0]["label"] == "Q0"
    assert trees[0]["children"][0] == {"label": "a", "terminal": True}
    assert trees[0]["children"][1]["label"] == "Q1"


def test_execute_rejects_unapproved_operation_with_error_json() -> None:
    response = client.post(
        "/api/execute",
        json={"automaton": _DFA, "operation": "unimplemented"},
    )

    assert response.status_code == 400
    assert set(response.json()) == {"error"}
    assert "non autorisée" in response.json()["error"]


def test_every_compatible_catalog_operation_runs_through_http_api() -> None:
    examples = _examples()
    report: list[str] = []
    for spec in OPERATION_CATALOG:
        for automaton_type in spec.automaton_types:
            document = examples[automaton_type]
            automaton = editor_to_automaton(document)
            other = editor_to_automaton(document)
            state_ids = [state["id"] for state in document["states"]]
            parameters = {
                "state": state_ids[0],
                "first_state": state_ids[0],
                "second_state": state_ids[1],
                "states": state_ids,
                "word": "a",
                "regex": "a*",
                "input_symbols": ["a", "b"],
                "trap_state": None,
                "predicate": "intersection",
                "grammar": "S -> aS | b | ε",
            }
            direct = _direct_catalog_result(spec, automaton, other, parameters)
            response = client.post(
                "/api/execute",
                json={
                    "automaton": document,
                    "other": document,
                    "operation": spec.key,
                    "parameters": parameters,
                },
            )
            assert response.status_code == 200, (
                spec.key,
                automaton_type.__name__,
                response.text,
            )
            payload = response.json()
            assert payload["text"]
            if isinstance(direct, (ExtendedDFA, ExtendedNFA, ExtendedGNFA)):
                assert payload["value"] is None, (spec.key, automaton_type)
                assert payload["automaton"]["type"] == type(direct).__name__.removeprefix(
                    "Extended"
                )
                actual = editor_to_automaton(payload["automaton"])
                alphabet = tuple(
                    sorted(set(automaton.input_symbols) | set(direct.input_symbols))
                )
                for word in _words(alphabet):
                    assert _accepts(actual, word) == _accepts(direct, word), (
                        spec.key,
                        automaton_type.__name__,
                        word,
                    )
            else:
                assert payload["value"] == _catalog_json_value(direct), (
                    spec.key,
                    automaton_type.__name__,
                )
                if spec.key in {
                    "to_regex",
                    "dfa_to_regex_by_state_elimination",
                    "dfa_to_regex_by_arden",
                } and direct is not None:
                    regex_automaton = regex_to_nfa(
                        direct, input_symbols=automaton.input_symbols
                    )
                    alphabet = tuple(sorted(automaton.input_symbols))
                    for word in _words(alphabet):
                        assert _accepts(automaton, word) == regex_automaton.accepts(
                            word
                        ), (spec.key, automaton_type.__name__, word)
            report.append(f"{spec.key} × {automaton_type.__name__}: OK")
    print("\nCatalogue API × types compatibles\n" + "\n".join(report))


def test_simulate_returns_configurations_and_acceptance() -> None:
    response = client.post(
        "/api/simulate",
        json={"automaton": _DFA, "word": "ba"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "word": "ba",
        "configurations": ["q0", "q0", "q1"],
        "accepted": True,
    }


def test_simulate_rejects_invalid_input_with_error_json() -> None:
    response = client.post(
        "/api/simulate",
        json={"automaton": _DFA, "word": 12},
    )

    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_simulate_handles_a_thousand_symbol_word() -> None:
    document = _make_editor_document(
        ("q0",),
        ("a",),
        "q0",
        ("q0",),
        (("q0", "q0", "a"),),
    )

    response = client.post(
        "/api/simulate",
        json={"automaton": document, "word": "a" * 1000},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["accepted"] is True
    assert len(result["configurations"]) == 1001
    assert result["configurations"][0] == "q0"
    assert result["configurations"][-1] == "q0"


def test_editor_format_preserves_quoted_accented_and_numeric_state_names() -> None:
    first, second = 'état "α" 42 ε', "123"
    document = {
        "type": "DFA",
        "states": [{"id": first, "x": 0, "y": 0}, {"id": second, "x": 100, "y": 0}],
        "input_symbols": ["a"],
        "initial_state": first,
        "final_states": [second],
        "transitions": [
            {"source": first, "target": second, "symbols": ["a"]},
            {"source": second, "target": second, "symbols": ["a"]},
        ],
    }

    validation = client.post("/api/validate", json={"automaton": document})
    simulation = client.post(
        "/api/simulate", json={"automaton": document, "word": "a"}
    )
    rendering = client.post("/api/render", json={"automaton": document})

    assert validation.status_code == 200
    assert validation.json()["status"] == "ok"
    assert simulation.status_code == 200
    assert simulation.json()["configurations"] == [first, second]
    assert simulation.json()["accepted"] is True
    assert rendering.status_code == 200
    assert "<svg" in rendering.json()["svg"]


def test_multicharacter_alphabet_symbols_are_rejected_readably() -> None:
    document = {
        "type": "DFA",
        "states": [{"id": "q0", "x": 0, "y": 0}, {"id": "q1", "x": 100, "y": 0}],
        "input_symbols": ["token"],
        "initial_state": "q0",
        "final_states": ["q1"],
        "transitions": [
            {"source": "q0", "target": "q1", "symbols": ["token"]}
        ],
    }

    response = client.post("/api/validate", json={"automaton": document})

    assert response.status_code == 200
    assert response.json()["status"] == "invalid"
    assert any("caractère" in error for error in response.json()["errors"])


def test_corrupt_editor_json_is_reported_without_traceback() -> None:
    response = client.post("/api/validate", json={"automaton": "{"})

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "invalid"
    assert result["errors"]
    assert all("traceback" not in error.lower() for error in result["errors"])


def test_thirty_state_automaton_validation_and_execution_are_fast() -> None:
    states = tuple(f"q{index}" for index in range(30))
    document = _make_editor_document(
        states,
        ("a",),
        states[0],
        (states[-1],),
        tuple(
            (state, states[(index + 1) % len(states)], "a")
            for index, state in enumerate(states)
        ),
    )

    started = perf_counter()
    response = client.post(
        "/api/execute",
        json={"automaton": document, "operation": "accessible_states"},
    )
    elapsed = perf_counter() - started

    assert response.status_code == 200
    assert len(response.json()["value"]) == 30
    assert elapsed < 3.0


def test_compare_returns_equivalence_counterexample_and_isomorphism() -> None:
    response = client.post(
        "/api/compare",
        json={"automaton": _DFA, "other": _DFA},
    )

    assert response.status_code == 200
    assert response.json() == {
        "equivalent": True,
        "counterexample": None,
        "isomorphic": True,
    }


def test_compare_handles_distinct_declared_alphabets() -> None:
    second = deepcopy(_DFA)
    second["input_symbols"] = ["a"]
    for transition in second["transitions"]:
        if transition["symbols"] == ["b"]:
            transition["symbols"] = []
    second["transitions"] = [
        transition for transition in second["transitions"] if transition["symbols"]
    ]

    response = client.post(
        "/api/compare",
        json={"automaton": _DFA, "other": second},
    )

    assert response.status_code == 200
    assert response.json()["equivalent"] is False
    assert response.json()["counterexample"] == "ba"


def test_compare_requires_second_automaton() -> None:
    response = client.post("/api/compare", json={"automaton": _DFA})

    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_render_svg_supports_highlighted_states() -> None:
    response = client.post(
        "/api/render",
        json={"automaton": _DFA, "highlighted_states": ["q0"]},
    )

    assert response.status_code == 200
    assert "<svg" in response.json()["svg"]
    assert "gold" in response.json()["svg"]


def test_render_rejects_unknown_highlighted_state() -> None:
    response = client.post(
        "/api/render",
        json={"automaton": _DFA, "highlighted_states": ["missing"]},
    )

    assert response.status_code == 400
    assert set(response.json()) == {"error"}


@pytest.mark.parametrize(
    ("file_format", "content_type"),
    (
        ("svg", "image/svg+xml"),
        ("png", "image/png"),
        ("tikz", "text/plain"),
        ("json", "application/json"),
    ),
)
def test_export_supports_each_requested_format(
    file_format: str, content_type: str
) -> None:
    response = client.post(
        "/api/export",
        json={"automaton": _DFA, "format": file_format},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)
    assert response.content


def test_export_rejects_unknown_format() -> None:
    response = client.post(
        "/api/export",
        json={"automaton": _DFA, "format": "pdf"},
    )

    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_grammar_text_converts_to_nfa() -> None:
    response = client.post(
        "/api/grammar",
        json={"grammar": "S -> aS | b | ε"},
    )

    assert response.status_code == 200
    result = editor_to_automaton(response.json()["automaton"])
    assert isinstance(result, ExtendedNFA)
    assert result.accepts("")
    assert result.accepts("b")
    assert result.accepts("aaa")


def test_automaton_converts_to_grammar_text() -> None:
    response = client.post("/api/grammar", json={"automaton": _NFA})

    assert response.status_code == 200
    assert " -> " in response.json()["grammar"]


def test_grammar_rejects_invalid_text_with_error_json() -> None:
    response = client.post("/api/grammar", json={"grammar": "S -> aA"})

    assert response.status_code == 400
    assert set(response.json()) == {"error"}


@pytest.mark.parametrize("automaton_type", [ExtendedDFA, ExtendedNFA, ExtendedGNFA])
def test_editor_format_round_trip_preserves_language_and_positions(
    automaton_type: type,
) -> None:
    document = _examples()[automaton_type]
    original_positions = {
        state["id"]: {"x": state["x"], "y": state["y"]}
        for state in document["states"]
    }

    restored = editor_to_automaton(document)
    exported = automaton_to_editor(restored, positions=original_positions)
    reconstructed = editor_to_automaton(exported)
    exported_positions = {
        state["id"]: {"x": state["x"], "y": state["y"]}
        for state in exported["states"]
    }

    assert isinstance(restored, automaton_type)
    assert isinstance(reconstructed, automaton_type)
    assert exported_positions == original_positions
    assert restored.is_equivalent(reconstructed)


def test_gnfa_editor_format_infers_alphabet_from_expressions() -> None:
    document = _examples()[ExtendedGNFA]
    document.pop("input_symbols")

    automaton = editor_to_automaton(document)

    assert automaton.input_symbols == frozenset({"a", "b"})
