"""Conversions between the visual editor document and public automata types."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping
from math import cos, isfinite, pi, sin
from typing import Any

from automata_extensions import (
    AutomatonException,
    ExtendedDFA,
    ExtendedFA,
    ExtendedGNFA,
    ExtendedNFA,
    RegexException,
)

_AUTOMATON_TYPES = {
    "DFA": ExtendedDFA,
    "NFA": ExtendedNFA,
    "GNFA": ExtendedGNFA,
}


def _string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"Le champ « {field} » doit être une liste de chaînes.")
    if len(value) != len(set(value)):
        raise ValueError(f"Le champ « {field} » contient des doublons.")
    return value


def editor_to_automaton(document: Mapping[str, Any]) -> ExtendedFA:
    """Convert an editor document to a validated extended automaton."""
    from app.services import load_automaton_json

    if not isinstance(document, Mapping):
        raise TypeError("Le document de l'automate doit être un objet JSON.")

    kind = document.get("type")
    if kind not in _AUTOMATON_TYPES:
        raise ValueError("Le champ « type » doit valoir DFA, NFA ou GNFA.")

    states_data = document.get("states")
    if not isinstance(states_data, list) or not states_data:
        raise ValueError("Le champ « states » doit contenir au moins un état.")
    states: list[str] = []
    for state in states_data:
        if not isinstance(state, Mapping) or not isinstance(state.get("id"), str):
            raise TypeError("Chaque état doit contenir un identifiant texte « id ».")
        if not state["id"]:
            raise ValueError("L'identifiant d'un état ne peut pas être vide.")
        states.append(state["id"])
        for coordinate in ("x", "y"):
            value = state.get(coordinate, 0)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
            ):
                raise ValueError(f"La coordonnée « {coordinate} » doit être finie.")
    if len(states) != len(set(states)):
        raise ValueError("Les identifiants des états doivent être uniques.")

    state_set = set(states)
    initial = document.get("initial_state")
    if not isinstance(initial, str) or initial not in state_set:
        raise ValueError("L'état initial doit référencer un état déclaré.")
    final_states = _string_list(document.get("final_states"), "final_states")
    if not set(final_states) <= state_set:
        raise ValueError("Les états finaux doivent être déclarés dans « states ».")

    raw_edges = document.get("transitions")
    if not isinstance(raw_edges, list):
        raise TypeError("Le champ « transitions » doit être une liste.")
    alphabet_data = document.get("input_symbols")
    alphabet_is_explicit = alphabet_data is not None
    alphabet = (
        set(_string_list(alphabet_data, "input_symbols"))
        if alphabet_data is not None
        else set()
    )
    transitions: dict[str, dict[str, Any]] = {state: {} for state in states}
    gnfa_edges: dict[tuple[str, str], list[str]] = defaultdict(list)

    for edge in raw_edges:
        if not isinstance(edge, Mapping):
            raise TypeError("Chaque transition doit être un objet.")
        source, target = edge.get("source"), edge.get("target")
        if source not in state_set or target not in state_set:
            raise ValueError("Une transition référence un état non déclaré.")
        symbols = _string_list(edge.get("symbols"), "symbols")
        if not symbols:
            raise ValueError("Une transition doit avoir au moins une étiquette.")

        if kind == "GNFA":
            if source == next(iter(final_states), None):
                raise ValueError("Un état final GNFA ne peut avoir de transitions sortantes.")
            if target == initial:
                raise ValueError("Un état initial GNFA ne peut avoir de transitions entrantes.")
            for symbol in symbols:
                expression = "" if symbol == "ε" else symbol
                if expression:
                    try:
                        expression_alphabet = ExtendedNFA.from_regex(
                            expression
                        ).input_symbols
                    except (
                        AutomatonException,
                        RegexException,
                        TypeError,
                        ValueError,
                    ) as error:
                        raise ValueError(
                            f"Expression régulière GNFA invalide : {error}"
                        ) from error
                    if alphabet_is_explicit and not expression_alphabet <= alphabet:
                        raise ValueError(
                            "L'alphabet déclaré ne contient pas tous les symboles "
                            "des expressions GNFA."
                        )
                    alphabet.update(expression_alphabet)
                gnfa_edges[source, target].append(expression)
            continue

        for symbol in symbols:
            normalized = "" if kind == "NFA" and symbol == "ε" else symbol
            if kind == "DFA" and normalized in {"", "ε"}:
                raise ValueError("Un DFA ne peut pas avoir de transition epsilon.")
            if normalized:
                if len(normalized) != 1:
                    raise ValueError("Chaque symbole d'entrée doit être un caractère.")
                alphabet.add(normalized)
            if kind == "DFA":
                previous = transitions[source].get(normalized)
                if previous is not None and previous != target:
                    raise ValueError(
                        "Un DFA ne peut avoir qu'une destination par symbole."
                    )
                transitions[source][normalized] = target
            else:
                transitions[source].setdefault(normalized, set()).add(target)

    data: dict[str, Any] = {
        "type": kind,
        "states": states,
        "input_symbols": sorted(alphabet),
        "initial_state": initial,
        "final_states": final_states,
    }

    if kind == "GNFA":
        if len(final_states) != 1 or initial == final_states[0]:
            raise ValueError("Un GNFA doit avoir un état initial et un état final distincts.")
        final = final_states[0]
        gnfa_transitions: dict[str, dict[str, str | None]] = {}
        for source in states:
            if source == final:
                continue
            destinations = {
                target: expression
                for target, expression in (
                    (target, "|".join(expressions))
                    for (edge_source, target), expressions in gnfa_edges.items()
                    if edge_source == source
                )
            }
            for target in states:
                if target != initial:
                    destinations.setdefault(target, None)
            gnfa_transitions[source] = destinations
        data["final_state"] = final
        data["transitions"] = gnfa_transitions
    else:
        if kind == "NFA":
            transitions = {
                source: {
                    symbol: sorted(destinations)
                    for symbol, destinations in paths.items()
                }
                for source, paths in transitions.items()
            }
        data["transitions"] = transitions
        if kind == "DFA":
            data["allow_partial"] = True

    return load_automaton_json(json.dumps(data, ensure_ascii=False))


def _layout(states: list[str]) -> dict[str, dict[str, float]]:
    count = len(states)
    return {
        state: {
            "x": round(250 + 180 * cos(2 * pi * index / count), 2),
            "y": round(180 + 140 * sin(2 * pi * index / count), 2),
        }
        for index, state in enumerate(states)
    }


def automaton_to_editor(
    automaton: ExtendedFA,
    *,
    positions: Mapping[str, Mapping[str, float]] | None = None,
) -> dict[str, Any]:
    """Convert an extended automaton to the visual editor document."""
    from app.services import serialize_automaton

    data = json.loads(serialize_automaton(automaton))
    state_ids = data["states"]
    ordered_states = sorted(
        automaton.states,
        key=lambda state: (type(state).__qualname__, repr(state)),
    )
    if all(isinstance(state, str) for state in ordered_states):
        labels = {state: state for state in ordered_states}
    else:
        labels = {
            state: f"q{index}" for index, state in enumerate(ordered_states)
        }
    default_positions = _layout(state_ids)
    positioned_states = []
    for state in state_ids:
        position = (positions or {}).get(state, default_positions[state])
        positioned_states.append(
            {
                "id": state,
                "x": float(position["x"]),
                "y": float(position["y"]),
            }
        )

    edges_by_pair: dict[tuple[str, str], set[str]] = defaultdict(set)
    if isinstance(automaton, ExtendedDFA):
        for source, paths in automaton.transitions.items():
            for symbol, target in paths.items():
                edges_by_pair[labels[source], labels[target]].add(symbol or "ε")
    elif isinstance(automaton, ExtendedNFA):
        for source, paths in automaton.transitions.items():
            for symbol, targets in paths.items():
                for target in targets:
                    edges_by_pair[labels[source], labels[target]].add(symbol or "ε")
    elif isinstance(automaton, ExtendedGNFA):
        for source, paths in automaton.transitions.items():
            for target, expression in paths.items():
                if expression is not None:
                    edges_by_pair[labels[source], labels[target]].add(
                        expression or "ε"
                    )
    else:
        raise TypeError("Seuls les DFA, NFA et GNFA étendus peuvent être exportés.")

    transitions = [
        {"source": source, "target": target, "symbols": sorted(symbols)}
        for (source, target), symbols in sorted(edges_by_pair.items())
    ]
    final_states = (
        [data["final_state"]]
        if isinstance(automaton, ExtendedGNFA)
        else data["final_states"]
    )
    return {
        "type": data["type"],
        "states": positioned_states,
        "input_symbols": data["input_symbols"],
        "initial_state": data["initial_state"],
        "final_states": final_states,
        "transitions": transitions,
    }
