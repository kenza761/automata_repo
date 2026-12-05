"""HTTP API and editor-format tests for the visual editor backend."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.editor_format import automaton_to_editor, editor_to_automaton
from app.server import app
from app.services import OPERATION_CATALOG
from automata_extensions import ExtendedDFA, ExtendedGNFA, ExtendedNFA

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
    for spec in OPERATION_CATALOG:
        for automaton_type in spec.automaton_types:
            document = examples[automaton_type]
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
            assert response.json()["text"]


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
