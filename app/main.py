"""Streamlit interface for exploring validated automata extensions."""

from __future__ import annotations

import json
from typing import Any

import streamlit as st
from graphviz.backend.execute import CalledProcessError, ExecutableNotFound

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
from automata_extensions import ExtendedDFA, ExtendedFA, ExtendedNFA, RegularGrammar

_PRESETS: dict[str, str] = {
    "dfa_ends_in_a": json.dumps(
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
        },
        ensure_ascii=False,
        indent=2,
    ),
    "nfa_contains_aa": json.dumps(
        {
            "type": "NFA",
            "states": ["start", "seen-a", "final"],
            "input_symbols": ["a", "b"],
            "initial_state": "start",
            "final_states": ["final"],
            "transitions": {
                "start": {"a": ["start", "seen-a"], "b": ["start"]},
                "seen-a": {"a": ["final"], "b": []},
                "final": {"a": ["final"], "b": ["final"]},
            },
        },
        ensure_ascii=False,
        indent=2,
    ),
    "gnfa_recognizes_a": json.dumps(
        {
            "type": "GNFA",
            "states": ["start", "final"],
            "input_symbols": ["a"],
            "initial_state": "start",
            "final_state": "final",
            "transitions": {"start": {"final": "a"}, "final": {}},
        },
        ensure_ascii=False,
        indent=2,
    ),
}
_PRESET_LABELS = {
    "dfa_ends_in_a": "DFA — mots se terminant par a",
    "nfa_contains_aa": "NFA — contient aa",
    "gnfa_recognizes_a": "GNFA — reconnaît a",
}

_SECOND_PRESET = json.dumps(
    {
        "type": "DFA",
        "states": ["p0", "p1"],
        "input_symbols": ["a", "b"],
        "initial_state": "p0",
        "final_states": ["p1"],
        "allow_partial": False,
        "transitions": {
            "p0": {"a": "p1", "b": "p0"},
            "p1": {"a": "p0", "b": "p1"},
        },
    },
    ensure_ascii=False,
    indent=2,
)

_GRAMMAR_PRESET = json.dumps(
    {
        "nonterminals": ["S"],
        "terminals": ["a", "b"],
        "start_symbol": "S",
        "productions": [
            {"left": "S", "right": []},
            {"left": "S", "right": ["a", {"nonterminal": "S"}]},
            {"left": "S", "right": ["b"]},
        ],
    },
    ensure_ascii=False,
    indent=2,
)

_FAMILIES = (
    "Analyse",
    "Structure",
    "Relations entre deux automates",
    "Minimisation",
    "Conversions",
    "Regex",
    "Grammaires",
    "Simulation",
)


def _show_svg(automaton: ExtendedFA, highlighted: frozenset[Any] = frozenset()) -> None:
    try:
        svg = render_svg(automaton, highlighted)
    except (TypeError, ValueError) as error:
        st.error(str(error))
        return
    st.iframe(svg, height=320, alt="Automate représenté en SVG")


def _load_sidebar_automata() -> tuple[ExtendedFA | None, ExtendedFA | None]:
    st.sidebar.header("Automate")
    if "automaton_json" not in st.session_state:
        st.session_state["automaton_json"] = _PRESETS["dfa_ends_in_a"]
    preset_name = st.sidebar.selectbox(
        "Exemples prédéfinis",
        tuple(_PRESETS),
        format_func=lambda name: _PRESET_LABELS[name],
        key="preset_choice",
    )
    if st.sidebar.button("Charger l'exemple", key="load_preset"):
        preset_json = _PRESETS[preset_name]
        st.session_state["automaton_json"] = preset_json
        st.session_state["current_automaton"] = None
        try:
            st.session_state["current_automaton"] = load_automaton_json(preset_json)
            st.sidebar.success("Exemple chargé et validé.")
        except (TypeError, ValueError) as error:
            st.sidebar.error(f"Exemple invalide : {error}")

    uploaded = st.sidebar.file_uploader(
        "Importer un automate JSON", type=("json",), key="automaton_upload"
    )
    if uploaded is not None and st.sidebar.button(
        "Utiliser le fichier", key="load_upload"
    ):
        try:
            st.session_state["automaton_json"] = uploaded.getvalue().decode("utf-8")
        except UnicodeDecodeError as error:
            st.sidebar.error(f"Le fichier n'est pas en UTF-8 : {error}")

    with st.sidebar.form("automaton_form"):
        source = st.text_area(
            "Définition JSON",
            key="automaton_json",
            height=260,
            help="Déclarez les états, l'alphabet, les transitions et les états finaux.",
        )
        submitted = st.form_submit_button("Valider et charger")
    if submitted:
        st.session_state["current_automaton"] = None
        try:
            st.session_state["current_automaton"] = load_automaton_json(source)
            st.sidebar.success("Automate chargé et validé.")
        except (TypeError, ValueError) as error:
            st.sidebar.error(f"Définition invalide : {error}")
    elif "current_automaton" not in st.session_state:
        try:
            st.session_state["current_automaton"] = load_automaton_json(
                st.session_state["automaton_json"]
            )
        except (TypeError, ValueError) as error:
            st.session_state["current_automaton"] = None
            st.sidebar.error(f"Exemple initial invalide : {error}")

    with st.sidebar.expander("Second automate (comparaisons)"):
        if "second_automaton_json" not in st.session_state:
            st.session_state["second_automaton_json"] = _SECOND_PRESET
        second_source = st.text_area(
            "JSON du second automate",
            key="second_automaton_json",
            height=220,
        )
        if st.button("Valider le second automate", key="load_second"):
            st.session_state["second_automaton"] = None
            try:
                st.session_state["second_automaton"] = load_automaton_json(
                    second_source
                )
                st.success("Second automate chargé.")
            except (TypeError, ValueError) as error:
                st.error(f"Second automate invalide : {error}")

    return (
        st.session_state.get("current_automaton"),
        st.session_state.get("second_automaton"),
    )


