"""Tests for regular-grammar conversions and residual automata."""

from itertools import product
from typing import Any

import pytest

from automata_extensions import (
    DerivationTree,
    ExtendedDFA,
    ExtendedNFA,
    Nonterminal,
    RegularGrammar,
)


def _words(alphabet: frozenset[str], maximum_length: int = 6) -> list[str]:
    words = [""]
    symbols = tuple(sorted(alphabet))
    for length in range(1, maximum_length + 1):
        words.extend(
            "".join(symbols_in_word)
            for symbols_in_word in product(symbols, repeat=length)
        )
    return words


def _automaton_snapshot(automaton: Any) -> Any:
    return automaton.input_parameters


def _grammar_star_a() -> RegularGrammar:
    start = Nonterminal("S")
    return RegularGrammar(
        frozenset({start}),
        frozenset({"a"}),
        start,
        frozenset({(start, ("a", start)), (start, ())}),
    )


def _grammar_one_a() -> RegularGrammar:
    start = Nonterminal("S")
    return RegularGrammar(
        frozenset({start}),
        frozenset({"a"}),
        start,
        frozenset({(start, ("a",))}),
    )


def _grammar_epsilon() -> RegularGrammar:
    start = Nonterminal("S")
    return RegularGrammar(
        frozenset({start}),
        frozenset({"a"}),
        start,
        frozenset({(start, ())}),
    )


def _grammar_empty() -> RegularGrammar:
    start = Nonterminal("S")
    return RegularGrammar(frozenset({start}), frozenset({"a"}), start, frozenset())


def _grammar_ab() -> RegularGrammar:
    start, middle = Nonterminal("S"), Nonterminal("A")
    return RegularGrammar(
        frozenset({start, middle}),
        frozenset({"a", "b"}),
        start,
        frozenset({(start, ("a", middle)), (middle, ("b",))}),
    )


def _grammar_ambiguous_ab() -> RegularGrammar:
    start, first, second = (
        Nonterminal("S"),
        Nonterminal("A"),
        Nonterminal("B"),
    )
    return RegularGrammar(
        frozenset({start, first, second}),
        frozenset({"a", "b"}),
        start,
        frozenset(
            {
                (start, ("a", first)),
                (start, ("a", second)),
                (first, ("b",)),
                (second, ("b",)),
            }
        ),
    )


def _grammar_all_ab() -> RegularGrammar:
    start = Nonterminal("S")
    return RegularGrammar(
        frozenset({start}),
        frozenset({"a", "b"}),
        start,
        frozenset(
            {
                (start, ("a", start)),
                (start, ("b", start)),
                (start, ()),
            }
        ),
    )


@pytest.fixture(
    params=(
        lambda: ExtendedDFA.from_nfa(
            ExtendedNFA.from_regex("a*", input_symbols={"a", "b"})
        ),
        lambda: ExtendedDFA.empty_language(frozenset({"a", "b"})),
        lambda: ExtendedNFA.from_regex("", input_symbols={"a", "b"}),
        lambda: ExtendedNFA(
            states=frozenset({"start", "final"}),
            input_symbols=frozenset({"a"}),
            transitions={"start": {"": {"final"}}, "final": {"a": {"final"}}},
            initial_state="start",
            final_states=frozenset({"final"}),
        ),
        lambda: ExtendedNFA(
            states=frozenset({"start", "final", "away"}),
            input_symbols=frozenset({"a", "b"}),
            transitions={
                "start": {"a": {"final"}},
                "final": {},
                "away": {"b": {"away"}},
            },
            initial_state="start",
            final_states=frozenset({"final"}),
        ),
        lambda: ExtendedDFA.universal_language(frozenset({"a", "b"})),
    ),
    ids=("dfa-star", "empty", "epsilon", "epsilon-edges", "inaccessible", "universal"),
)
def source_automaton(request: pytest.FixtureRequest) -> ExtendedDFA | ExtendedNFA:
    return request.param()


@pytest.fixture(
    params=(
        _grammar_star_a,
        _grammar_one_a,
        _grammar_epsilon,
        _grammar_empty,
        _grammar_ab,
        _grammar_ambiguous_ab,
        _grammar_all_ab,
    ),
    ids=(
        "star",
        "one-terminal",
        "epsilon",
        "empty",
        "concatenation",
        "ambiguous",
        "universal",
    ),
)
def regular_grammar(request: pytest.FixtureRequest) -> RegularGrammar:
    return request.param()


@pytest.fixture(
    params=(
        (_grammar_star_a, "aa", 1),
        (_grammar_one_a, "a", 1),
        (_grammar_epsilon, "", 1),
        (_grammar_empty, "", 0),
        (_grammar_ab, "ab", 1),
        (_grammar_ambiguous_ab, "ab", 2),
        (_grammar_all_ab, "aba", 1),
    ),
    ids=(
        "loop",
        "terminal",
        "epsilon",
        "no-rule",
        "chain",
        "two-derivations",
        "branching",
    ),
)
def derivation_case(
    request: pytest.FixtureRequest,
) -> tuple[RegularGrammar, str, int]:
    grammar_factory, word, expected_count = request.param
    return grammar_factory(), word, expected_count


