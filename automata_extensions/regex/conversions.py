"""Conversions between regular expressions and finite automata."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Iterator
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from automata.fa.dfa import DFA
from automata.fa.gnfa import GNFA
from automata.fa.nfa import NFA
from automata.regex.parser import (
    DIGIT_CHARS,
    NON_DIGIT_CHARS,
    NON_WHITESPACE_CHARS,
    NON_WORD_CHARS,
    WHITESPACE_CHARS,
    WORD_CHARS,
    _handle_escape_sequences,
    process_char_class,
)
from automata_extensions.fa.dfa import ExtendedDFA
from automata_extensions.fa.gnfa import ExtendedGNFA
from automata_extensions.fa.nfa import ExtendedNFA


@dataclass(frozen=True)
class _Expression:
    """Immutable regular-expression syntax tree node."""

    kind: str
    children: tuple[_Expression, ...] = ()
    symbol: str | None = None


_EMPTY = _Expression("empty")
_EPSILON = _Expression("epsilon")


def _literal(symbol: str) -> _Expression:
    """Create a literal node."""
    return _Expression("literal", symbol=symbol)


def _ordered(expressions: Iterable[_Expression]) -> tuple[_Expression, ...]:
    """Return unique expressions in a stable order."""
    return tuple(sorted(set(expressions), key=repr))


def _union(*expressions: _Expression) -> _Expression:
    """Build a simplified regular-language union."""
    alternatives: list[_Expression] = []
    for expression in expressions:
        if expression.kind == "empty":
            continue
        if expression.kind == "union":
            alternatives.extend(expression.children)
        else:
            alternatives.append(expression)
    ordered = _ordered(alternatives)
    if not ordered:
        return _EMPTY
    if len(ordered) == 1:
        return ordered[0]
    return _Expression("union", children=ordered)


def _intersection(*expressions: _Expression) -> _Expression:
    """Build a simplified regular-language intersection."""
    operands: list[_Expression] = []
    for expression in expressions:
        if expression.kind == "empty":
            return _EMPTY
        if expression.kind == "intersection":
            operands.extend(expression.children)
        else:
            operands.append(expression)
    ordered = _ordered(operands)
    if len(ordered) == 1:
        return ordered[0]
    return _Expression("intersection", children=ordered)


def _shuffle(*expressions: _Expression) -> _Expression:
    """Build a simplified shuffle product."""
    operands: list[_Expression] = []
    for expression in expressions:
        if expression.kind == "empty":
            return _EMPTY
        if expression.kind == "epsilon":
            continue
        if expression.kind == "shuffle":
            operands.extend(expression.children)
        else:
            operands.append(expression)
    if not operands:
        return _EPSILON
    if len(operands) == 1:
        return operands[0]
    return _Expression("shuffle", children=tuple(sorted(operands, key=repr)))


def _concatenate(*expressions: _Expression) -> _Expression:
    """Build a simplified regular-language concatenation."""
    factors: list[_Expression] = []
    for expression in expressions:
        if expression.kind == "empty":
            return _EMPTY
        if expression.kind == "epsilon":
            continue
        if expression.kind == "concatenate":
            factors.extend(expression.children)
        else:
            factors.append(expression)
    if not factors:
        return _EPSILON
    if len(factors) == 1:
        return factors[0]
    return _Expression("concatenate", children=tuple(factors))


def _star(expression: _Expression) -> _Expression:
    """Build a simplified Kleene star."""
    if expression.kind in {"empty", "epsilon"}:
        return _EPSILON
    if expression.kind == "star":
        return expression
    return _Expression("star", children=(expression,))


def _nullable(expression: _Expression) -> bool:
    """Return whether the expression accepts the empty word."""
    if expression.kind == "epsilon" or expression.kind == "star":
        return True
    if expression.kind in {"empty", "literal"}:
        return False
    if expression.kind == "union":
        return any(_nullable(child) for child in expression.children)
    if expression.kind == "intersection":
        return all(_nullable(child) for child in expression.children)
    if expression.kind == "shuffle":
        return all(_nullable(child) for child in expression.children)
    if expression.kind == "concatenate":
        return all(_nullable(child) for child in expression.children)
    raise ValueError(f"unknown regular-expression node: {expression.kind}")


def _derivative(expression: _Expression, symbol: str) -> _Expression:
    """Compute one Brzozowski derivative."""
    if expression.kind in {"empty", "epsilon"}:
        return _EMPTY
    if expression.kind == "literal":
        return _EPSILON if expression.symbol == symbol else _EMPTY
    if expression.kind == "union":
        return _union(
            *(_derivative(child, symbol) for child in expression.children)
        )
    if expression.kind == "intersection":
        return _intersection(
            *(_derivative(child, symbol) for child in expression.children)
        )
    if expression.kind == "shuffle":
        terms: list[_Expression] = []
        for index, child in enumerate(expression.children):
            terms.append(
                _shuffle(
                    _derivative(child, symbol),
                    *(
                        other
                        for other_index, other in enumerate(expression.children)
                        if other_index != index
                    ),
                )
            )
        return _union(*terms)
    if expression.kind == "concatenate":
        terms = []
        for index, child in enumerate(expression.children):
            terms.append(
                _concatenate(
                    _derivative(child, symbol),
                    *expression.children[index + 1 :],
                )
            )
            if not _nullable(child):
                break
        return _union(*terms)
    if expression.kind == "star":
        child = expression.children[0]
        return _concatenate(_derivative(child, symbol), expression)
    raise ValueError(f"unknown regular-expression node: {expression.kind}")


def _escape_literal(symbol: str) -> str:
    """Escape one input symbol for automata-lib's regex parser."""
    escape_sequences = {
        "\a": r"\a",
        "\b": r"\b",
        "\f": r"\f",
        "\n": r"\n",
        "\r": r"\r",
        "\t": r"\t",
        "\v": r"\v",
        "\\": r"\\",
    }
    if symbol in escape_sequences:
        return escape_sequences[symbol]
    if symbol in "*|()&+?.^{}[]":
        return f"\\{symbol}"
    return symbol


