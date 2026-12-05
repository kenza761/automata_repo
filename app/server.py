"""FastAPI backend for the visual finite-automaton editor."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.editor_format import automaton_to_editor, editor_to_automaton
from app.services import (
    OPERATION_CATALOG,
    OperationSpec,
    compare_automata,
    execute_operation,
    render_svg,
    simulate_word,
)
from automata_extensions import (
    DerivationTree,
    ExtendedDFA,
    ExtendedFA,
    ExtendedNFA,
    Nonterminal,
    RegularGrammar,
)

app = FastAPI(title="Automata visual editor API")
app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).parent / "static", html=True),
    name="static",
)


@app.get("/", include_in_schema=False)
def editor_page() -> FileResponse:
    """Serve the visual editor shell."""
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.exception_handler(RequestValidationError)
async def request_validation_error(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": "Le corps de la requête JSON est invalide."},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(
    _request: Request, error: StarletteHTTPException
) -> JSONResponse:
    detail = error.detail if isinstance(error.detail, str) else "Requête invalide."
    return JSONResponse(
        status_code=error.status_code,
        content={"error": detail},
        headers=error.headers,
    )


@app.exception_handler(Exception)
async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"error": "Une erreur interne est survenue."},
    )


def _automaton(data: Any, field: str = "automaton") -> ExtendedFA:
    if not isinstance(data, Mapping):
        raise TypeError(f"Le champ « {field} » doit contenir un automate.")
    return editor_to_automaton(data)


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset, tuple, list)):
        return [_jsonable(item) for item in sorted(value, key=repr)] if isinstance(
            value, (set, frozenset)
        ) else [_jsonable(item) for item in value]
    return str(value)


def _operation_value(value: Any) -> Any:
    if isinstance(value, DerivationTree):
        return {
            "label": value.nonterminal.name,
            "children": [
                {"label": child, "terminal": True}
                if isinstance(child, str)
                else _operation_value(child)
                for child in value.children
            ],
        }
    if isinstance(value, RegularGrammar):
        return None
    if isinstance(value, (set, frozenset)):
        return [_operation_value(item) for item in sorted(value, key=repr)]
    if isinstance(value, (tuple, list)):
        return [_operation_value(item) for item in value]
    return _jsonable(value)


def _highlighted_states(value: Any, states: frozenset[str]) -> list[str]:
    if isinstance(value, str):
        return [value] if value in states else []
    if isinstance(value, (set, frozenset, tuple, list)):
        return sorted(
            {
                state
                for item in value
                for state in _highlighted_states(item, states)
            }
        )
    return []


def _warnings(automaton: ExtendedFA) -> list[str]:
    if isinstance(automaton, ExtendedDFA) and not automaton.is_complete():
        return ["Le DFA est incomplet : certaines transitions sont absentes."]
    return []


def _validated_operation(key: Any) -> OperationSpec:
    if not isinstance(key, str):
        raise TypeError("Le champ « operation » doit être une chaîne.")
    for spec in OPERATION_CATALOG:
        if spec.key == key:
            return spec
    raise ValueError(f"Opération non autorisée ou non validée : {key}.")


def _parse_grammar(source: Any) -> RegularGrammar:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("La grammaire doit être une chaîne non vide.")

    rules: dict[str, list[str]] = defaultdict(list)
    for line_number, line in enumerate(source.splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split("->")
        if len(parts) != 2 or not parts[0].strip():
            raise ValueError(f"Règle de grammaire invalide à la ligne {line_number}.")
        left, right = parts[0].strip(), parts[1]
        rules[left].extend(alternative.strip() for alternative in right.split("|"))
    if not rules:
        raise ValueError("La grammaire ne contient aucune règle.")

    nonterminals = {name: Nonterminal(name) for name in rules}
    productions: set[tuple[Nonterminal, tuple[str | Nonterminal, ...]]] = set()
    terminals: set[str] = set()
    for left, alternatives in rules.items():
        for alternative in alternatives:
            if alternative in {"", "ε", "epsilon"}:
                productions.add((nonterminals[left], ()))
                continue
            compact = "".join(alternative.split())
            if compact in nonterminals:
                raise ValueError(
                    "Les règles doivent être de la forme A -> aB, A -> a ou A -> ε."
                )
            suffix = next(
                (
                    name
                    for name in sorted(nonterminals, key=len, reverse=True)
                    if compact.endswith(name) and len(compact) > len(name)
                ),
                None,
            )
            if suffix is not None:
                terminal = compact[: -len(suffix)]
                if len(terminal) != 1:
                    raise ValueError("Les terminaux doivent être des caractères uniques.")
                terminals.add(terminal)
                production: tuple[str | Nonterminal, ...] = (
                    terminal,
                    nonterminals[suffix],
                )
            elif len(compact) == 1:
                terminals.add(compact)
                production = (compact,)
            else:
                raise ValueError(
                    f"Production non régulière ou ambiguë : {left} -> {alternative}."
                )
            productions.add((nonterminals[left], production))

    try:
        return RegularGrammar(
            nonterminals=frozenset(nonterminals.values()),
            terminals=frozenset(terminals),
            start_symbol=nonterminals[next(iter(rules))],
            productions=frozenset(productions),
        )
    except (TypeError, ValueError) as error:
        raise ValueError(f"Grammaire invalide : {error}") from error


def _format_grammar(grammar: RegularGrammar) -> str:
    grouped: dict[Nonterminal, set[str]] = {
        nonterminal: set() for nonterminal in grammar.nonterminals
    }
    for left, right in grammar.productions:
        if not right:
            formatted = "ε"
        elif len(right) == 1:
            formatted = str(right[0])
        else:
            formatted = f"{right[0]}{right[1].name}"
        grouped[left].add(formatted)
    return "\n".join(
        f"{left.name} -> {' | '.join(sorted(grouped[left]))}"
        for left in sorted(grouped, key=lambda item: item.name)
        if grouped[left]
    ) or "Aucune production (langage vide)."


@app.get("/api/catalog")
def catalog() -> dict[str, list[dict[str, Any]]]:
    """Return all operations explicitly approved in the service catalogue."""
    families: dict[str, list[dict[str, Any]]] = {}
    for spec in OPERATION_CATALOG:
        families.setdefault(spec.family, []).append(
            {
                "key": spec.key,
                "label": spec.label,
                "explanation": spec.explanation,
                "argument_type": spec.argument,
                "automaton_types": [
                    automaton_type.__name__.removeprefix("Extended")
                    for automaton_type in spec.automaton_types
                ],
            }
        )
    return {"families": [{"name": name, "operations": ops} for name, ops in families.items()]}


@app.post("/api/validate")
def validate(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate an editor document and report applicable warnings."""
    try:
        automaton = _automaton(payload.get("automaton"))
    except (TypeError, ValueError) as error:
        return {"status": "invalid", "errors": [str(error)], "warnings": []}
    return {"status": "ok", "errors": [], "warnings": _warnings(automaton)}