def _operation_parameters(
    spec: OperationSpec, automaton: ExtendedFA
) -> dict[str, Any]:
    parameters: dict[str, Any] = {}
    states = sorted(automaton.states, key=repr)
    if spec.argument in {"state", "optional_state"}:
        if spec.argument == "optional_state":
            options = [None, *states]
            parameters["state"] = st.selectbox(
                "État de départ (facultatif)",
                options,
                format_func=lambda state: "État initial" if state is None else str(state),
                key=f"{spec.key}_state",
            )
        else:
            parameters["state"] = st.selectbox(
                "État", states, format_func=str, key=f"{spec.key}_state"
            )
    elif spec.argument == "state_pair":
        parameters["first_state"] = st.selectbox(
            "Premier état", states, format_func=str, key=f"{spec.key}_first"
        )
        parameters["second_state"] = st.selectbox(
            "Second état", states, format_func=str, key=f"{spec.key}_second"
        )
    elif spec.argument == "states":
        parameters["states"] = st.multiselect(
            "États conservés", states, default=states, format_func=str,
            key=f"{spec.key}_states",
        )
    elif spec.argument == "word":
        parameters["word"] = st.text_input(
            "Mot à tester", key=f"{spec.key}_word"
        )
    elif spec.argument == "trap_state":
        parameters["trap_state"] = st.text_input(
            "Nom de l'état puits (facultatif)", key=f"{spec.key}_trap"
        ) or None
    elif spec.argument == "regex":
        parameters["regex"] = st.text_input(
            "Expression régulière", value="(a|b)*", key=f"{spec.key}_regex"
        )
        alphabet = ",".join(sorted(automaton.input_symbols))
        raw_symbols = st.text_input(
            "Alphabet (symboles séparés par des virgules)",
            value=alphabet,
            key=f"{spec.key}_alphabet",
        )
        parameters["input_symbols"] = frozenset(
            symbol.strip() for symbol in raw_symbols.split(",") if symbol.strip()
        )
    elif spec.argument == "grammar":
        grammar_json = st.text_area(
            "Grammaire régulière JSON",
            value=_GRAMMAR_PRESET,
            key=f"{spec.key}_grammar",
        )
        parameters["grammar"] = parse_regular_grammar_json(grammar_json)
    elif spec.argument == "grammar_word":
        parameters["word"] = st.text_input(
            "Mot à dériver", key=f"{spec.key}_grammar_word"
        )
    elif spec.argument == "product":
        parameters["predicate"] = st.selectbox(
            "États finaux du produit",
            (
                "intersection",
                "union",
                "différence gauche-droite",
                "différence symétrique",
            ),
            key=f"{spec.key}_predicate",
        )
    return parameters


def _render_operation_tab(
    family: str,
    automaton: ExtendedFA,
    other: ExtendedFA | None,
) -> None:
    specs = [
        spec
        for spec in OPERATION_CATALOG
        if spec.family == family and isinstance(automaton, spec.automaton_types)
    ]
    if not specs:
        st.info("Aucune opération validée n'est disponible pour ce type.")
        return
    selected = st.selectbox(
        "Algorithme",
        specs,
        format_func=lambda spec: spec.label,
        key=f"{family}_operation",
    )
    st.caption(selected.explanation)
    try:
        parameters = _operation_parameters(selected, automaton)
    except (TypeError, ValueError) as error:
        st.error(f"Paramètres invalides : {error}")
        return
    if selected.argument in {"other", "product"} and other is None:
        st.info("Chargez un second automate dans la barre latérale.")
    if st.button("Exécuter", key=f"{family}_execute"):
        try:
            result = execute_operation(
                automaton,
                selected.key,
                parameters=parameters,
                other=other,
            )
        except (TypeError, ValueError) as error:
            st.error(str(error))
            return
        left, right = st.columns(2)
        with left:
            st.markdown("**Avant**")
            _show_svg(automaton)
        with right:
            st.markdown("**Résultat**")
            st.write(result.text)
            if isinstance(result.value, RegularGrammar):
                st.download_button(
                    "Télécharger la grammaire JSON",
                    serialize_regular_grammar(result.value),
                    file_name="grammaire.json",
                    mime="application/json",
                    key=f"{family}_grammar_download",
                )
            if result.automaton is not None:
                _show_svg(result.automaton)
            else:
                st.caption("Aucun nouvel automate n'est produit par cette analyse.")
                _show_svg(automaton)