def _private_use_symbols() -> Iterator[str]:
    """Yield regex-safe symbols from Unicode private-use ranges."""
    for start, stop in ((0xE000, 0xF900), (0xF0000, 0xFFFFE), (0x100000, 0x10FFFE)):
        for codepoint in range(start, stop):
            yield chr(codepoint)


def _render(expression: _Expression, parent_precedence: int = 0) -> str:
    """Render a simplified expression in automata-lib syntax."""
    precedence = {
        "union": 1,
        "intersection": 1,
        "shuffle": 1,
        "concatenate": 2,
        "star": 3,
        "literal": 4,
        "epsilon": 4,
        "empty": 4,
    }
    kind = expression.kind
    if kind == "empty":
        raise ValueError("the empty language has no automata-lib regex literal")
    if kind == "epsilon":
        rendered = ""
    elif kind == "literal":
        if expression.symbol is None:
            raise ValueError("literal expression is missing its symbol")
        rendered = _escape_literal(expression.symbol)
    elif kind in {"union", "intersection", "shuffle"}:
        operator = {"union": "|", "intersection": "&", "shuffle": "^"}[kind]
        rendered_parts = [
            "()"
            if child.kind == "epsilon"
            else _render(child, precedence[kind])
            for child in expression.children
        ]
        rendered = operator.join(rendered_parts)
    elif kind == "concatenate":
        rendered = "".join(
            _render(child, precedence[kind]) for child in expression.children
        )
    elif kind == "star":
        rendered = f"{_render(expression.children[0], precedence[kind])}*"
    else:
        raise ValueError(f"unknown regular-expression node: {kind}")

    if precedence[kind] < parent_precedence:
        return f"({rendered})"
    return rendered


