"""Testable application services using the public automata_extensions API."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pprint import pformat
from typing import Any

from graphviz.backend.execute import CalledProcessError, ExecutableNotFound

from automata_extensions import (
    AutomatonException,
    DerivationTree,
    ExtendedDFA,
    ExtendedFA,
    ExtendedGNFA,
    ExtendedNFA,
    Nonterminal,
    RegexException,
    RegularGrammar,
    dfa_to_regex_by_arden,
    dfa_to_regex_by_state_elimination,
    nfa_to_dfa,
    regex_to_dfa_by_derivatives,
    regex_to_nfa,
)

_ALL_AUTOMATA = (ExtendedDFA, ExtendedNFA, ExtendedGNFA)
_DFA_NFA = (ExtendedDFA, ExtendedNFA)


@dataclass(frozen=True)
class OperationSpec:
    """Public operation metadata used by the Streamlit interface."""

    family: str
    key: str
    label: str
    explanation: str
    method: str | None = None
    argument: str = "none"
    automaton_types: tuple[type[ExtendedFA], ...] = _ALL_AUTOMATA
    executor: str | None = None


def _spec(
    family: str,
    key: str,
    label: str,
    explanation: str,
    *,
    method: str | None = None,
    argument: str = "none",
    types: tuple[type[ExtendedFA], ...] = _ALL_AUTOMATA,
    executor: str | None = None,
) -> OperationSpec:
    return OperationSpec(
        family,
        key,
        label,
        explanation,
        method,
        argument,
        types,
        executor,
    )


OPERATION_CATALOG: tuple[OperationSpec, ...] = (
    _spec("Analyse", "dfs_iterative", "DFS itératif", "Parcourt les états avec une pile.", method="dfs_iterative", argument="optional_state"),
    _spec("Analyse", "dfs_recursive", "DFS récursif", "Parcourt récursivement les états.", method="dfs_recursive", argument="optional_state"),
    _spec("Analyse", "bfs", "BFS", "Parcourt les états par niveaux.", method="bfs", argument="optional_state"),
    _spec("Analyse", "is_empty", "Langage vide ?", "Vérifie si aucun mot n'est accepté.", method="is_empty"),
    _spec("Analyse", "is_finite", "Langage fini ?", "Détecte un cycle utile consommant un symbole.", method="is_finite"),
    _spec("Structure", "accessible_states", "États accessibles", "Liste les états atteignables depuis l'état initial.", method="accessible_states"),
    _spec("Structure", "is_accessible", "État accessible ?", "Teste l'accessibilité d'un état.", method="is_accessible", argument="state"),
    _spec("Structure", "coaccessible_states", "États coaccessibles", "Liste les états pouvant atteindre un état final.", method="coaccessible_states"),
    _spec("Structure", "is_coaccessible", "État coaccessible ?", "Teste si un état peut atteindre un état final.", method="is_coaccessible", argument="state"),
    _spec("Structure", "useful_states", "États utiles", "Garde les états accessibles et coaccessibles.", method="useful_states"),
    _spec("Structure", "reachable_states_from", "États atteignables depuis", "Explore le graphe depuis un état choisi.", method="reachable_states_from", argument="state"),
    _spec("Structure", "predecessor_states", "Prédécesseurs", "Liste les états ayant un arc entrant vers l'état choisi.", method="predecessor_states", argument="state"),
    _spec("Structure", "induced_subautomaton", "Sous-automate induit", "Restreint les transitions aux états sélectionnés.", method="induced_subautomaton", argument="states"),
    _spec("Structure", "strongly_connected_components", "Composantes fortement connexes", "Calcule les composantes avec Tarjan.", method="strongly_connected_components"),
    _spec("Structure", "has_cycle", "Cycle global ?", "Détecte un cycle dans le graphe.", method="has_cycle"),
    _spec("Structure", "has_cycle_from", "Cycle atteignable ?", "Cherche un cycle atteignable depuis l'état choisi.", method="has_cycle_from", argument="state"),
    _spec("Structure", "trim", "Élaguer", "Retourne un nouvel automate réduit à ses états utiles.", method="trim"),
    _spec("Structure", "is_trim", "Automate élagué ?", "Vérifie l'accessibilité et la coaccessibilité.", method="is_trim"),
    _spec("Structure", "is_complete", "Automate complet ?", "Vérifie les transitions de l'alphabet.", method="is_complete", types=_DFA_NFA),
    _spec("Structure", "complete", "Compléter", "Ajoute les transitions manquantes vers un puits.", method="complete", argument="trap_state", types=_DFA_NFA),
    _spec("Structure", "is_deterministic", "Déterministe ?", "Teste l'absence de choix non déterministes.", method="is_deterministic"),
    _spec("Relations entre deux automates", "cartesian_product", "Produit cartésien", "Construit les paires accessibles avec la prédicat choisi.", method="cartesian_product", argument="product"),
    _spec("Relations entre deux automates", "complement", "Complément", "Complète puis inverse l'acceptation.", method="complement"),
    _spec("Relations entre deux automates", "union", "Union", "Accepte les mots de l'un ou l'autre automate.", method="union", argument="other", types=_DFA_NFA),
    _spec("Relations entre deux automates", "intersection", "Intersection", "Accepte les mots communs aux deux langages.", method="intersection", argument="other", types=_DFA_NFA),
    _spec("Relations entre deux automates", "difference", "Différence", "Accepte les mots du premier langage seulement.", method="difference", argument="other"),
    _spec("Relations entre deux automates", "is_subset", "Inclusion", "Teste si le premier langage est inclus dans le second.", method="is_subset", argument="other"),
    _spec("Relations entre deux automates", "issubset", "Inclusion DFA", "Alias DFA pour le test d'inclusion.", method="issubset", argument="other", types=(ExtendedDFA,)),
    _spec("Relations entre deux automates", "is_equivalent", "Équivalence", "Compare les langages acceptés.", method="is_equivalent", argument="other"),
    _spec("Relations entre deux automates", "is_isomorphic", "Isomorphisme", "Compare les graphes en autorisant le renommage des états.", method="is_isomorphic", argument="other"),
    _spec("Relations entre deux automates", "is_universal", "Langage universel ?", "Vérifie l'acceptation de tous les mots.", method="is_universal"),
    _spec("Relations entre deux automates", "is_prefix_closed", "Préfixe-clos ?", "Teste si tout préfixe d'un mot accepté est accepté.", method="is_prefix_closed"),
    _spec("Relations entre deux automates", "largest_prefix_closed_sublanguage", "Plus grand sous-langage préfixe-clos", "Construit le plus grand sous-langage préfixe-clos.", method="largest_prefix_closed_sublanguage"),
    _spec("Relations entre deux automates", "counterexample", "Contre-exemple", "Retourne un mot distinguant les deux langages.", method="counterexample", argument="other"),
    _spec("Minimisation", "distinguishable_pairs", "Paires distinguables", "Calcule les paires ayant des langages résiduels distincts.", method="distinguishable_pairs", types=(ExtendedDFA,)),
    _spec("Minimisation", "are_states_distinguishable", "États distinguables ?", "Compare les langages résiduels de deux états.", method="are_states_distinguishable", argument="state_pair", types=(ExtendedDFA,)),
    _spec("Minimisation", "myhill_nerode_classes", "Classes de Myhill-Nerode", "Partitionne les états par langage résiduel.", method="myhill_nerode_classes", types=(ExtendedDFA,)),
    _spec("Minimisation", "is_minimal", "DFA minimal ?", "Vérifie l'accessibilité et l'absence d'états équivalents.", method="is_minimal", types=(ExtendedDFA,)),
    _spec("Minimisation", "minimize", "Minimiser", "Construit un DFA minimal équivalent.", method="minimize", types=(ExtendedDFA,)),
    _spec("Minimisation", "brzozowski_minimize", "Minimisation de Brzozowski", "Applique deux renversements et déterminisations.", method="brzozowski_minimize"),
    _spec("Minimisation", "residual_automaton", "Automate résiduel", "Construit le DFA complet minimal des quotients gauches.", method="residual_automaton"),
    _spec("Conversions", "epsilon_closure", "Fermeture epsilon", "Explore les transitions epsilon depuis un état.", method="epsilon_closure", argument="state", types=(ExtendedNFA,)),
    _spec("Conversions", "eliminate_lambda", "Éliminer epsilon", "Retourne un NFA équivalent sans transitions epsilon.", method="eliminate_lambda", types=(ExtendedNFA,)),
    _spec("Conversions", "determinize", "Déterminiser", "Applique la construction par sous-ensembles.", method="determinize", types=(ExtendedNFA,)),
    _spec("Conversions", "reverse", "Renverser", "Construit un automate reconnaissant les mots inversés.", method="reverse"),
    _spec("Conversions", "to_regex", "Automate vers regex", "Convertit l'automate en expression régulière.", method="to_regex"),
    _spec("Conversions", "concatenate", "Concaténer", "Construit la concaténation des langages.", method="concatenate", argument="other", types=(ExtendedNFA,)),
    _spec("Conversions", "kleene_star", "Étoile de Kleene", "Construit zéro ou plusieurs répétitions.", method="kleene_star", types=(ExtendedNFA,)),
    _spec("Conversions", "left_quotient", "Quotient gauche", "Calcule le quotient gauche par un second automate.", method="left_quotient", argument="other", types=(ExtendedNFA,)),
    _spec("Conversions", "right_quotient", "Quotient droit", "Calcule le quotient droit par un second automate.", method="right_quotient", argument="other", types=(ExtendedNFA,)),
    _spec("Regex", "regex_to_nfa", "Regex → NFA (Thompson)", "Construit un NFA par fragments de Thompson.", argument="regex", executor="regex_to_nfa"),
    _spec("Regex", "from_regex", "ExtendedNFA.from_regex", "Construit un NFA étendu depuis une regex.", argument="regex", executor="from_regex"),
    _spec("Regex", "regex_to_dfa_by_derivatives", "Regex → DFA (dérivées)", "Construit un DFA complet par dérivées de Brzozowski.", argument="regex", executor="regex_to_dfa_by_derivatives"),
    _spec("Regex", "nfa_to_dfa", "NFA → DFA", "Déterminise l'automate fourni.", executor="nfa_to_dfa", types=(ExtendedNFA,)),
    _spec("Regex", "dfa_to_regex_by_state_elimination", "DFA → regex (élimination)", "Élimine les états d'un GNFA normalisé.", executor="dfa_to_regex_by_state_elimination", types=(ExtendedDFA,)),
    _spec("Regex", "dfa_to_regex_by_arden", "DFA → regex (Arden)", "Résout les équations d'états avec le lemme d'Arden.", executor="dfa_to_regex_by_arden", types=(ExtendedDFA,)),
    _spec("Grammaires", "to_regular_grammar", "Automate → grammaire", "Produit une grammaire régulière équivalente.", method="to_regular_grammar", types=_DFA_NFA),
    _spec("Grammaires", "from_regular_grammar", "Grammaire → NFA", "Construit un NFA depuis la grammaire importée.", argument="grammar", executor="from_regular_grammar"),
    _spec("Grammaires", "derivation_trees", "Arbres de dérivation", "Énumère les arbres générant le mot choisi.", argument="grammar_word", types=_DFA_NFA, executor="derivation_trees"),
    _spec("Simulation", "accepts", "Accepte le mot ?", "Teste l'acceptation du mot saisi.", method="accepts", argument="word", types=_DFA_NFA),
    _spec("Simulation", "trace", "Trace complète", "Affiche la configuration initiale et chaque étape.", method="trace", argument="word", types=_DFA_NFA),
)

_SPEC_BY_KEY = {spec.key: spec for spec in OPERATION_CATALOG}
_PRODUCT_PREDICATES = {
    "union": lambda left, right: left or right,
    "intersection": lambda left, right: left and right,
    "différence gauche-droite": lambda left, right: left and not right,
    "différence symétrique": lambda left, right: left != right,
}


@dataclass(frozen=True)
class OperationResult:
    """Text and optional automaton produced by a public operation."""

    value: Any
    text: str
    automaton: ExtendedFA | None


@dataclass(frozen=True)
class SimulationResult:
    """Acceptance result and configurations for a word simulation."""

    word: str
    configurations: tuple[Any, ...]
    accepted: bool


@dataclass(frozen=True)
class ComparisonResult:
    """Language-equivalence and shortest-witness result."""

    equivalent: bool
    counterexample: str | None
    isomorphic: bool


def _string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"Le champ « {field} » doit être une liste de chaînes.")
    if len(value) != len(set(value)):
        raise ValueError(f"Le champ « {field} » contient des doublons.")
    return value


def _state_labels(states: Any) -> dict[Any, str]:
    ordered = tuple(
        sorted(states, key=lambda state: (type(state).__qualname__, repr(state)))
    )
    if all(isinstance(state, str) for state in ordered):
        return {state: state for state in ordered}
    return {state: f"q{index}" for index, state in enumerate(ordered)}


def load_automaton_json(source: str) -> ExtendedFA:
    """Parse the documented JSON representation into an extended automaton."""
    try:
        data = json.loads(source)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"JSON invalide ligne {error.lineno}, colonne {error.colno}."
        ) from error
    if not isinstance(data, dict):
        raise TypeError("Le JSON doit contenir un objet automate.")

    kind = data.get("type")
    if not isinstance(kind, str):
        raise TypeError("Le champ « type » doit être une chaîne.")
    if kind not in {"DFA", "NFA", "GNFA"}:
        raise ValueError("Le champ « type » doit valoir DFA, NFA ou GNFA.")
    states = _string_list(data.get("states"), "states")
    symbols = _string_list(data.get("input_symbols"), "input_symbols")
    transitions_data = data.get("transitions")
    if not isinstance(transitions_data, dict):
        raise TypeError("Le champ « transitions » doit être un objet.")
    if not states:
        raise ValueError("L'automate doit déclarer au moins un état.")
    state_set = frozenset(states)
    alphabet = frozenset(symbols)

    try:
        if kind == "GNFA":
            initial = data.get("initial_state")
            final = data.get("final_state")
            transitions: dict[str, dict[str, str | None]] = {}
            for source_state, paths in transitions_data.items():
                if not isinstance(source_state, str) or not isinstance(paths, dict):
                    raise TypeError("Chaque ligne GNFA doit être un objet.")
                transitions[source_state] = {}
                for target, expression in paths.items():
                    if not isinstance(target, str) or (
                        expression is not None and not isinstance(expression, str)
                    ):
                        raise ValueError("Une transition GNFA doit viser un état et une regex.")
                    transitions[source_state][target] = expression
            return ExtendedGNFA(
                states=state_set,
                input_symbols=alphabet,
                transitions=transitions,
                initial_state=initial,
                final_state=final,
            )

        final_states = frozenset(_string_list(data.get("final_states"), "final_states"))
        parsed_transitions: dict[str, dict[str, Any]] = {
            state: {} for state in states
        }
        for source_state, paths in transitions_data.items():
            if source_state not in state_set or not isinstance(paths, dict):
                raise ValueError("Une ligne de transition référence un état invalide.")
            for symbol, destination in paths.items():
                if not isinstance(symbol, str):
                    raise TypeError(
                        "Les étiquettes de transition doivent être des chaînes."
                    )
                if kind == "DFA":
                    if not isinstance(destination, str):
                        raise ValueError("Une transition DFA doit viser un seul état.")
                    parsed_transitions[source_state][symbol] = destination
                else:
                    destinations = _string_list(destination, "destinations")
                    parsed_transitions[source_state][symbol] = frozenset(destinations)

        if kind == "DFA":
            allow_partial = data.get("allow_partial", True)
            if not isinstance(allow_partial, bool):
                raise ValueError("Le champ « allow_partial » doit être booléen.")
            return ExtendedDFA(
                states=state_set,
                input_symbols=alphabet,
                transitions=parsed_transitions,
                initial_state=data.get("initial_state"),
                final_states=final_states,
                allow_partial=allow_partial,
            )
        return ExtendedNFA(
            states=state_set,
            input_symbols=alphabet,
            transitions=parsed_transitions,
            initial_state=data.get("initial_state"),
            final_states=final_states,
        )
    except (AutomatonException, TypeError, KeyError) as error:
        raise ValueError(f"Définition d'automate invalide : {error}") from error


def serialize_automaton(automaton: ExtendedFA) -> str:
    """Serialize a supported automaton as reloadable JSON."""
    labels = _state_labels(automaton.states)
    common = {
        "states": sorted(labels.values()),
        "input_symbols": sorted(automaton.input_symbols),
        "initial_state": labels[automaton.initial_state],
    }

    if isinstance(automaton, ExtendedDFA):
        data: dict[str, Any] = {
            "type": "DFA",
            **common,
            "final_states": sorted(
                labels[state] for state in automaton.final_states
            ),
            "allow_partial": automaton.allow_partial,
            "transitions": {
                labels[source]: {
                    symbol: labels[target]
                    for symbol, target in sorted(paths.items())
                }
                for source, paths in automaton.transitions.items()
            },
        }
    elif isinstance(automaton, ExtendedNFA):
        data = {
            "type": "NFA",
            **common,
            "final_states": sorted(
                labels[state] for state in automaton.final_states
            ),
            "transitions": {
                labels[source]: {
                    symbol: sorted(labels[target] for target in targets)
                    for symbol, targets in sorted(paths.items())
                }
                for source, paths in automaton.transitions.items()
            },
        }
    elif isinstance(automaton, ExtendedGNFA):
        data = {
            "type": "GNFA",
            **common,
            "final_state": labels[automaton.final_state],
            "transitions": {
                labels[source]: {
                    labels[target]: expression
                    for target, expression in sorted(
                        paths.items(), key=lambda item: labels[item[0]]
                    )
                }
                for source, paths in automaton.transitions.items()
            },
        }
    else:
        raise TypeError("Seuls les DFA, NFA et GNFA étendus peuvent être exportés.")
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def parse_regular_grammar_json(source: str) -> RegularGrammar:
    """Parse the app's JSON representation of a regular grammar."""
    try:
        data = json.loads(source)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"JSON de grammaire invalide ligne {error.lineno}, colonne {error.colno}."
        ) from error
    if not isinstance(data, dict):
        raise TypeError("Le JSON de grammaire doit contenir un objet.")
    names = _string_list(data.get("nonterminals"), "nonterminals")
    terminal_values = _string_list(data.get("terminals"), "terminals")
    start_name = data.get("start_symbol")
    if not isinstance(start_name, str):
        raise TypeError("Le symbole initial de la grammaire doit être une chaîne.")
    nonterminals = {name: Nonterminal(name) for name in names}
    if start_name not in nonterminals:
        raise ValueError("Le symbole initial doit figurer dans « nonterminals ».")
    rules_data = data.get("productions")
    if not isinstance(rules_data, list):
        raise TypeError("Le champ « productions » doit être une liste.")

    productions = set()
    for rule in rules_data:
        if (
            not isinstance(rule, dict)
            or not isinstance(rule.get("left"), str)
            or rule["left"] not in nonterminals
            or not isinstance(rule.get("right"), list)
        ):
            raise ValueError("Chaque production doit contenir left et right valides.")
        right = []
        for token in rule["right"]:
            if isinstance(token, str):
                right.append(token)
            elif (
                isinstance(token, dict)
                and set(token) == {"nonterminal"}
                and isinstance(token["nonterminal"], str)
                and token["nonterminal"] in nonterminals
            ):
                right.append(nonterminals[token["nonterminal"]])
            else:
                raise ValueError(
                    "Un symbole non terminal du membre droit doit être "
                    "encodé par {\"nonterminal\": \"A\"}."
                )
        productions.add((nonterminals[rule["left"]], tuple(right)))
    return RegularGrammar(
        nonterminals=frozenset(nonterminals.values()),
        terminals=frozenset(terminal_values),
        start_symbol=nonterminals[start_name],
        productions=frozenset(productions),
    )


