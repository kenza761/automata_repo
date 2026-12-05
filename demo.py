"""Démonstration pédagogique des fonctionnalités validées du projet."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.services import (
    compare_automata,
    execute_operation,
    load_automaton_json,
    parse_regular_grammar_json,
    render_svg,
    serialize_automaton,
    serialize_regular_grammar,
    simulate_word,
)
from automata_extensions import (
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


def _even_a_dfa() -> ExtendedDFA:
    """Build a complete DFA accepting words with an even number of ``a``."""
    return ExtendedDFA(
        states=frozenset({"even", "odd"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "even": {"a": "odd", "b": "even"},
            "odd": {"a": "even", "b": "odd"},
        },
        initial_state="even",
        final_states=frozenset({"even"}),
    )


def _a_plus_dfa() -> ExtendedDFA:
    """Build a partial DFA accepting one or more ``a`` symbols."""
    return ExtendedDFA(
        states=frozenset({"start", "final"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "start": {"a": "final"},
            "final": {"a": "final"},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
        allow_partial=True,
    )


def _a_star_b_nfa() -> ExtendedNFA:
    """Build an epsilon-NFA accepting ``a*b``."""
    return ExtendedNFA(
        states=frozenset({"start", "middle", "final"}),
        input_symbols=frozenset({"a", "b"}),
        transitions={
            "start": {"a": {"start"}, "": {"middle"}},
            "middle": {"b": {"final"}},
            "final": {},
        },
        initial_state="start",
        final_states=frozenset({"final"}),
    )


def _normalise(value: Any) -> Any:
    """Convert unordered collections in examples to stable tuples."""
    if isinstance(value, (set, frozenset)):
        return tuple(sorted((_normalise(item) for item in value), key=repr))
    if isinstance(value, tuple):
        return tuple(_normalise(item) for item in value)
    return value


def _show(label: str, value: Any) -> None:
    print(f"{label}: {_normalise(value)!r}")


def _states(automaton: Any) -> tuple[Any, ...]:
    return tuple(sorted(automaton.states, key=repr))


def generate_diagrams(directory: Path | None = None) -> tuple[Path, ...]:
    """Generate the README automaton images through the public SVG/PNG API."""
    target = directory or Path(__file__).parent / "docs" / "img"
    target.mkdir(parents=True, exist_ok=True)
    examples = {
        "dfa_even_a": _even_a_dfa(),
        "nfa_a_star_b": _a_star_b_nfa(),
    }
    created: list[Path] = []
    for name, automaton in examples.items():
        svg_path = target / f"{name}.svg"
        png_path = target / f"{name}.png"
        svg_source = automaton.svg().replace("\r\n", "\n").replace("\r", "\n")
        svg_path.write_bytes(svg_source.encode("utf-8"))
        png_path.write_bytes(automaton.png())
        created.extend((svg_path, png_path))
    return tuple(created)


def main() -> None:
    """Run the demonstrations in an order from construction to the local UI."""
    dfa = _even_a_dfa()
    other_dfa = _a_plus_dfa()
    nfa = _a_star_b_nfa()
    gnfa = ExtendedGNFA.from_nfa(nfa)

    print("=== 1. Automates et acceptation ===")
    _show("DFA.states", _states(dfa))
    _show("DFA.accepts('aab')", dfa.accepts("aab"))
    _show("NFA.accepts('aab')", nfa.accepts("aab"))
    _show("NFA.trace('aab')", nfa.trace("aab"))
    _show("GNFA.to_regex()", gnfa.to_regex())
    _show("GNFA.is_empty", gnfa.is_empty())
    _show("GNFA.is_finite", gnfa.is_finite())

    print("\n=== 2. Analyse et structure ===")
    _show("dfs_iterative", dfa.dfs_iterative())
    _show("dfs_recursive", dfa.dfs_recursive())
    _show("bfs", dfa.bfs())
    _show("accessible_states", dfa.accessible_states())
    _show("is_accessible('odd')", dfa.is_accessible("odd"))
    _show("reachable_states_from('odd')", dfa.reachable_states_from("odd"))
    _show("coaccessible_states", dfa.coaccessible_states())
    _show("is_coaccessible('odd')", dfa.is_coaccessible("odd"))
    _show("useful_states", dfa.useful_states())
    _show("predecessor_states('odd')", dfa.predecessor_states("odd"))
    _show("induced_subautomaton.states", _states(dfa.induced_subautomaton(dfa.states)))
    _show("strongly_connected_components", dfa.strongly_connected_components())
    _show("has_cycle", dfa.has_cycle())
    _show("has_cycle_from('even')", dfa.has_cycle_from("even"))
    _show("is_trim", dfa.is_trim())
    _show("trim.states", _states(dfa.trim()))
    _show("is_empty", dfa.is_empty())
    _show("is_finite", dfa.is_finite())

    print("\n=== 3. Complétude, opérations et relations ===")
    _show("is_complete", other_dfa.is_complete())
    _show("complete.is_complete", other_dfa.complete().is_complete())
    _show("is_deterministic", nfa.is_deterministic())
    _show("complement.accepts('')", dfa.complement().accepts(""))
    _show(
        "cartesian_product XOR accepts('a')",
        dfa.cartesian_product(
            other_dfa, lambda left, right: left ^ right
        ).accepts("a"),
    )
    _show("union.accepts('')", dfa.union(other_dfa).accepts(""))
    _show("intersection.accepts('a')", dfa.intersection(other_dfa).accepts("a"))
    _show("difference.accepts('')", dfa.difference(other_dfa).accepts(""))
    _show("is_subset", dfa.is_subset(other_dfa))
    _show("issubset", dfa.issubset(other_dfa))
    _show("is_equivalent", dfa.is_equivalent(other_dfa))
    _show("counterexample", dfa.counterexample(other_dfa))
    _show("is_isomorphic", dfa.is_isomorphic(other_dfa))
    _show("is_universal", dfa.is_universal())
    _show("reverse.accepts('baa')", nfa.reverse().accepts("baa"))
    _show("is_prefix_closed", dfa.is_prefix_closed())
    _show(
        "largest_prefix_closed_sublanguage.accepts('')",
        dfa.largest_prefix_closed_sublanguage().accepts(""),
    )

    print("\n=== 4. Minimisation et automates résiduels ===")
    _show("distinguishable_pairs", dfa.distinguishable_pairs())
    _show(
        "are_states_distinguishable",
        dfa.are_states_distinguishable("even", "odd"),
    )
    _show("myhill_nerode_classes", dfa.myhill_nerode_classes())
    _show("is_minimal", dfa.is_minimal())
    _show("minimize.states", len(dfa.minimize().states))
    _show("brzozowski_minimize.states", len(dfa.brzozowski_minimize().states))
    _show("NFA.brzozowski_minimize.is_minimal", nfa.brzozowski_minimize().is_minimal())
    _show("residual_automaton.complete", dfa.residual_automaton().is_complete())

    print("\n=== 5. Conversions NFA ===")
    _show("epsilon_closure('start')", nfa.epsilon_closure("start"))
    _show("NFA.is_complete", nfa.is_complete())
    _show("NFA.complete.is_complete", nfa.complete().is_complete())
    _show("NFA.complement.accepts('')", nfa.complement().accepts(""))
    no_epsilon = nfa.eliminate_lambda()
    _show(
        "eliminate_lambda.has_epsilon",
        any("" in paths for paths in no_epsilon.transitions.values()),
    )
    _show("determinize.accepts('aab')", nfa.determinize().accepts("aab"))
    _show("NFA.to_regex()", nfa.to_regex())
    _show("NFA.union.accepts('aab')", nfa.union(nfa).accepts("aab"))
    _show("NFA.intersection.accepts('aab')", nfa.intersection(nfa).accepts("aab"))
    _show("NFA.difference.is_empty", nfa.difference(nfa).is_empty())
    _show("concatenate.accepts('aabb')", nfa.concatenate(nfa).accepts("aabb"))
    _show("kleene_star.accepts('')", nfa.kleene_star().accepts(""))
    _show("left_quotient.accepts('b')", nfa.left_quotient(nfa).accepts("b"))
    _show("right_quotient.accepts('aab')", nfa.right_quotient(nfa).accepts("aab"))

    print("\n=== 6. Expressions régulières ===")
    regex_nfa = regex_to_nfa("a*b", input_symbols={"a", "b"})
    _show("regex_to_nfa.accepts('aab')", regex_nfa.accepts("aab"))
    _show(
        "ExtendedNFA.from_regex.accepts('b')",
        ExtendedNFA.from_regex("a*b", input_symbols={"a", "b"}).accepts("b"),
    )
    _show("nfa_to_dfa.accepts('aab')", nfa_to_dfa(regex_nfa).accepts("aab"))
    regex_dfa = ExtendedDFA.from_nfa(regex_nfa)
    _show(
        "dfa_to_regex_by_state_elimination",
        dfa_to_regex_by_state_elimination(regex_dfa),
    )
    _show("dfa_to_regex_by_arden", dfa_to_regex_by_arden(regex_dfa))
    _show("ExtendedDFA.to_regex", regex_dfa.to_regex())
    _show("ExtendedDFA.to_regex_arden", regex_dfa.to_regex_arden())
    _show(
        "regex_to_dfa_by_derivatives.accepts('aab')",
        regex_to_dfa_by_derivatives(
            "a*b", input_symbols={"a", "b"}
        ).accepts("aab"),
    )

    print("\n=== 7. Grammaire régulière ===")
    grammar = nfa.to_regular_grammar()
    grammar_nfa = ExtendedNFA.from_regular_grammar(grammar)
    _show("to_regular_grammar.production_count", len(grammar.productions))
    _show("from_regular_grammar.accepts('aab')", grammar_nfa.accepts("aab"))
    _show("derivation_trees('aab').count", len(grammar.derivation_trees("aab")))
    start = Nonterminal("S")
    explicit_grammar = RegularGrammar(
        frozenset({start}),
        frozenset({"a"}),
        start,
        frozenset({(start, ("a", start)), (start, ())}),
    )
    grammar_json = serialize_regular_grammar(explicit_grammar)
    parsed_grammar = parse_regular_grammar_json(grammar_json)
    _show("grammar serialization bytes", len(grammar_json))
    _show("grammar JSON round-trip", parsed_grammar == explicit_grammar)

    print("\n=== 8. Visualisation et échanges de données ===")
    _show("graph type", type(dfa.graph()).__name__)
    _show("dot header", dfa.dot().splitlines()[0])
    _show("svg characters", len(dfa.svg()))
    _show("png signature", dfa.png().startswith(b"\x89PNG"))
    _show("pdf signature", dfa.pdf().startswith(b"%PDF"))
    _show("tikz header", dfa.tikz().splitlines()[0])
    serialized = serialize_automaton(dfa)
    restored = load_automaton_json(serialized)
    _show("JSON round-trip equivalent", dfa.is_equivalent(restored))
    _show("render_svg characters", len(render_svg(dfa)))

    print("\n=== 9. Services de l'application ===")
    _show("execute_operation('is_complete')", execute_operation(dfa, "is_complete").value)
    _show("simulate_word.accepted", simulate_word(dfa, "aab").accepted)
    comparison = compare_automata(dfa, other_dfa)
    _show("compare_automata.equivalent", comparison.equivalent)
    _show("compare_automata.counterexample", comparison.counterexample)
    _show("app operation families", 8)
    _show("run the local site", "python -m uvicorn app.server:app --reload")

    image_paths = generate_diagrams()
    project_root = Path(__file__).parent
    _show(
        "generated images",
        tuple(path.relative_to(project_root).as_posix() for path in image_paths),
    )


if __name__ == "__main__":
    main()