class _DerivativeParser:
    """Parse automata-lib regular expressions into a derivative AST."""

    def __init__(self, regex: str, input_symbols: frozenset[str]) -> None:
        self.regex = regex
        self.input_symbols = input_symbols
        self.position = 0

    def parse(self) -> _Expression:
        """Parse the expression and reject unsupported quantifier syntax."""
        expression = self._parse_infix()
        if self.position != len(self.regex):
            raise ValueError(
                "Brzozowski derivatives do not support this regex syntax "
                f"at offset {self.position}"
            )
        return expression

    def _parse_infix(self) -> _Expression:
        expression = self._parse_concatenation()
        while self.position < len(self.regex):
            operator = self.regex[self.position]
            if operator not in "|&^":
                break
            self.position += 1
            right = self._parse_concatenation()
            if operator == "|":
                expression = _union(expression, right)
            elif operator == "&":
                expression = _intersection(expression, right)
            else:
                expression = _shuffle(expression, right)
        return expression

    def _parse_concatenation(self) -> _Expression:
        factors: list[_Expression] = []
        while self.position < len(self.regex):
            if self.regex[self.position] in ")|&^":
                break
            factors.append(self._parse_repetition())
        return _concatenate(*factors)

    def _parse_repetition(self) -> _Expression:
        expression = self._parse_atom()
        while self.position < len(self.regex):
            operator = self.regex[self.position]
            if operator == "*":
                expression = _star(expression)
            elif operator == "+":
                expression = _concatenate(expression, _star(expression))
            elif operator == "?":
                expression = _union(_EPSILON, expression)
            else:
                break
            self.position += 1
        return expression

    def _parse_atom(self) -> _Expression:
        if self.position >= len(self.regex):
            raise ValueError("expected a regex atom")

        character = self.regex[self.position]
        self.position += 1

        if character == "(":
            if self.position < len(self.regex) and self.regex[self.position] == ")":
                self.position += 1
                return _EPSILON
            expression = self._parse_infix()
            if self.position >= len(self.regex) or self.regex[self.position] != ")":
                raise ValueError("unclosed parenthesis in regex")
            self.position += 1
            return expression
        if character == ".":
            return _union(*(_literal(symbol) for symbol in self.input_symbols))
        if character == "[":
            return self._parse_character_class()
        if character == "\\":
            return self._parse_escape()
        if character in "{}":
            raise ValueError(
                "bounded repetition syntax is not supported by "
                "Brzozowski derivatives"
            )
        if character in ")*+?]":
            raise ValueError(f"unexpected regex operator {character!r}")
        return self._checked_literal(character)

    def _parse_character_class(self) -> _Expression:
        start = self.position - 1
        escaped = False
        while self.position < len(self.regex):
            character = self.regex[self.position]
            self.position += 1
            if character == "]" and not escaped:
                class_expression = self.regex[start : self.position]
                negated, members = process_char_class(class_expression)
                symbols = (
                    self.input_symbols - members
                    if negated
                    else self.input_symbols & members
                )
                return _union(*(_literal(symbol) for symbol in symbols))
            if character == "\\" and not escaped:
                escaped = True
            else:
                escaped = False
        raise ValueError("unclosed character class in regex")

    def _parse_escape(self) -> _Expression:
        if self.position >= len(self.regex):
            raise ValueError("regex cannot end with an escape character")
        character = self.regex[self.position]
        self.position += 1
        shorthand = {
            "s": WHITESPACE_CHARS,
            "S": NON_WHITESPACE_CHARS,
            "d": DIGIT_CHARS,
            "D": NON_DIGIT_CHARS,
            "w": WORD_CHARS,
            "W": NON_WORD_CHARS,
        }
        if character in shorthand:
            members = self.input_symbols & shorthand[character]
            return _union(*(_literal(symbol) for symbol in members))
        return self._checked_literal(_handle_escape_sequences(character))

    def _checked_literal(self, symbol: str) -> _Expression:
        if symbol not in self.input_symbols:
            raise ValueError(
                f"literal {symbol!r} is not in the regular-expression alphabet"
            )
        return _literal(symbol)


def regex_to_nfa(
    regex: str, *, input_symbols: AbstractSet[str] | None = None
) -> ExtendedNFA:
    """Convert a regular expression to an NFA using Thompson construction.

    Parameters
    ----------
    regex : str
        Regular expression in automata-lib syntax.
    input_symbols : Set of str, optional
        Alphabet for the expression. If omitted, symbols are inferred.

    Returns
    -------
    ExtendedNFA
        An NFA accepting the expression's language.

    Complexity
    ----------
    O(V + E) for the Thompson NFA, excluding parsing overhead.

    References
    ----------
    Thompson, Programming Techniques: Regular expression search algorithm,
    1968.

    Examples
    --------
    >>> regex_to_nfa("a*", input_symbols={"a"}).accepts("aaa")
    True
    """
    return ExtendedNFA.from_regex(regex, input_symbols=input_symbols)