def serialize_regular_grammar(grammar: RegularGrammar) -> str:
    """Serialize a regular grammar as the app's JSON format."""
    if not isinstance(grammar, RegularGrammar):
        raise TypeError("grammar must be a RegularGrammar")
    productions = []
    for left, right in sorted(grammar.productions, key=repr):
        encoded_right = [
            {"nonterminal": symbol.name}
            if isinstance(symbol, Nonterminal)
            else symbol
            for symbol in right
        ]
        productions.append({"left": left.name, "right": encoded_right})
    data = {
        "nonterminals": sorted(item.name for item in grammar.nonterminals),
        "terminals": sorted(grammar.terminals),
        "start_symbol": grammar.start_symbol.name,
        "productions": productions,
    }
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def _format_regular_grammar(grammar: RegularGrammar) -> str:
    lines = []
    for left, right in sorted(grammar.productions, key=repr):
        symbols = [
            symbol.name if isinstance(symbol, Nonterminal) else symbol
            for symbol in right
        ]
        lines.append(f"{left.name} → {' '.join(symbols) if symbols else 'ε'}")
    return "\n".join(lines) if lines else "Aucune production (langage vide)."


def _format_result(value: Any) -> str:
    if isinstance(value, RegularGrammar):
        return _format_regular_grammar(value)
    if isinstance(value, DerivationTree):
        return pformat(value, sort_dicts=True)
    if isinstance(value, (set, frozenset)):
        return "{" + ", ".join(sorted(repr(item) for item in value)) + "}"
    return pformat(value, sort_dicts=True)