def _render_simulation(automaton: ExtendedFA) -> None:
    st.caption("Suivez les états actifs après chaque symbole du mot.")
    word = st.text_input("Mot à simuler", key="simulation_word")
    if st.button("Lancer la simulation", key="simulation_run"):
        st.session_state["simulation_result"] = None
        try:
            st.session_state["simulation_result"] = simulate_word(automaton, word)
        except (TypeError, ValueError) as error:
            st.error(str(error))
    result = st.session_state.get("simulation_result")
    if result is None:
        return
    last_step = len(result.configurations) - 1
    if last_step:
        step = st.slider(
            "Étape de lecture",
            min_value=0,
            max_value=last_step,
            value=last_step,
            key="simulation_step",
        )
    else:
        step = 0
        st.caption("Mot vide : seule l'étape initiale est disponible.")
    configuration = result.configurations[step]
    highlighted = (
        configuration
        if isinstance(configuration, frozenset)
        else frozenset({configuration})
    )
    before, after = st.columns(2)
    with before:
        st.markdown("**Automate original**")
        _show_svg(automaton)
    with after:
        st.markdown(f"**Après {step} symbole(s)**")
        _show_svg(automaton, highlighted)
    st.success("Mot accepté." if result.accepted else "Mot refusé.")
    st.code(
        "\n".join(
            f"Étape {index}: {configuration!r}"
            for index, configuration in enumerate(result.configurations)
        )
    )


def _render_downloads(automaton: ExtendedFA) -> None:
    st.subheader("Téléchargements")
    left, middle, right = st.columns(3)
    try:
        with left:
            st.download_button(
                "Télécharger SVG",
                render_svg(automaton).encode("utf-8"),
                file_name="automate.svg",
                mime="image/svg+xml",
            )
        with middle:
            st.download_button(
                "Télécharger PNG",
                automaton.png(),
                file_name="automate.png",
                mime="image/png",
            )
        with right:
            st.download_button(
                "Télécharger TikZ",
                automaton.tikz(),
                file_name="automate.tex",
                mime="text/plain",
            )
        st.download_button(
            "Exporter JSON",
            serialize_automaton(automaton),
            file_name="automate.json",
            mime="application/json",
        )
    except (
        CalledProcessError,
        ExecutableNotFound,
        TypeError,
        ValueError,
    ) as error:
        st.error(f"Export impossible : {error}")


def main() -> None:
    """Render the local automata-explorer application."""
    st.set_page_config(page_title="Automates — laboratoire", layout="wide")
    st.title("Laboratoire d'automates finis")
    st.write(
        "Explorez les algorithmes validés de **automata_extensions**. "
        "Les transformations produisent un nouvel automate."
    )
    automaton, other = _load_sidebar_automata()
    if automaton is None:
        st.info("Chargez un automate valide dans la barre latérale pour commencer.")
        return

    st.subheader(f"Automate actif — {type(automaton).__name__}")
    _show_svg(automaton)
    _render_downloads(automaton)
    if other is not None:
        with st.expander("Comparer deux automates"):
            left, right = st.columns(2)
            with left:
                st.markdown("**Automate principal**")
                _show_svg(automaton)
            with right:
                st.markdown("**Second automate**")
                _show_svg(other)
            if st.button("Comparer les langages", key="compare_automata"):
                try:
                    comparison = compare_automata(automaton, other)
                except (TypeError, ValueError) as error:
                    st.error(str(error))
                else:
                    if comparison.equivalent:
                        st.success("Les langages sont équivalents.")
                    else:
                        witness = (
                            "ε (mot vide)"
                            if comparison.counterexample == ""
                            else repr(comparison.counterexample)
                        )
                        st.warning(
                            "Contre-exemple le plus court : "
                            f"`{witness}`"
                        )
                    st.write(
                        "Automates isomorphes : "
                        + ("oui" if comparison.isomorphic else "non")
                    )

    tabs = st.tabs(_FAMILIES)
    for family, tab in zip(_FAMILIES, tabs):
        with tab:
            if family == "Simulation":
                if isinstance(automaton, (ExtendedDFA, ExtendedNFA)):
                    _render_simulation(automaton)
                else:
                    st.info("La simulation des mots concerne les DFA et les NFA.")
            elif family == "Relations entre deux automates":
                _render_operation_tab(family, automaton, other)
            else:
                _render_operation_tab(family, automaton, other)


if __name__ == "__main__":
    main()