def nfa_to_dfa(automaton: NFA) -> ExtendedDFA:
    """Convert an NFA to a DFA by epsilon-aware subset construction.

    Parameters
    ----------
    automaton : NFA
        NFA whose language is to be preserved.

    Returns
    -------
    ExtendedDFA
        A DFA accepting the same language.

    Raises
    ------
    TypeError
        If ``automaton`` is not an NFA.

    Complexity
    ----------
    O(2**V * |Sigma| * V) time and O(2**V) space in the worst case.

    References
    ----------
    Hopcroft, Motwani, and Ullman, Introduction to Automata Theory,
    Languages, and Computation, section 2.5.

    Examples
    --------
    >>> nfa_to_dfa(regex_to_nfa("ab", input_symbols={"a", "b"})).accepts("ab")
    True
    """
    if not isinstance(automaton, NFA):
        raise TypeError("automaton must be an NFA")
    return ExtendedDFA.from_nfa(automaton)


def dfa_to_regex_by_state_elimination(automaton: DFA) -> str | None:
    """Convert a DFA to a regex by normalizing it to a GNFA and eliminating states.

    Parameters
    ----------
    automaton : DFA
        DFA whose language is to be converted.

    Returns
    -------
    str or None
        An equivalent regex, or None for the empty language.

    Raises
    ------
    TypeError
        If ``automaton`` is not a DFA.

    Complexity
    ----------
    O(V**3) state-elimination updates; regex size may grow exponentially.

    References
    ----------
    Kleene, Representation of events in nerve nets and finite automata,
    1956.

    Examples
    --------
    >>> machine = nfa_to_dfa(regex_to_nfa("a", input_symbols={"a"}))
    >>> dfa_to_regex_by_state_elimination(machine) is not None
    True
    """
    if not isinstance(automaton, DFA):
        raise TypeError("automaton must be a DFA")
    unused_symbols = _private_use_symbols()
    original_symbols = frozenset(automaton.input_symbols)
    encoded_symbols: dict[str, str] = {}
    for symbol in sorted(original_symbols):
        safe_symbol = next(
            (
                candidate
                for candidate in unused_symbols
                if candidate not in original_symbols
            ),
            None,
        )
        if safe_symbol is None:
            raise ValueError("could not find temporary symbols for GNFA conversion")
        encoded_symbols[symbol] = safe_symbol

    encoded_dfa = ExtendedDFA(
        states=automaton.states,
        input_symbols=frozenset(encoded_symbols.values()),
        transitions={
            state: {
                encoded_symbols[symbol]: target
                for symbol, target in paths.items()
            }
            for state, paths in automaton.transitions.items()
        },
        initial_state=automaton.initial_state,
        final_states=automaton.final_states,
        allow_partial=automaton.allow_partial,
    )
    expression = GNFA.to_regex(ExtendedGNFA.from_dfa(encoded_dfa))
    if expression is None:
        return None
    for original, safe in encoded_symbols.items():
        expression = expression.replace(safe, _escape_literal(original))
    return expression