def _required(parameters: dict[str, Any], key: str) -> Any:
    if key not in parameters:
        raise ValueError(f"Le paramètre « {key} » est requis.")
    return parameters[key]


def execute_operation(
    automaton: ExtendedFA,
    operation: str,
    *,
    parameters: dict[str, Any] | None = None,
    other: ExtendedFA | None = None,
) -> OperationResult:
    """Execute one explicitly catalogued, STATUS-approved operation."""
    spec = _SPEC_BY_KEY.get(operation)
    if spec is None:
        raise ValueError(f"Opération non autorisée ou non validée : {operation}.")
    if not isinstance(automaton, spec.automaton_types):
        raise TypeError(f"« {spec.label} » n'est pas applicable à ce type d'automate.")
    values = {} if parameters is None else parameters

    try:
        if spec.argument in {"other", "product"} and other is not None:
            alphabet = automaton.input_symbols | other.input_symbols
            automaton = _with_alphabet(automaton, alphabet)
            other = _with_alphabet(other, alphabet)
        if spec.executor == "regex_to_nfa":
            regex = _required(values, "regex")
            symbols = values.get("input_symbols")
            result = regex_to_nfa(
                regex,
                input_symbols=automaton.input_symbols if symbols is None else symbols,
            )
        elif spec.executor == "from_regex":
            regex = _required(values, "regex")
            symbols = values.get("input_symbols")
            result = ExtendedNFA.from_regex(
                regex,
                input_symbols=automaton.input_symbols if symbols is None else symbols,
            )
        elif spec.executor == "regex_to_dfa_by_derivatives":
            regex = _required(values, "regex")
            symbols = values.get("input_symbols")
            result = regex_to_dfa_by_derivatives(
                regex,
                input_symbols=automaton.input_symbols if symbols is None else symbols,
            )
        elif spec.executor == "nfa_to_dfa":
            result = nfa_to_dfa(automaton)
        elif spec.executor == "dfa_to_regex_by_state_elimination":
            result = dfa_to_regex_by_state_elimination(automaton)
        elif spec.executor == "dfa_to_regex_by_arden":
            result = dfa_to_regex_by_arden(automaton)
        elif spec.executor == "from_regular_grammar":
            result = ExtendedNFA.from_regular_grammar(
                _required(values, "grammar")
            )
        elif spec.executor == "derivation_trees":
            grammar = automaton.to_regular_grammar()
            result = grammar.derivation_trees(_required(values, "word"))
        else:
            method = getattr(automaton, spec.method or "", None)
            if not callable(method):
                raise ValueError(
                    f"« {spec.label} » n'est pas disponible pour cet automate."
                )
            if spec.argument == "optional_state":
                result = method(values.get("state"))
            elif spec.argument == "state":
                result = method(_required(values, "state"))
            elif spec.argument == "state_pair":
                result = method(
                    _required(values, "first_state"),
                    _required(values, "second_state"),
                )
            elif spec.argument == "states":
                result = method(frozenset(values.get("states", automaton.states)))
            elif spec.argument == "word":
                result = method(_required(values, "word"))
            elif spec.argument == "trap_state":
                result = method(values.get("trap_state"))
            elif spec.argument == "other":
                if other is None:
                    raise ValueError("Cette opération requiert un second automate.")
                result = method(other)
            elif spec.argument == "product":
                if other is None:
                    raise ValueError("Le produit cartésien requiert un second automate.")
                name = values.get("predicate", "intersection")
                predicate = _PRODUCT_PREDICATES.get(name)
                if predicate is None:
                    raise ValueError("Prédicat de produit inconnu.")
                result = method(other, predicate)
            else:
                result = method()
    except (AutomatonException, RegexException, TypeError, KeyError) as error:
        raise ValueError(f"{spec.label} : {error}") from error

    result_automaton = (
        result if isinstance(result, _ALL_AUTOMATA) else None
    )
    if result is None and operation == "counterexample":
        text = "Les langages sont équivalents : aucun contre-exemple."
    elif result is None and operation.startswith("dfa_to_regex"):
        text = "Langage vide : aucune expression régulière non vide."
    elif result_automaton is not None:
        text = (
            f"{type(result_automaton).__name__} — "
            f"{len(result_automaton.states)} état(s), "
            f"{len(result_automaton.input_symbols)} symbole(s)."
        )
    else:
        text = _format_result(result)
    return OperationResult(result, text, result_automaton)


