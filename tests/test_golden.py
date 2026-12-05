"""Reference automata with hand-computed, language-theoretic expectations."""

from __future__ import annotations

from itertools import product
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.editor_format import editor_to_automaton
from app.server import app
from automata_extensions import regex_to_nfa

client = TestClient(app)


def _document(
    kind: str,
    states: tuple[str, ...],
    alphabet: tuple[str, ...],
    initial: str,
    finals: tuple[str, ...],
    transitions: tuple[tuple[str, str, str], ...],
) -> dict[str, Any]:
    return {
        "type": kind,
        "states": [
            {"id": state, "x": index * 120, "y": (index % 2) * 90}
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


# Les DFA partiels minimaux n'ajoutent pas d'état puits implicite.
GOLDEN_AUTOMATA = (
    # Deux résiduels distinguent "finit par a" : suffixe attendu a, ou non.
    # Les deux états sont atteignables; a/ba sont acceptés, ab ne l'est pas.
    pytest.param(
        "ends_with_a",
        _document(
            "DFA",
            ("q0", "q1"),
            ("a", "b"),
            "q0",
            ("q1",),
            (
                ("q0", "q1", "a"),
                ("q0", "q0", "b"),
                ("q1", "q1", "a"),
                ("q1", "q0", "b"),
            ),
        ),
        ["q0", "q1"],
        2,
        {"a": True, "ba": True, "": False, "ab": False},
        id="ends-with-a",
    ),
    # La parité du nombre de a donne exactement les résiduels pair et impair;
    # b ne change pas la parité et le mot vide est accepté.
    pytest.param(
        "even_number_of_a",
        _document(
            "DFA",
            ("even", "odd"),
            ("a", "b"),
            "even",
            ("even",),
            (
                ("even", "odd", "a"),
                ("even", "even", "b"),
                ("odd", "even", "a"),
                ("odd", "odd", "b"),
            ),
        ),
        ["even", "odd"],
        2,
        {"": True, "bb": True, "aa": True, "a": False, "ab": False},
        id="even-number-of-a",
    ),
    # Les résiduels "aucun a récent", "un a récent" et "aa déjà vu" sont
    # distincts; la dernière classe est absorbante et accepte tous suffixes.
    pytest.param(
        "contains_aa",
        _document(
            "DFA",
            ("q0", "q1", "q2"),
            ("a", "b"),
            "q0",
            ("q2",),
            (
                ("q0", "q1", "a"),
                ("q0", "q0", "b"),
                ("q1", "q2", "a"),
                ("q1", "q0", "b"),
                ("q2", "q2", "a"),
                ("q2", "q2", "b"),
            ),
        ),
        ["q0", "q1", "q2"],
        3,
        {"aa": True, "baa": True, "": False, "a": False, "aba": False},
        id="contains-aa",
    ),
    # p et r ont le même langage résiduel (a*); ils fusionnent, contrairement
    # à s qui n'accepte qu'après lecture d'un a final.
    pytest.param(
        "nonminimal_ends_with_a",
        _document(
            "DFA",
            ("s", "p", "r"),
            ("a", "b"),
            "s",
            ("p", "r"),
            (
                ("s", "p", "a"),
                ("s", "s", "b"),
                ("p", "r", "a"),
                ("p", "s", "b"),
                ("r", "r", "a"),
                ("r", "s", "b"),
            ),
        ),
        ["p", "r", "s"],
        2,
        {"a": True, "ba": True, "": False, "ab": False},
        id="nonminimal-equivalent-states",
    ),
    # dead n'est jamais atteint depuis q0; les deux états utiles gardent le
    # même langage "finit par a" que le premier exemple.
    pytest.param(
        "unreachable_state",
        _document(
            "DFA",
            ("q0", "q1", "dead"),
            ("a", "b"),
            "q0",
            ("q1",),
            (
                ("q0", "q1", "a"),
                ("q0", "q0", "b"),
                ("q1", "q1", "a"),
                ("q1", "q0", "b"),
                ("dead", "dead", "a"),
                ("dead", "dead", "b"),
            ),
        ),
        ["q0", "q1"],
        2,
        {"a": True, "ba": True, "": False, "b": False},
        id="unreachable-state",
    ),
    # L'unique état est à la fois initial et final et boucle sur a; tout mot
    # sur l'alphabet est accepté, donc aucun autre résiduel n'est nécessaire.
    pytest.param(
        "one_state_a_star",
        _document(
            "DFA",
            ("only",),
            ("a",),
            "only",
            ("only",),
            (("only", "only", "a"),),
        ),
        ["only"],
        1,
        {"": True, "a": True, "aaaa": True},
        id="one-state-a-star",
    ),
    # Aucun état final n'existe : le langage est vide, représenté par un état
    # non final dont la boucle ne crée aucun résiduel supplémentaire.
    pytest.param(
        "empty_language",
        _document(
            "DFA",
            ("q0", "unreachable"),
            ("a",),
            "q0",
            (),
            (("q0", "q0", "a"), ("unreachable", "unreachable", "a")),
        ),
        ["q0"],
        1,
        {"": False, "a": False, "aaaa": False},
        id="empty-language",
    ),
    # La fermeture epsilon de start contient final; la boucle a accepte donc
    # a* et les deux états sources sont atteignables avant minimisation.
    pytest.param(
        "epsilon_nfa_a_star",
        _document(
            "NFA",
            ("start", "final"),
            ("a",),
            "start",
            ("final",),
            (("start", "final", "ε"), ("final", "final", "a")),
        ),
        ["final", "start"],
        1,
        {"": True, "a": True, "aaaa": True},
        id="epsilon-nfa-a-star",
    ),
    # Le mot doit commencer par a puis choisir b ou c; trois résiduels
    # accessibles (départ, attente de b/c, accepté) suffisent en DFA partiel.
    pytest.param(
        "two_branch_nfa",
        _document(
            "NFA",
            ("start", "left", "right", "final"),
            ("a", "b", "c"),
            "start",
            ("final",),
            (
                ("start", "left", "a"),
                ("start", "right", "a"),
                ("left", "final", "b"),
                ("right", "final", "c"),
            ),
        ),
        ["final", "left", "right", "start"],
        3,
        {"ab": True, "ac": True, "": False, "a": False, "abc": False},
        id="nfa-two-branches",
    ),
    # L'unique arête accepte a ou b; le GNFA source a deux états et sa forme
    # DFA minimale partielle a seulement départ et état final.
    pytest.param(
        "gnfa_single_union",
        _document(
            "GNFA",
            ("start", "final"),
            ("a", "b"),
            "start",
            ("final",),
            (("start", "final", "a|b"),),
        ),
        ["final", "start"],
        2,
        {"a": True, "b": True, "": False, "aa": False, "c": False},
        id="gnfa-a-or-b",
    ),
)


def _all_words(alphabet: tuple[str, ...], maximum_length: int):
    yield ""
    for length in range(1, maximum_length + 1):
        for symbols in product(alphabet, repeat=length):
            yield "".join(symbols)


@pytest.mark.parametrize(
    ("name", "document", "accessible", "minimum_states", "samples"),
    GOLDEN_AUTOMATA,
)
def test_golden_automata_match_hand_computed_results(
    name: str,
    document: dict[str, Any],
    accessible: list[str],
    minimum_states: int,
    samples: dict[str, bool],
) -> None:
    reachable_response = client.post(
        "/api/execute",
        json={"automaton": document, "operation": "accessible_states"},
    )
    assert reachable_response.status_code == 200, (name, reachable_response.text)
    assert reachable_response.json()["value"] == accessible, name

    minimized_response = client.post(
        "/api/execute",
        json={"automaton": document, "operation": "brzozowski_minimize"},
    )
    assert minimized_response.status_code == 200, (
        name,
        minimized_response.text,
    )
    minimized = minimized_response.json()["automaton"]
    assert minimized["type"] == "DFA", name
    assert len(minimized["states"]) == minimum_states, name

    source = editor_to_automaton(document)
    language_oracle = (
        editor_to_automaton(minimized)
        if document["type"] == "GNFA"
        else source
    )
    simulation_document = (
        minimized if document["type"] == "GNFA" else document
    )
    for word, expected in samples.items():
        response = client.post(
            "/api/simulate",
            json={"automaton": simulation_document, "word": word},
        )
        assert response.status_code == 200, (name, word, response.text)
        assert response.json()["accepted"] is expected, (name, word)

    regex_response = client.post(
        "/api/execute",
        json={"automaton": document, "operation": "to_regex"},
    )
    assert regex_response.status_code == 200, (
        name,
        regex_response.text,
    )
    regex = regex_response.json()["value"]
    if regex is None:
        assert name == "empty_language"
        for word in _all_words(tuple(sorted(source.input_symbols)), 6):
            assert not language_oracle.accepts(word), (name, word)
        return

    regex_automaton = regex_to_nfa(
        regex, input_symbols=source.input_symbols
    )
    for word in _all_words(tuple(sorted(source.input_symbols)), 6):
        assert language_oracle.accepts(word) == regex_automaton.accepts(word), (
            name,
            regex,
            word,
        )


def test_golden_comparison_reports_empty_word_as_shortest_witness() -> None:
    even_a = GOLDEN_AUTOMATA[1].values[1]
    ends_a = GOLDEN_AUTOMATA[0].values[1]

    response = client.post(
        "/api/compare",
        json={"automaton": even_a, "other": ends_a},
    )

    assert response.status_code == 200
    assert response.json()["equivalent"] is False
    assert response.json()["counterexample"] == ""


def test_golden_partial_dfa_complement_is_complete_and_universal() -> None:
    empty_language = GOLDEN_AUTOMATA[6].values[1]

    response = client.post(
        "/api/execute",
        json={"automaton": empty_language, "operation": "complement"},
    )

    assert response.status_code == 200
    result = response.json()["automaton"]
    assert result["type"] == "DFA"
    assert len(result["states"]) == 1
    assert result["final_states"] == [state["id"] for state in result["states"]]
    for word in ("", "a", "aaaa"):
        simulation = client.post(
            "/api/simulate",
            json={"automaton": result, "word": word},
        )
        assert simulation.json()["accepted"] is True