def dfa_to_regex_by_arden(automaton: DFA) -> str | None:
    """Solve the DFA's regular-language equations using Arden's lemma.

    Each state contributes an equation ``R_q = sum(a R_p) + epsilon`` for
    final states. Variables are eliminated until the initial state's equation
    can be solved in the form ``X = A X + B``.

    Parameters
    ----------
    automaton : DFA
        DFA whose language is to be converted.

    Returns
    -------
    str or None
        An equivalent regex, or None for the empty language.

    Raises
    ------
    TypeError
        If ``automaton`` is not a DFA.

    Complexity
    ----------
    O(V**3) symbolic equation updates; regex size may grow exponentially.

    References
    ----------
    Arden, Delayed-logic and finite-state machines, 1961.

    Examples
    --------
    >>> machine = nfa_to_dfa(regex_to_nfa("a", input_symbols={"a"}))
    >>> dfa_to_regex_by_arden(machine) is not None
    True
    """
    if not isinstance(automaton, DFA):
        raise TypeError("automaton must be a DFA")

    states = tuple(sorted(automaton.states, key=repr))
    equations = {
        source: {target: _EMPTY for target in states} for source in states
    }
    constants = {
        state: _EPSILON if state in automaton.final_states else _EMPTY
        for state in states
    }
    for source, paths in automaton.transitions.items():
        for symbol, target in paths.items():
            equations[source][target] = _union(
                equations[source][target], _literal(symbol)
            )

    remaining = set(states)
    for eliminated in states:
        if eliminated == automaton.initial_state:
            continue
        loop_closure = _star(equations[eliminated][eliminated])
        for source in remaining - {eliminated}:
            incoming = equations[source][eliminated]
            if incoming.kind == "empty":
                continue
            constants[source] = _union(
                constants[source],
                _concatenate(incoming, loop_closure, constants[eliminated]),
            )
            for target in remaining - {eliminated}:
                equations[source][target] = _union(
                    equations[source][target],
                    _concatenate(
                        incoming,
                        loop_closure,
                        equations[eliminated][target],
                    ),
                )

        remaining.remove(eliminated)
        equations.pop(eliminated)
        constants.pop(eliminated)
        for source in remaining:
            equations[source].pop(eliminated)

    initial = automaton.initial_state
    solution = _concatenate(
        _star(equations[initial][initial]),
        constants[initial],
    )
    if solution.kind == "empty":
        return None
    return _render(solution)


def _parse_derivative_expression(
    regex: str, input_symbols: AbstractSet[str] | None
) -> tuple[_Expression, frozenset[str]]:
    """Validate an expression and parse its supported derivative syntax."""
    validated_nfa = ExtendedNFA.from_regex(regex, input_symbols=input_symbols)
    alphabet = frozenset(validated_nfa.input_symbols)
    if any(len(symbol) != 1 for symbol in alphabet):
        raise ValueError("Brzozowski derivatives require single-character symbols")
    return _DerivativeParser(regex, alphabet).parse(), alphabet


def regex_to_dfa_by_derivatives(
    regex: str, *, input_symbols: AbstractSet[str] | None = None
) -> ExtendedDFA:
    """Build a complete DFA from Brzozowski derivatives of a regex.

    Supports automata-lib literals, escaped literals, character classes,
    wildcards, union, intersection, shuffle, concatenation, ``*``, ``+``,
    ``?``, and grouping. Bounded repetition syntax is rejected explicitly.

    Parameters
    ----------
    regex : str
        Regular expression in the supported syntax.
    input_symbols : Set of str, optional
        Alphabet for wildcard and negated-class expansion. If omitted,
        automata-lib infers it from the expression.

    Returns
    -------
    ExtendedDFA
        A complete DFA whose states are canonical residual expressions.

    Raises
    ------
    ValueError
        If the expression is invalid, uses unsupported syntax, or includes a
        symbol outside the explicitly supplied alphabet.

    Complexity
    ----------
    Exponential in the worst case in the number of distinct derivatives.

    References
    ----------
    Brzozowski, Derivatives of regular expressions, 1964.

    Examples
    --------
    >>> regex_to_dfa_by_derivatives("(a|b)*", input_symbols={"a", "b"}).accepts("abba")
    True
    """
    expression, alphabet = _parse_derivative_expression(regex, input_symbols)
    states = {expression}
    transitions: dict[_Expression, dict[str, _Expression]] = {}
    pending = deque([expression])
    symbols = tuple(sorted(alphabet))

    while pending:
        current = pending.popleft()
        paths: dict[str, _Expression] = {}
        for symbol in symbols:
            target = _derivative(current, symbol)
            paths[symbol] = target
            if target not in states:
                states.add(target)
                pending.append(target)
        transitions[current] = paths

    final_states = frozenset(state for state in states if _nullable(state))
    return ExtendedDFA(
        states=frozenset(states),
        input_symbols=alphabet,
        transitions=transitions,
        initial_state=expression,
        final_states=final_states,
    )