def simulate_word(automaton: ExtendedFA, word: str) -> SimulationResult:
    """Return all configurations of a DFA/NFA while reading a word."""
    if not isinstance(automaton, _DFA_NFA):
        raise TypeError("La simulation pas à pas est disponible pour DFA et NFA.")
    if not isinstance(word, str):
        raise TypeError("Le mot simulé doit être une chaîne.")
    try:
        return SimulationResult(
            word=word,
            configurations=automaton.trace(word),
            accepted=automaton.accepts(word),
        )
    except (AutomatonException, RegexException, TypeError, ValueError) as error:
        raise ValueError(f"Simulation impossible : {error}") from error


def compare_automata(
    first: ExtendedFA, second: ExtendedFA
) -> ComparisonResult:
    """Compare two automata and obtain their shortest distinguishing word."""
    try:
        alphabet = first.input_symbols | second.input_symbols
        first = _with_alphabet(first, alphabet)
        second = _with_alphabet(second, alphabet)
        return ComparisonResult(
            equivalent=first.is_equivalent(second),
            counterexample=first.counterexample(second),
            isomorphic=first.is_isomorphic(second),
        )
    except (AutomatonException, RegexException, TypeError, ValueError) as error:
        raise ValueError(f"Comparaison impossible : {error}") from error