@app.post("/api/execute")
def execute(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute a catalogued operation and include any resulting automaton."""
    try:
        automaton = _automaton(payload.get("automaton"))
        spec = _validated_operation(payload.get("operation"))
        other_data = payload.get("other")
        other = _automaton(other_data, "other") if other_data is not None else None
        parameters = payload.get("parameters", {})
        if not isinstance(parameters, dict):
            raise TypeError("Le champ « parameters » doit être un objet.")
        if spec.key == "from_regular_grammar":
            parameters = dict(parameters)
            parameters["grammar"] = _parse_grammar(parameters.get("grammar"))
        result = execute_operation(
            automaton,
            spec.key,
            parameters=parameters,
            other=other,
        )
        editor_result = (
            automaton_to_editor(result.automaton)
            if result.automaton is not None
            else None
        )
        highlightable = {
            "accessible_states",
            "coaccessible_states",
            "useful_states",
            "reachable_states_from",
            "predecessor_states",
            "strongly_connected_components",
            "epsilon_closure",
            "distinguishable_pairs",
            "myhill_nerode_classes",
        }
        return {
            "text": result.text,
            "svg": (
                render_svg(result.automaton)
                if result.automaton is not None
                else None
            ),
            "automaton": editor_result,
            "value": (
                None
                if result.automaton is not None
                else _operation_value(result.value)
            ),
            "highlighted_states": (
                _highlighted_states(result.value, automaton.states)
                if spec.key in highlightable
                else []
            ),
        }
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/simulate")
def simulate(payload: dict[str, Any]) -> dict[str, Any]:
    """Return each simulation configuration and the final acceptance result."""
    try:
        automaton = _automaton(payload.get("automaton"))
        word = payload.get("word")
        result = simulate_word(automaton, word)
        return {
            "word": result.word,
            "configurations": _jsonable(result.configurations),
            "accepted": result.accepted,
        }
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/compare")
def compare(payload: dict[str, Any]) -> dict[str, Any]:
    """Compare two editor automata for language equivalence and isomorphism."""
    try:
        first = _automaton(payload.get("automaton"))
        second = _automaton(payload.get("other"), "other")
        result = compare_automata(first, second)
        return {
            "equivalent": result.equivalent,
            "counterexample": result.counterexample,
            "isomorphic": result.isomorphic,
        }
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/render")
def render(payload: dict[str, Any]) -> dict[str, str]:
    """Render an editor automaton as SVG, optionally highlighting states."""
    try:
        automaton = _automaton(payload.get("automaton"))
        highlighted = payload.get("highlighted_states", [])
        if not isinstance(highlighted, list) or not all(
            isinstance(state, str) for state in highlighted
        ):
            raise ValueError("« highlighted_states » doit être une liste d'états.")
        return {
            "svg": render_svg(automaton, frozenset(highlighted)),
        }
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/export")
def export(payload: dict[str, Any]) -> Response:
    """Export an editor automaton as SVG, PNG, TikZ, or editor JSON."""
    try:
        automaton = _automaton(payload.get("automaton"))
        file_format = payload.get("format")
        if not isinstance(file_format, str):
            raise TypeError("Le format d'export doit être une chaîne.")
        if file_format == "svg":
            return Response(render_svg(automaton), media_type="image/svg+xml")
        if file_format == "png":
            return Response(
                automaton.png(),
                media_type="image/png",
                headers={"Content-Disposition": 'attachment; filename="automaton.png"'},
            )
        if file_format == "tikz":
            return Response(automaton.tikz(), media_type="text/plain; charset=utf-8")
        if file_format == "json":
            return JSONResponse(content=automaton_to_editor(automaton))
        raise ValueError("Format non pris en charge : choisissez svg, png, tikz ou json.")
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/grammar")
def grammar(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert text grammar to NFA or a DFA/NFA to regular-grammar text."""
    try:
        if "grammar" in payload:
            result = ExtendedNFA.from_regular_grammar(
                _parse_grammar(payload["grammar"])
            )
            return {"automaton": automaton_to_editor(result)}
        automaton = _automaton(payload.get("automaton"))
        if not isinstance(automaton, (ExtendedDFA, ExtendedNFA)):
            raise TypeError(
                "Une grammaire régulière ne peut être tirée que d'un DFA ou NFA."
            )
        return {"grammar": _format_grammar(automaton.to_regular_grammar())}
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