@pytest.fixture(
    params=(
        lambda: ExtendedDFA.from_nfa(
            ExtendedNFA.from_regex("a*", input_symbols={"a", "b"})
        ),
        lambda: ExtendedDFA.empty_language(frozenset({"a", "b"})),
        lambda: ExtendedNFA.from_regex("a|b", input_symbols={"a", "b"}),
        lambda: ExtendedNFA.from_regex("(a|b)*", input_symbols={"a", "b"}),
        lambda: ExtendedDFA(
            states=frozenset({"start", "final", "unreachable"}),
            input_symbols=frozenset({"a", "b"}),
            transitions={
                "start": {"a": "final"},
                "final": {"a": "final"},
                "unreachable": {"b": "unreachable"},
            },
            initial_state="start",
            final_states=frozenset({"final"}),
            allow_partial=True,
        ),
        lambda: ExtendedDFA.universal_language(frozenset()),
    ),
    ids=("star", "empty", "union", "epsilon-nfa", "unreachable", "empty-alphabet"),
)
def residual_source(request: pytest.FixtureRequest) -> ExtendedDFA | ExtendedNFA:
    return request.param()


def _tree_yield(tree: DerivationTree) -> str:
    parts: list[str] = []
    for child in tree.children:
        if isinstance(child, str):
            parts.append(child)
        else:
            parts.append(_tree_yield(child))
    return "".join(parts)


def _assert_valid_tree(grammar: RegularGrammar, tree: DerivationTree) -> None:
    assert (tree.nonterminal, tree.production) in grammar.productions
    assert len(tree.children) == len(tree.production)
    for symbol, child in zip(tree.production, tree.children):
        if isinstance(symbol, str):
            assert child == symbol
        else:
            assert isinstance(child, DerivationTree)
            assert child.nonterminal == symbol
            _assert_valid_tree(grammar, child)


def test_automaton_to_regular_grammar_preserves_language(
    source_automaton: ExtendedDFA | ExtendedNFA,
) -> None:
    before = _automaton_snapshot(source_automaton)
    grammar = source_automaton.to_regular_grammar()

    assert grammar.start_symbol in grammar.nonterminals
    for word in _words(source_automaton.input_symbols):
        assert bool(grammar.derivation_trees(word)) is source_automaton.accepts(word)
    assert _automaton_snapshot(source_automaton) == before


def test_grammar_to_nfa_preserves_language(
    regular_grammar: RegularGrammar,
) -> None:
    before = (
        regular_grammar.nonterminals,
        regular_grammar.terminals,
        regular_grammar.start_symbol,
        regular_grammar.productions,
    )
    automaton = ExtendedNFA.from_regular_grammar(regular_grammar)

    assert automaton.input_symbols == regular_grammar.terminals
    for word in _words(regular_grammar.terminals):
        assert automaton.accepts(word) is bool(
            regular_grammar.derivation_trees(word)
        )
    assert before == (
        regular_grammar.nonterminals,
        regular_grammar.terminals,
        regular_grammar.start_symbol,
        regular_grammar.productions,
    )


def test_derivation_trees_are_complete_and_valid(
    derivation_case: tuple[RegularGrammar, str, int],
) -> None:
    grammar, word, expected_count = derivation_case
    before = (
        grammar.nonterminals,
        grammar.terminals,
        grammar.start_symbol,
        grammar.productions,
    )
    trees = grammar.derivation_trees(word)

    assert len(trees) == expected_count
    assert all(_tree_yield(tree) == word for tree in trees)
    for tree in trees:
        _assert_valid_tree(grammar, tree)
    assert before == (
        grammar.nonterminals,
        grammar.terminals,
        grammar.start_symbol,
        grammar.productions,
    )


def test_derivation_trees_reject_non_string_input() -> None:
    with pytest.raises(TypeError, match="word must be a string"):
        _grammar_star_a().derivation_trees(None)  # type: ignore[arg-type]


def test_residual_automaton_is_minimal_and_preserves_language(
    residual_source: ExtendedDFA | ExtendedNFA,
) -> None:
    before = _automaton_snapshot(residual_source)
    result = residual_source.residual_automaton()

    assert isinstance(result, ExtendedDFA)
    assert result is not residual_source
    assert result.is_complete()
    assert result.is_minimal()
    for word in _words(residual_source.input_symbols):
        assert result.accepts(word) is residual_source.accepts(word)
    assert _automaton_snapshot(residual_source) == before


def test_regular_grammar_rejects_non_regular_productions() -> None:
    start = Nonterminal("S")
    middle = Nonterminal("A")
    with pytest.raises(ValueError, match="rules must have"):
        RegularGrammar(
            frozenset({start, middle}),
            frozenset({"a"}),
            start,
            frozenset({(start, (middle,))}),
        )


def test_regular_grammar_rejects_non_character_terminals() -> None:
    start = Nonterminal("S")
    with pytest.raises(ValueError, match="single characters"):
        RegularGrammar(
            frozenset({start}),
            frozenset({"ab"}),
            start,
            frozenset(),
        )


def test_from_regular_grammar_rejects_unknown_types() -> None:
    with pytest.raises(TypeError, match="grammar must be a RegularGrammar"):
        ExtendedNFA.from_regular_grammar(object())  # type: ignore[arg-type]