def _with_alphabet(automaton: ExtendedFA, alphabet: frozenset[str]) -> ExtendedFA:
    if automaton.input_symbols == alphabet:
        return automaton
    if isinstance(automaton, ExtendedDFA):
        return ExtendedDFA(
            states=automaton.states,
            input_symbols=alphabet,
            transitions=automaton.transitions,
            initial_state=automaton.initial_state,
            final_states=automaton.final_states,
            allow_partial=True,
        )
    if isinstance(automaton, ExtendedNFA):
        return ExtendedNFA(
            states=automaton.states,
            input_symbols=alphabet,
            transitions=automaton.transitions,
            initial_state=automaton.initial_state,
            final_states=automaton.final_states,
        )
    if isinstance(automaton, ExtendedGNFA):
        return ExtendedGNFA(
            states=automaton.states,
            input_symbols=alphabet,
            transitions=automaton.transitions,
            initial_state=automaton.initial_state,
            final_state=automaton.final_state,
        )
    raise TypeError("Seuls les DFA, NFA et GNFA étendus peuvent être comparés.")


def render_svg(
    automaton: ExtendedFA, highlighted_states: frozenset[Any] = frozenset()
) -> str:
    """Render an automaton using its public SVG export method."""
    if not isinstance(automaton, _ALL_AUTOMATA):
        raise TypeError("Seuls les DFA, NFA et GNFA étendus peuvent être affichés.")
    try:
        return automaton.svg(highlighted_states=highlighted_states)
    except (CalledProcessError, ExecutableNotFound) as error:
        raise ValueError(
            "Rendu SVG impossible : vérifiez que Graphviz est installé."
        ) from error
