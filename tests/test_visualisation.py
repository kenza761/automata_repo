"""Tests for Graphviz and TikZ visualisation methods."""

from typing import Any

import pytest

from automata_extensions import ExtendedDFA, ExtendedGNFA, ExtendedNFA


def _sample_dfa() -> ExtendedDFA:
    return ExtendedDFA(
        states=frozenset({"start", "final"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={"start": {"a": "final"}, "final": {"a": "final"}},
        initial_state="start",
        final_states=frozenset({"final"}),
        allow_partial=True,
    )


@pytest.fixture(
    params=(
        _sample_dfa,
        lambda: ExtendedDFA.universal_language(frozenset({"a"})),
        lambda: ExtendedNFA(
            states=frozenset({"start", "final"}),
            input_symbols=frozenset({"a"}),
            transitions={
                "start": {"": {"final"}},
                "final": {"a": {"final"}},
            },
            initial_state="start",
            final_states=frozenset({"final"}),
        ),
        lambda: ExtendedGNFA.from_dfa(_sample_dfa()),
        lambda: ExtendedDFA(
            states=frozenset({"start", "final", "unused"}),
            input_symbols=frozenset({"a", "b"}),
            transitions={
                "start": {"a": "final"},
                "final": {},
                "unused": {"b": "unused"},
            },
            initial_state="start",
            final_states=frozenset({"final"}),
            allow_partial=True,
        ),
    ),
    ids=("partial-dfa", "one-state", "epsilon-nfa", "gnfa", "unreachable-state"),
)
def automaton(request: pytest.FixtureRequest) -> Any:
    return request.param()


def _snapshot(automaton: Any) -> Any:
    return automaton.input_parameters


def test_graphviz_graph_marks_initial_and_final_states(automaton: Any) -> None:
    from graphviz import Digraph

    before = _snapshot(automaton)
    graph = automaton.graph()

    assert isinstance(graph, Digraph)
    assert "__initial" in graph.source
    assert "doublecircle" in graph.source
    assert " -> q" in graph.source
    assert _snapshot(automaton) == before


def test_dot_returns_graphviz_source(automaton: Any) -> None:
    before = _snapshot(automaton)
    source = automaton.dot()

    assert source.startswith("digraph automaton")
    assert "doublecircle" in source
    assert _snapshot(automaton) == before


def test_svg_renders_graphviz_document(automaton: Any) -> None:
    before = _snapshot(automaton)
    document = automaton.svg()

    assert "<svg" in document
    assert "</svg>" in document
    assert _snapshot(automaton) == before


def test_png_renders_image_data(automaton: Any) -> None:
    before = _snapshot(automaton)
    image = automaton.png()

    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    assert _snapshot(automaton) == before


def test_pdf_renders_document_data(automaton: Any) -> None:
    before = _snapshot(automaton)
    document = automaton.pdf()

    assert document.startswith(b"%PDF-")
    assert _snapshot(automaton) == before


def test_tikz_exports_initial_final_and_transition_marks(automaton: Any) -> None:
    before = _snapshot(automaton)
    source = automaton.tikz()

    assert source.startswith(r"\begin{tikzpicture}")
    assert r"\draw[->]" in source
    assert "double" in source
    assert r"\path[->]" in source
    assert source.endswith(r"\end{tikzpicture}")
    assert _snapshot(automaton) == before


def test_graph_and_exports_highlight_requested_states() -> None:
    automaton = _sample_dfa()

    assert "fillcolor=gold" in automaton.dot(highlighted_states={"start"})
    assert "fill=yellow!40" in automaton.tikz(
        highlighted_states={"start"}
    )


def test_graph_rejects_unknown_highlighted_state() -> None:
    with pytest.raises(ValueError, match="highlighted states"):
        _sample_dfa().graph(highlighted_states={"unknown"})
