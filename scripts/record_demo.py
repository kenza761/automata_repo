"""Record the Automata Extensions demonstration as resumable chapter videos."""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    expect,
    sync_playwright,
)
from playwright.sync_api import (
    Error as PlaywrightError,
)

ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = ROOT / "docs" / "video"
SEGMENT_DIR = VIDEO_DIR / "chapitres"
RECOVERY_DIR = VIDEO_DIR / "reprise"
BASE_MINUTES = (2, 3, 3, 4, 4, 4, 4, 4, 2.5, 3, 1)
BASE_SECONDS = sum(BASE_MINUTES) * 60
WORDS_PER_SECOND = 2.3
MINIMUM_PLANNED_MINUTES = 31


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    target_minutes: float
    families: tuple[str, ...] = ()
    intro: str = ""


@dataclass
class Step:
    title: str
    narration: str
    visual_html: str
    minimum_action_seconds: float = 2.0
    action: Callable[[Page, str], None] | None = None
    duration_seconds: float = field(init=False)

    def __post_init__(self) -> None:
        self.duration_seconds = step_duration(
            self.narration, self.minimum_action_seconds
        )


@dataclass
class Recording:
    base_url: str
    docs_url: str
    server_process: subprocess.Popen[str] | None
    docs_server: ThreadingHTTPServer | None


CHAPTERS = (
    Chapter(
        1,
        "Introduction",
        2,
        intro=(
            "Bienvenue dans Automata Extensions. Nous allons parcourir une "
            "bibliothèque pédagogique d’automates finis et son éditeur visuel, "
            "en nous appuyant sur les résultats réellement calculés pendant "
            "cette démonstration. La copie d’automata-lib reste séparée du "
            "code ajouté au projet."
        ),
    ),
    Chapter(
        2,
        "Architecture et code",
        3,
        intro=(
            "L’architecture combine les classes de la bibliothèque amont et "
            "des mixins sans état. ExtendedFA rassemble les comportements "
            "communs; les classes DFA, NFA et GNFA spécialisent les modèles. "
            "Les transformations produisent de nouveaux automates, ce qui "
            "permet de composer les opérations sans altérer leur entrée. "
            "Dans les sources, nous allons lire la base partagée, un mixin "
            "d’analyse et une méthode documentée avec sa complexité."
        ),
    ),
    Chapter(
        3,
        "Prise en main de l’éditeur",
        3,
        families=("Simulation",),
        intro=(
            "L’éditeur fournit un canevas, une bibliothèque d’exemples, une "
            "palette filtrée par type et un panneau de résultats. Je charge "
            "un automate fourni par le projet, saisis un mot caractère par "
            "caractère et lance sa simulation. Les réponses affichées dans "
            "les étapes suivantes proviennent de l’API locale."
        ),
    ),
    Chapter(
        4,
        "Analyse et structure",
        4,
        families=("Analyse", "Structure"),
        intro=(
            "Cette partie observe les automates comme des graphes orientés. "
            "Les parcours en profondeur et en largeur visitent les états; "
            "les notions d’accessibilité et de coaccessibilité distinguent "
            "les états atteignables des états capables de mener à une "
            "acceptation. Les composantes fortement connexes et les cycles "
            "aident ensuite à raisonner sur la structure et la finitude."
        ),
    ),
    Chapter(
        5,
        "Relations entre automates",
        4,
        families=("Relations entre deux automates",),
        intro=(
            "Les relations entre langages se ramènent souvent à une "
            "exploration du produit de deux automates. Union, intersection "
            "et différence combinent leurs états; inclusion et équivalence "
            "s’appuient sur les mêmes idées. Un contre-exemple est un mot "
            "concret qui sépare deux langages, et la réponse affichée est "
            "lue directement dans le résultat de l’API."
        ),
    ),
    Chapter(
        6,
        "Minimisation",
        4,
        families=("Minimisation",),
        intro=(
            "La minimisation regroupe les états dont les langages résiduels "
            "sont identiques. Les paires distinguables fournissent une "
            "relation d’équivalence, puis les classes de Myhill-Nerode "
            "décrivent les états du quotient minimal. Nous comparons les "
            "classes et le nombre d’états renvoyé par les deux méthodes "
            "présentes dans le catalogue."
        ),
    ),
    Chapter(
        7,
        "NFA et opérations",
        4,
        families=("Conversions",),
        intro=(
            "Les automates non déterministes autorisent plusieurs choix "
            "pour une même lettre et peuvent aussi contenir des transitions "
            "epsilon. La fermeture epsilon calcule les états accessibles "
            "sans consommer d’entrée; l’élimination supprime ces arcs, "
            "tandis que la construction par sous-ensembles donne un DFA "
            "équivalent, avec une croissance potentielle exponentielle."
        ),
    ),
    Chapter(
        8,
        "Regex et conversions",
        4,
        families=("Regex",),
        intro=(
            "Les conversions relient expressions régulières et automates. "
            "Thompson construit un NFA à partir de fragments; les dérivées "
            "de Brzozowski suivent les résiduels de l’expression. Dans le "
            "sens inverse, l’élimination d’états et le lemme d’Arden "
            "produisent une expression équivalente. Nous montrons les "
            "sorties calculées, sans imposer une forme textuelle inventée."
        ),
    ),
    Chapter(
        9,
        "Grammaires et niveau 3",
        2.5,
        families=("Grammaires",),
        intro=(
            "Une grammaire régulière exprime les mêmes langages que les "
            "automates finis. Ses productions peuvent ajouter un terminal, "
            "continuer vers un non-terminal ou terminer par epsilon. "
            "L’éditeur convertit les deux représentations et peut afficher "
            "les arbres correspondant au mot fourni."
        ),
    ),
    Chapter(
        10,
        "Qualité du projet",
        3,
        intro=(
            "La qualité se vérifie par des commandes reproductibles, et "
            "non par une promesse. Je lance les tests, les doctests, la "
            "couverture et l’historique Git dans le terminal visible. "
            "Ensuite, je parcours le README, le PDF de documentation, la "
            "licence et la notice d’attribution. Les sorties de commandes "
            "sont celles réellement produites sur cette machine."
        ),
    ),
    Chapter(
        11,
        "Conclusion",
        1,
        intro=(
            "Cette démonstration a relié l’analyse, les opérations, les "
            "conversions et l’éditeur. Les vidéos sont séparées par chapitre "
            "pour faciliter une reprise ciblée; ffmpeg peut les assembler. "
            "Les résultats présentés proviennent du projet et de ses tests."
        ),
    ),
)

_COMPLEXITY_BY_FAMILY = {
    "Analyse": "O(V + E) pour les parcours; jusqu’à O(n(V + E)) pour un NFA",
    "Structure": "O(V + E), sauf complétude en O(V|Σ| + E)",
    "Relations entre deux automates": "O(R|Σ|) pour les produits DFA",
    "Minimisation": "O(V|Σ| log V) pour Hopcroft; O(V²|Σ|) pour les paires",
    "Conversions": "O(V + E) pour epsilon; O(2^V|Σ|) au pire pour déterminiser",
    "Regex": "linéaire en taille de regex pour Thompson; exponentielle au pire pour les dérivées",
    "Grammaires": "O(V + E) pour les conversions; proportionnelle aux arbres produits",
    "Simulation": "O(n) pour un DFA; jusqu’à O(n(V + E)) pour un NFA",
}

_FAMILY_CHAPTER = {
    family: chapter.number for chapter in CHAPTERS for family in chapter.families
}

_STYLE = """
<style>
  :root { color-scheme: dark; font-family: "Segoe UI", Arial, sans-serif; }
  * { box-sizing: border-box; }
  html, body { width: 100%; height: 100%; margin: 0; overflow: hidden; }
  body { background: #101522; color: #e8edf7; cursor: none; }
  #editor { position: fixed; inset: 0; width: 100%; height: 100%; border: 0; }
  #chapter-title { position: fixed; z-index: 20; top: 62px; left: 42px;
    padding: 14px 22px; background: #111827ee; border: 1px solid #53627a;
    border-radius: 12px; font-size: 30px; font-weight: 700; pointer-events: none; }
  #stage { position: fixed; z-index: 10; top: 136px; left: 42px; bottom: 188px;
    width: min(990px, 61vw); overflow: hidden; background: #131c2b;
    border: 1px solid #566782; border-radius: 16px; padding: 28px;
    box-shadow: 0 16px 70px #0009; pointer-events: none; }
  body.compact-stage #stage { height: auto; min-height: 160px; max-height: 360px;
    bottom: auto; }
  body.editor-tour #stage { display: none; }
  #stage h2 { margin: 0 0 18px; font-size: 28px; color: #8bd5ff; }
  #stage .description { font-size: 20px; line-height: 1.45; color: #c8d3e2; }
  #stage .result { margin-top: 20px; padding: 18px; background: #09111e;
    border-left: 5px solid #52d3a2; border-radius: 8px; white-space: pre-wrap;
    overflow: auto; max-height: 360px; font: 18px/1.45 Consolas, monospace; }
  #source-pane { height: calc(100% - 54px); overflow: auto; background: #0b111c;
    border-radius: 10px; padding: 22px; font: 17px/1.55 Consolas, monospace; }
  #source-pane pre { margin: 0; white-space: pre; }
  #terminal { height: calc(100% - 52px); overflow: auto; padding: 16px;
    background: #070b11; color: #b7f7c5; border-radius: 9px;
    font: 16px/1.4 Consolas, monospace; white-space: pre-wrap; }
  #subtitle { position: fixed; z-index: 30; left: 6%; right: 6%; bottom: 28px;
    min-height: 118px; padding: 18px 30px; display: flex; align-items: center;
    justify-content: center; text-align: center; background: #080d17f2;
    border: 2px solid #f1c75b; border-radius: 12px; color: #fff;
    font-size: 30px; font-weight: 600; line-height: 1.35; pointer-events: none; }
  #cursor { position: fixed; z-index: 100; width: 22px; height: 22px;
    left: 50%; top: 50%; margin: -4px 0 0 -3px;
    transition: left .35s ease, top .35s ease;
    pointer-events: none; color: #ffe66d;
    font: bold 27px/22px Arial; text-shadow: 1px 2px 3px #000; }
  .click-wave { position: fixed; z-index: 90; width: 18px; height: 18px;
    border: 3px solid #ffe66d; border-radius: 50%; pointer-events: none;
    animation: wave .7s ease-out forwards; }
  body.editor-tour #cursor { display: none; }
  @keyframes wave { to { transform: scale(4); opacity: 0; } }
  .file-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
    height: calc(100% - 56px); }
  .file-panel { min-height: 0; overflow: hidden; background: #09111e;
    border: 1px solid #39475b; border-radius: 8px; padding: 14px; }
  .file-panel h3 { margin: 0 0 8px; color: #8bd5ff; font-size: 18px; }
  .file-panel pre { max-height: calc(100% - 32px); margin: 0; overflow: auto;
    white-space: pre-wrap; font: 13px/1.4 Consolas, monospace; }
  .file-panel iframe { width: 100%; height: calc(100% - 32px); border: 0;
    background: white; }
</style>
"""

_STAGE_SCRIPT = """
<script>
  addEventListener("mousemove", event => {
    const cursor = document.querySelector("#cursor");
    cursor.style.left = `${event.clientX}px`;
    cursor.style.top = `${event.clientY}px`;
  });
  addEventListener("click", event => {
    const wave = document.createElement("span");
    wave.className = "click-wave";
    wave.style.left = `${event.clientX - 9}px`;
    wave.style.top = `${event.clientY - 9}px`;
    document.body.append(wave);
    setTimeout(() => wave.remove(), 750);
  });
</script>
"""


def word_count(text: str) -> int:
    """Count spoken words, ignoring punctuation-only tokens."""
    return len(re.findall(r"\b[\wÀ-ÿ’'-]+\b", text, flags=re.UNICODE))


def step_duration(narration: str, minimum_action_seconds: float) -> float:
    """Return the minimum readable action or spoken-text duration in seconds."""
    if minimum_action_seconds < 0:
        raise ValueError("La durée minimale d’action ne peut pas être négative.")
    return max(minimum_action_seconds, word_count(narration) / WORDS_PER_SECOND + 1)


def format_clock(seconds: float) -> str:
    """Format non-negative seconds as YouTube's MM:SS chapter timestamp."""
    whole_seconds = max(0, int(seconds))
    return f"{whole_seconds // 60:02d}:{whole_seconds % 60:02d}"


def make_automaton(kind: str) -> dict[str, Any]:
    """Return a fixed editor document used by the recorded API demonstrations."""
    if kind == "NFA":
        return {
            "type": "NFA",
            "states": [
                {"id": "n0", "x": 0, "y": 0},
                {"id": "n1", "x": 180, "y": 0},
                {"id": "n2", "x": 360, "y": 0},
            ],
            "initial_state": "n0",
            "final_states": ["n2"],
            "transitions": [
                {"source": "n0", "target": "n1", "symbols": ["ε"]},
                {"source": "n1", "target": "n1", "symbols": ["a"]},
                {"source": "n1", "target": "n2", "symbols": ["b"]},
            ],
        }
    return {
        "type": "DFA",
        "states": [
            {"id": "q0", "x": 0, "y": 0},
            {"id": "q1", "x": 180, "y": -80},
            {"id": "q2", "x": 360, "y": 0},
        ],
        "initial_state": "q0",
        "final_states": ["q2"],
        "transitions": [
            {"source": "q0", "target": "q1", "symbols": ["a"]},
            {"source": "q0", "target": "q0", "symbols": ["b"]},
            {"source": "q1", "target": "q1", "symbols": ["a"]},
            {"source": "q1", "target": "q2", "symbols": ["b"]},
            {"source": "q2", "target": "q1", "symbols": ["a"]},
            {"source": "q2", "target": "q0", "symbols": ["b"]},
        ],
    }


def other_automaton(kind: str) -> dict[str, Any]:
    """Return a second fixed automaton with the same alphabet."""
    if kind == "NFA":
        return {
            "type": "NFA",
            "states": [
                {"id": "m0", "x": 0, "y": 0},
                {"id": "m1", "x": 180, "y": 0},
            ],
            "initial_state": "m0",
            "final_states": ["m1"],
            "transitions": [
                {"source": "m0", "target": "m1", "symbols": ["a"]},
                {"source": "m1", "target": "m1", "symbols": ["a", "b"]},
            ],
        }
    return {
        "type": "DFA",
        "states": [
            {"id": "r0", "x": 0, "y": 0},
            {"id": "r1", "x": 180, "y": 0},
        ],
        "initial_state": "r0",
        "final_states": ["r1"],
        "transitions": [
            {"source": "r0", "target": "r1", "symbols": ["a"]},
            {"source": "r0", "target": "r0", "symbols": ["b"]},
            {"source": "r1", "target": "r1", "symbols": ["a", "b"]},
        ],
    }


def operation_payload(spec: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic, type-correct input for one catalog operation."""
    automaton_types = spec["automaton_types"]
    kind = "NFA" if "NFA" in automaton_types and "DFA" not in automaton_types else "DFA"
    automaton = make_automaton(kind)
    parameters: dict[str, Any] = {}
    argument = spec["argument_type"]
    if argument in {"optional_state", "state"}:
        parameters["state"] = "n0" if kind == "NFA" else "q0"
    elif argument == "state_pair":
        parameters.update(first_state="q0", second_state="q2")
    elif argument == "states":
        parameters["states"] = [state["id"] for state in automaton["states"]]
    elif argument == "trap_state":
        parameters["trap_state"] = "sink"
    elif argument == "word":
        parameters["word"] = "ab"
    elif argument == "product":
        parameters["predicate"] = "intersection"
    elif argument == "regex":
        parameters.update(regex="a*b", input_symbols=["a", "b"])
    elif argument == "grammar":
        parameters["grammar"] = "S -> aS | b"
    elif argument == "grammar_word":
        parameters["word"] = "aab"
    other = other_automaton(kind) if argument in {"other", "product"} else None
    return {
        "operation": spec["key"],
        "automaton": automaton,
        "parameters": parameters,
        **({"other": other} if other is not None else {}),
    }


def request_json(page: Page, url: str, payload: dict[str, Any] | None = None) -> Any:
    """Call a local API endpoint and raise on every unsuccessful response."""
    response = (
        page.request.get(url)
        if payload is None
        else page.request.post(url, data=payload)
    )
    if not response.ok:
        raise RuntimeError(f"API {url} a répondu {response.status}: {response.text()}")
    return response.json()


def catalog_operations(page: Page, base_url: str) -> list[dict[str, Any]]:
    """Read the real operation catalog from the running editor API."""
    catalog = request_json(page, f"{base_url}/api/catalog")
    operations = [
        {"family": family["name"], **operation}
        for family in catalog["families"]
        for operation in family["operations"]
    ]
    if len(operations) != len({operation["key"] for operation in operations}):
        raise RuntimeError("Le catalogue contient des identifiants dupliqués.")
    return operations


def documentation_operation_data() -> dict[str, dict[str, str]]:
    """Extract principle, complexity, and limit text from the project docs."""
    source = (ROOT / "docs" / "documentation.md").read_text(encoding="utf-8")
    sections = re.findall(
        r"^###\s+([^\n]+)\n(.*?)(?=^###\s|^#\s|\Z)",
        source,
        flags=re.MULTILINE | re.DOTALL,
    )
    found: dict[str, dict[str, str]] = {}
    for heading, contents in sections:
        keys = re.findall(r"`([a-z][a-z0-9_]*)`", heading)
        fields: dict[str, str] = {}
        for field_name in ("Principe", "Complexité", "Limite"):
            match = re.search(
                rf"\*\*{field_name}\.\*\*\s*(.*?)(?=\n\*\*[A-ZÀ-Ü][^*]*\.\*\*|\Z)",
                contents,
                flags=re.DOTALL,
            )
            if match:
                fields[field_name.lower()] = re.sub(r"\s+", " ", match.group(1).strip())
        for key in keys:
            found[key] = fields
    return found


def result_comment(operation: dict[str, Any], result: dict[str, Any]) -> str:
    """Describe the exact API value, including concrete counterexamples."""
    value = result.get("value")
    if operation["key"] == "counterexample":
        if value is None:
            return "les langages sont équivalents, aucun contre-exemple n’est renvoyé"
        word = (
            value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        )
        return f"le contre-exemple réellement renvoyé est « {word} »"
    if value is True:
        return "la réponse observée est vraie"
    if value is False:
        return "la réponse observée est fausse"
    if result.get("automaton") is not None:
        automaton = result["automaton"]
        return f"{automaton['type']} réel de {len(automaton['states'])} états"
    if isinstance(value, list):
        if operation["key"] == "strongly_connected_components":
            return (
                "la réponse contient une composante"
                if len(value) == 1
                else f"la réponse contient {len(value)} composantes"
            )
        category = "valeur" if len(value) == 1 else "valeurs"
        return f"la réponse contient {len(value)} {category}"
    if isinstance(value, str):
        return f"la chaîne réellement renvoyée est « {value} »"
    if result.get("text"):
        text = re.sub(r"\s+", " ", result["text"]).strip()
        return f"le texte réellement renvoyé est « {text} »"
    return f"la valeur réellement renvoyée est {json.dumps(value, ensure_ascii=False)}"


def operation_narration(
    operation: dict[str, Any],
    result: dict[str, Any],
    doc_data: dict[str, dict[str, str]],
) -> str:
    """Create a 3–5 sentence explanation with the observed API outcome."""
    details = doc_data.get(operation["key"], {})
    principle = operation["explanation"].rstrip(". ")
    complexity_text = details.get(
        "complexité", _COMPLEXITY_BY_FAMILY[operation["family"]]
    )
    expressions = re.findall(r"O\((?:[^()]|\([^()]*\))*\)", complexity_text)
    complexity = (
        expressions[0]
        if expressions
        else _COMPLEXITY_BY_FAMILY[operation["family"]].split(";")[0]
    )
    comment = result_comment(operation, result)
    fields = (
        f"{principle}.",
        f"Complexité : {complexity}.",
        f"Valeur API réelle : {comment}.",
    )
    return " ".join(fields)


def syntax_highlight(source: str, filename: str) -> str:
    """Render a local source file with Pygments when available."""
    try:
        from pygments import highlight
        from pygments.formatters import HtmlFormatter
        from pygments.lexers import get_lexer_for_filename
    except ImportError as error:
        raise RuntimeError(
            "Pygments est requis pour surligner le code; installez l’extra recording."
        ) from error
    lexer = get_lexer_for_filename(filename)
    formatter = HtmlFormatter(nowrap=False, noclasses=True, style="monokai")
    return highlight(source, lexer, formatter)


def source_step(path: Path, heading: str, narration: str) -> Step:
    """Load a real source file into a slowly scrollable code view."""
    relative = path.relative_to(ROOT).as_posix()
    highlighted = syntax_highlight(path.read_text(encoding="utf-8"), path.name)
    visual = (
        f"<h2>{html.escape(heading)}</h2>"
        f'<div class="description">{html.escape(relative)}</div>'
        f'<div id="source-pane"><pre>{highlighted}</pre></div>'
    )

    def scroll_slowly(page: Page, _base_url: str) -> None:
        pane = page.locator("#source-pane")
        height = pane.evaluate("(element) => element.scrollHeight")
        viewport = pane.evaluate("(element) => element.clientHeight")
        maximum = max(0, height - viewport)
        for fraction in (0.25, 0.5, 0.75, 1.0, 0.45, 0.0):
            pane.evaluate(
                "(element, top) => element.scrollTo({top, behavior: 'smooth'})",
                maximum * fraction,
            )
            page.wait_for_timeout(350)

    return Step(heading, narration, visual, 5, scroll_slowly)


def result_step(
    operation: dict[str, Any],
    narration: str,
    result: dict[str, Any],
    payload: dict[str, Any],
) -> Step:
    """Present a real catalog response from the application API."""
    data = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    visual = (
        f"<h2>{html.escape(operation['label'])}</h2>"
        f'<div class="description">{html.escape(operation["explanation"])}</div>'
        f'<pre class="result">{html.escape(data)}</pre>'
    )

    def replay_and_compare(page: Page, base_url: str) -> None:
        actual = request_json(page, f"{base_url}/api/execute", payload)
        for field_name in ("text", "value", "automaton", "highlighted_states"):
            if actual.get(field_name) != result.get(field_name):
                raise RuntimeError(
                    f"Résultat non reproductible pour {operation['key']} "
                    f"(champ {field_name})."
                )

    return Step(operation["label"], narration, visual, 3, replay_and_compare)


def text_step(title: str, narration: str, minimum_action: float = 2) -> Step:
    """Create a fully narrated chapter-card step."""
    visual = (
        f"<h2>{html.escape(title)}</h2>"
        '<div class="description">Présentation et explication en français</div>'
    )
    return Step(title, narration, visual, minimum_action)


def chapters_for_catalog(
    operations: list[dict[str, Any]],
    base_url: str,
    page: Page,
    doc_data: dict[str, dict[str, str]],
) -> dict[int, list[Step]]:
    """Execute every catalog operation once and capture its true result."""
    output = {chapter.number: [] for chapter in CHAPTERS}
    for operation in operations:
        chapter_number = _FAMILY_CHAPTER.get(operation["family"])
        if chapter_number is None:
            raise RuntimeError(
                f"Aucun chapitre n’est défini pour {operation['family']}."
            )
        payload = operation_payload(operation)
        result = request_json(page, f"{base_url}/api/execute", payload)
        narration = operation_narration(operation, result, doc_data)
        output[chapter_number].append(
            result_step(operation, narration, result, payload)
        )
    if sum(map(len, output.values())) != len(operations):
        raise RuntimeError("Certaines opérations du catalogue n’ont pas été traitées.")
    return output


def chapter_theory(chapter: Chapter, available: list[Step]) -> list[Step]:
    """Return extra narrated discussion grounded in catalog results and docs."""
    operations = [step for step in available]
    if not operations:
        return []
    names = ", ".join(step.title for step in operations[:5])
    if len(operations) > 5:
        names += f", et {len(operations) - 5} autre(s)"
    first = operations[0].narration
    complexity_match = re.search(r"Complexité(?: :)? ([^.]+)", first)
    complexity = complexity_match.group(1) if complexity_match else ""
    if complexity:
        comparison = (
            f"Pour l’opération « {operations[0].title} », la complexité "
            f"documentée est {complexity}."
        )
        ending = (
            "Les exemples restent de petite taille pour que le mécanisme et "
            "les sorties soient lisibles."
        )
    elif chapter.number == 10:
        comparison = (
            "La durée de ces commandes dépend de la machine et de la suite "
            "de tests exécutée."
        )
        ending = (
            "Les sorties sont celles de cette exécution; leur durée réelle "
            "sera intégrée au minutage."
        )
    else:
        comparison = (
            "Les complexités varient selon le type d’automate et la "
            "représentation choisie."
        )
        ending = (
            "Les exemples restent de petite taille pour que le mécanisme et "
            "les sorties soient lisibles."
        )
    return [
        text_step(
            "Comparer les méthodes",
            (
                f"Dans ce chapitre, les opérations présentées sont {names}. "
                f"{comparison} {ending}"
            ),
        ),
        text_step(
            "Lire les résultats",
            (
                "Chaque résultat vient d’un appel au service local, et le "
                "panneau montre sa réponse JSON réelle. Les structures "
                "retournées peuvent servir d’entrée à une autre opération, "
                "sans modifier l’automate de départ. Le commentaire associé "
                "se limite à ce que cette réponse permet d’affirmer."
            ),
        ),
        text_step(
            "Cas limites et interprétation",
            (
                "Un résultat sur un exemple fixe illustre le comportement, "
                "mais ne remplace pas les tests de langages ou l’oracle "
                "utilisé par le projet. Les alphabets, les états inaccessibles "
                "et les états puits peuvent changer la structure observée. "
                "Les méthodes correspondantes sont distinguées dans les "
                "limites et les complexités documentées."
            ),
        ),
    ]


def intro_conclusion_steps() -> dict[int, list[Step]]:
    """Build introduction and conclusion narration from chapter descriptions."""
    steps: dict[int, list[Step]] = {chapter.number: [] for chapter in CHAPTERS}
    for chapter in CHAPTERS:
        steps[chapter.number].append(
            text_step(chapter.title, chapter.intro, minimum_action=3)
        )
    return steps


def add_editor_tour(page: Page, base_url: str) -> None:
    """Demonstrate the actual editor example, typing, simulation, and palette."""
    editor = page.frame_locator("#editor")
    editor.locator("body").evaluate(
        """body => {
          if (document.querySelector('#demo-cursor')) return;
          const style = document.createElement('style');
          style.textContent = `
            * { cursor: none !important; }
            #demo-cursor { position: fixed; z-index: 2147483647;
              pointer-events: none; color: #ffe66d; font: bold 27px/22px Arial;
              text-shadow: 1px 2px 3px #000; }
            .demo-click-wave { position: fixed; z-index: 2147483646;
              width: 18px; height: 18px; border: 3px solid #ffe66d;
              border-radius: 50%; pointer-events: none;
              animation: demo-wave .7s ease-out forwards; }
            @keyframes demo-wave { to { transform: scale(4); opacity: 0; } }
          `;
          document.head.append(style);
          const cursor = document.createElement('span');
          cursor.id = 'demo-cursor';
          cursor.textContent = '➤';
          body.append(cursor);
          addEventListener('mousemove', event => {
            cursor.style.left = `${event.clientX}px`;
            cursor.style.top = `${event.clientY}px`;
          });
          addEventListener('click', event => {
            const wave = document.createElement('span');
            wave.className = 'demo-click-wave';
            wave.style.left = `${event.clientX - 9}px`;
            wave.style.top = `${event.clientY - 9}px`;
            body.append(wave);
            setTimeout(() => wave.remove(), 750);
          });
        }"""
    )
    help_close = editor.locator("#help-close")
    if help_close.is_visible():
        help_close.click()
    editor.locator("#examples-button").click()
    example = editor.get_by_role("button", name="DFA — finit par ab")
    example.wait_for(state="visible")
    example.click()
    word = editor.locator("#word-input")
    word.click()
    word.press_sequentially("ab", delay=180)
    editor.locator("#run-button").click()
    expect(editor.locator("#run-status")).to_have_text("Accepté", timeout=10_000)
    editor.locator("#all-operations-button").click()
    editor.locator("#command-search").fill("Minimiser")
    choice = editor.locator('.operation-option[data-operation-key="minimize"]')
    choice.wait_for(state="visible")
    choice.click()
    editor.locator("#operation-run").click()
    editor.locator("#operation-result").wait_for(state="visible")
    error = editor.locator("#operation-error")
    if error.is_visible():
        raise RuntimeError(f"Minimisation dans l’éditeur: {error.inner_text()}")
    editor.locator("#operation-text").wait_for(state="visible")


def editor_tour_steps() -> list[Step]:
    narration = (
        "Je charge le DFA « finit par ab » depuis les exemples, puis je saisis "
        "ab avec une frappe progressive. La simulation affiche Accepté; "
        "c’est le statut que l’éditeur vient réellement de produire. "
        "J’ouvre ensuite la palette, recherche Minimiser et affiche le "
        "résultat calculé par l’interface."
    )
    visual = (
        "<h2>Parcours réel de l’interface</h2>"
        '<div class="description">Sélection d’un exemple, saisie de « ab », '
        "simulation et ouverture de la commande Minimiser.</div>"
    )
    return [Step("Simulation et palette", narration, visual, 10, add_editor_tour)]


def run_terminal_command(page: Page, command: str, label: str) -> str:
    """Run a real repository command and stream its output into the visible page."""
    terminal = page.locator("#terminal")
    terminal.evaluate("(element) => element.replaceChildren()")
    page.evaluate(
        """({label}) => {
          const line = document.createElement('div');
          line.textContent = `PS> ${label}`;
          line.style.color = '#f1c75b';
          document.querySelector('#terminal').append(line);
        }""",
        {"label": label},
    )
    terminal.evaluate("(element) => element.scrollTo(0, element.scrollHeight)")
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    if process.stdout is None:
        raise RuntimeError(f"Impossible de lire la sortie de {label}.")
    output_lines: list[str] = []
    for line in process.stdout:
        output_lines.append(line)
        page.evaluate(
            """({line}) => {
              const output = document.createElement('div');
              output.textContent = line;
              document.querySelector('#terminal').append(output);
              const terminal = document.querySelector('#terminal');
              terminal.scrollTop = terminal.scrollHeight;
            }""",
            {"line": line.rstrip("\r\n")},
        )
    status = process.wait()
    output = "".join(output_lines)
    if status != 0:
        raise RuntimeError(
            f"La commande « {label} » a échoué avec le code {status}.\n{output}"
        )
    return output


def quality_steps(docs_url: str, pdf_path: Path) -> list[Step]:
    """Run test, doctest, coverage, and git commands in the visible terminal."""
    terminal_visual = (
        '<h2>Terminal — commandes réellement exécutées</h2><div id="terminal"></div>'
    )
    commands = (
        ("python -m pytest", [sys.executable, "-m", "pytest"]),
        (
            "python -m pytest --doctest-modules",
            [sys.executable, "-m", "pytest", "--doctest-modules"],
        ),
        (
            "python -m pytest --cov=automata_extensions --cov=app --cov-report=term-missing",
            [
                sys.executable,
                "-m",
                "pytest",
                "--cov=automata_extensions",
                "--cov=app",
                "--cov-report=term-missing",
            ],
        ),
        ("git log --oneline", ["git", "--no-pager", "log", "--oneline"]),
    )
    output: list[Step] = []
    for label, command in commands:

        def action(
            current_page: Page,
            _base_url: str,
            actual_command: list[str] = command,
            display_label: str = label,
        ) -> None:
            run_terminal_command(
                current_page, subprocess.list2cmdline(actual_command), display_label
            )

        output.append(
            Step(
                label,
                (
                    f"J’exécute {label}. La sortie reste visible dans le terminal "
                    f"et son code de retour est contrôlé; une commande en échec "
                    f"interrompt l’enregistrement au lieu d’afficher un succès."
                ),
                terminal_visual,
                5,
                action,
            )
        )
    for name, path in (
        ("README", ROOT / "README.md"),
        ("Documentation PDF", pdf_path),
        ("LICENSE", ROOT / "LICENSE"),
        ("NOTICE", ROOT / "NOTICE"),
    ):
        content = (
            path.read_text(encoding="utf-8", errors="replace")
            if path.suffix != ".pdf"
            else ""
        )
        if path.suffix == ".pdf":
            encoded_path = f"{docs_url}/docs/documentation.pdf"
            body = (
                f'<h2>{name}</h2><div class="description">'
                f"{path.stat().st_size:,} octets — PDF généré depuis "
                f"<code>docs/documentation.md</code>.</div>"
                f'<iframe title="PDF documentation" src="{encoded_path}"></iframe>'
            )
        else:
            body = (
                "<h2>README, licence et attribution</h2>"
                '<div class="file-grid">'
                f'<section class="file-panel"><h3>{html.escape(name)}</h3>'
                f"<pre>{html.escape(content[:6000])}</pre></section>"
                "</div>"
            )
        output.append(
            Step(
                f"Document : {name}",
                (
                    f"Je montre le fichier réel {name} depuis le dépôt. "
                    f"Cette étape permet de vérifier le contenu livré, "
                    f"pas une capture préparée à l’avance."
                ),
                body,
                8,
            )
        )
    return output


def parse_documentation_html(source: str) -> str:
    """Convert the project's Markdown documentation into a print-ready HTML body."""
    lines = source.splitlines()
    output: list[str] = []
    paragraph: list[str] = []
    in_code = False
    code_lines: list[str] = []
    in_list = False
    in_table = False

    def flush_paragraph() -> None:
        if paragraph:
            text = " ".join(paragraph)
            text = html.escape(text)
            text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
            text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
            output.append(f"<p>{text}</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            output.append("</ul>")
            in_list = False

    def close_table() -> None:
        nonlocal in_table
        if in_table:
            output.append("</tbody></table>")
            in_table = False

    for line in lines:
        if line.startswith("```"):
            flush_paragraph()
            close_list()
            close_table()
            if in_code:
                output.append("</code></pre>")
            else:
                output.append("<pre><code>")
                code_lines.clear()
            in_code = not in_code
            continue
        if in_code:
            output.append(html.escape(line))
            output.append("\n")
            continue
        if not line.strip():
            flush_paragraph()
            close_list()
            close_table()
            continue
        if line.startswith("|"):
            flush_paragraph()
            close_list()
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                continue
            tag = "th" if not in_table else "td"
            if not in_table:
                output.append("<table><tbody><tr>")
                in_table = True
            else:
                output.append("<tr>")
            for cell in cells:
                output.append(f"<{tag}>{html.escape(cell)}</{tag}>")
            output.append("</tr>")
            continue
        close_table()
        heading = re.match(r"^(#{1,4})\s+(.+)$", line)
        if heading:
            flush_paragraph()
            close_list()
            level = len(heading.group(1))
            output.append(f"<h{level}>{html.escape(heading.group(2))}</h{level}>")
            continue
        if line.lstrip().startswith("- "):
            flush_paragraph()
            if not in_list:
                output.append("<ul>")
                in_list = True
            item = html.escape(line.lstrip()[2:])
            item = re.sub(r"`([^`]+)`", r"<code>\1</code>", item)
            output.append(f"<li>{item}</li>")
            continue
        if line.strip() == "---":
            flush_paragraph()
            close_list()
            output.append("<hr>")
            continue
        paragraph.append(line.strip())
    flush_paragraph()
    close_list()
    close_table()
    if in_code:
        output.append("</code></pre>")
    return "\n".join(output)


def ensure_documentation_pdf() -> Path:
    """Create the requested PDF from the actual Markdown documentation if needed."""
    pdf_path = ROOT / "docs" / "documentation.pdf"
    markdown_path = ROOT / "docs" / "documentation.md"
    if pdf_path.is_file():
        return pdf_path
    if not markdown_path.is_file():
        raise FileNotFoundError(f"Documentation source introuvable : {markdown_path}")
    body = parse_documentation_html(markdown_path.read_text(encoding="utf-8"))
    document = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
      <style>
        body {{ font: 11pt/1.5 "Segoe UI", Arial, sans-serif; color: #172033; }}
        h1 {{ page-break-before: always; font-size: 24pt; color: #173a67; }}
        h1:first-child {{ page-break-before: avoid; }}
        h2 {{ margin-top: 20pt; color: #245c8d; font-size: 17pt; }}
        h3 {{ margin-top: 15pt; color: #3273a7; font-size: 13pt; }}
        p, li {{ widows: 3; orphans: 3; }}
        code {{ font-family: Consolas, monospace; background: #eef2f6; }}
        pre {{ padding: 9pt; white-space: pre-wrap; overflow-wrap: anywhere;
          background: #f0f3f6; font: 8pt/1.3 Consolas, monospace; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 9pt; }}
        td, th {{ border: 1px solid #8794a4; padding: 4pt; text-align: left; }}
        th {{ background: #e5edf5; }}
        @page {{ size: A4; margin: 18mm 17mm; }}
      </style></head><body>{body}</body></html>"""
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            errors: list[str] = []
            page.on(
                "console",
                lambda message: (
                    errors.append(message.text) if message.type == "error" else None
                ),
            )
            page.set_content(document, wait_until="load")
            page.pdf(
                path=str(pdf_path),
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
            )
            browser.close()
            if errors:
                raise RuntimeError(
                    "Erreur navigateur pendant la génération PDF: " + "; ".join(errors)
                )
    except (OSError, PlaywrightError, RuntimeError, ValueError):
        if pdf_path.exists() and pdf_path.stat().st_size == 0:
            pdf_path.unlink()
        raise
    if not pdf_path.is_file() or pdf_path.stat().st_size < 1000:
        raise RuntimeError("Le PDF de documentation n’a pas été généré correctement.")
    return pdf_path


def planned_chapter_seconds(target_minutes: float) -> dict[int, float]:
    """Distribute the requested duration according to the given chapter targets."""
    factor = target_minutes * 60 / BASE_SECONDS
    return {
        chapter.number: chapter.target_minutes * 60 * factor for chapter in CHAPTERS
    }


def build_plan(
    operation_steps: dict[int, list[Step]],
    target_minutes: float,
) -> dict[int, list[Step]]:
    """Add narrated context until each chapter meets its target duration."""
    result = intro_conclusion_steps()
    for chapter_number, steps in operation_steps.items():
        result[chapter_number].extend(steps)
    result[3].extend(editor_tour_steps())
    chapter_targets = planned_chapter_seconds(target_minutes)
    remaining_candidates: dict[int, list[Step]] = {}
    for chapter in CHAPTERS:
        steps = result[chapter.number]
        duration = sum(step.duration_seconds for step in steps)
        candidates = chapter_theory(
            chapter, operation_steps[chapter.number]
        ) + make_fillers(chapter)
        remaining_candidates[chapter.number] = candidates
        while duration < chapter_targets[chapter.number]:
            remaining = chapter_targets[chapter.number] - duration
            fitting = [
                step for step in candidates if step.duration_seconds <= remaining
            ]
            if not fitting:
                break
            filler = max(fitting, key=lambda step: step.duration_seconds)
            steps.append(filler)
            duration += filler.duration_seconds
            candidates.remove(filler)
    total = sum(step.duration_seconds for steps in result.values() for step in steps)
    target_seconds = target_minutes * 60
    for chapter in CHAPTERS:
        if total >= target_seconds:
            break
        steps = result[chapter.number]
        duration = sum(step.duration_seconds for step in steps)
        chapter_limit = chapter_targets[chapter.number] + 15
        candidates = remaining_candidates[chapter.number]
        while total < target_seconds and duration < chapter_limit:
            remaining = min(target_seconds - total, chapter_limit - duration)
            fitting = [
                step for step in candidates if step.duration_seconds <= remaining
            ]
            if not fitting:
                break
            filler = max(fitting, key=lambda step: step.duration_seconds)
            steps.append(filler)
            duration += filler.duration_seconds
            total += filler.duration_seconds
            candidates.remove(filler)
    total = sum(step.duration_seconds for steps in result.values() for step in steps)
    if total < MINIMUM_PLANNED_MINUTES * 60:
        raise RuntimeError(
            f"Durée prévue {total / 60:.2f} min, sous le seuil obligatoire "
            f"de {MINIMUM_PLANNED_MINUTES} min."
        )
    return result


def make_fillers(chapter: Chapter) -> list[Step]:
    """Build extra explanatory narration from project documentation prose."""
    if chapter.number == 1:
        source_text = (
            "Ce projet vise à rendre les algorithmes observables et vérifiables. "
            "La bibliothèque originale est conservée à part; les extensions "
            "s’appuient sur ses types plutôt que de réécrire leurs fondations. "
            "Les exemples sont déterministes, et les collections sont présentées "
            "de façon stable quand l’API les transforme en texte. "
            "La suite couvre les automates déterministes, non déterministes et "
            "généralisés, sans prétendre implémenter les sujets marqués comme "
            "non disponibles dans le suivi du projet."
        )
    elif chapter.number == 2:
        source_text = (
            "L’architecture place les algorithmes communs dans ExtendedFA et "
            "répartit les comportements spécialisés dans les extensions DFA, "
            "NFA et GNFA. Les mixins d’analyse, de conversion, de grammaire et "
            "de visualisation sont conçus pour ne pas ajouter d’état mutable. "
            "La hiérarchie suit le MRO réellement nécessaire à Python; elle "
            "n’impose donc pas un ordre théorique qui rendrait les bases "
            "incompatibles. Les signatures visibles sont celles du dépôt."
        )
    elif chapter.number == 3:
        source_text = (
            "Le canevas expose l’automate comme un graphe manipulable. Les "
            "onglets séparent les documents ouverts, et le sélecteur indique "
            "le type actif. La palette n’affiche que les commandes compatibles "
            "avec ce type; les formulaires indiquent les arguments attendus. "
            "Un mot peut être exécuté d’un seul coup ou étape par étape. "
            "L’interface charge ses ressources localement et présente les "
            "résultats dans le panneau latéral."
        )
    elif chapter.number == 4:
        source_text = (
            "Un parcours ne doit pas confondre l’existence d’un chemin avec "
            "l’acceptation d’un mot. L’accessibilité part de l’état initial; "
            "la coaccessibilité repart des états finaux sur le graphe inversé. "
            "Leur intersection identifie les états utiles. Les états isolés ou "
            "inaccessibles constituent des cas de structure importants. "
            "Pour la finitude, il faut rechercher un cycle utile qui consomme "
            "au moins un symbole, car une boucle epsilon seule ne crée pas "
            "une infinité de mots distincts."
        )
    elif chapter.number == 5:
        source_text = (
            "Le produit de deux DFA explore seulement les paires accessibles, "
            "plutôt que toutes les combinaisons abstraitement possibles. "
            "L’acceptation de chaque paire dépend de l’opérateur choisi. "
            "Un alphabet partiel doit être normalisé avec un état puits avant "
            "certaines comparaisons; dans l’éditeur, les deux alphabets sont "
            "étendus à leur union. La recherche en largeur permet de trouver "
            "un témoin de longueur minimale. L’isomorphisme compare les graphes, "
            "ce qui est différent de l’équivalence de leurs langages."
        )
    elif chapter.number == 6:
        source_text = (
            "Deux états sont équivalents si aucun suffixe ne permet de les "
            "distinguer du point de vue de l’acceptation. Une partition initiale "
            "sépare états finaux et non finaux; les transitions raffinent "
            "ensuite les blocs. Les états inaccessibles ne représentent pas "
            "de nouveaux résiduels utiles. Le projet expose les paires "
            "distinguables et les classes afin de rendre ce raisonnement "
            "inspectable, puis peut déléguer la minimisation au Hopcroft "
            "d’automata-lib."
        )
    elif chapter.number == 7:
        source_text = (
            "Un NFA représente un ensemble de configurations plutôt qu’un "
            "unique état courant. Une transition epsilon ajoute des états "
            "sans consommer de symbole; la fermeture doit donc être propagée "
            "avant et après chaque lecture. L’élimination epsilon ajuste les "
            "transitions et les états finaux pour conserver le langage. "
            "La déterminisation encode un ensemble de NFA-états comme un "
            "état du DFA, et seuls les sous-ensembles atteignables sont créés."
        )
    elif chapter.number == 8:
        source_text = (
            "Les expressions suivent une grammaire régulière définie par le "
            "parseur du projet. Les fragments de Thompson combinent concaténation, "
            "union et étoile avec des arcs epsilon. Les dérivées forment des "
            "résiduels; leur nombre peut croître rapidement. À l’inverse, "
            "l’élimination d’états met à jour les étiquettes des chemins "
            "entre états restants. La taille des expressions peut exploser, "
            "même lorsque le nombre d’états initial est modeste."
        )
    elif chapter.number == 9:
        source_text = (
            "Une production régulière a la forme A vers aB, A vers a, ou "
            "A vers epsilon. Chaque non-terminal devient un état et les "
            "productions décrivent des transitions ou une terminaison. "
            "La conversion dans l’autre sens crée des règles depuis les "
            "transitions et ajoute une production vide si l’état de départ "
            "est final. Un arbre de dérivation rend visible l’enchaînement "
            "des règles pour un mot donné."
        )
    elif chapter.number == 10:
        source_text = (
            "La couverture porte sur les extensions et les services de "
            "l’application; le dossier de la bibliothèque amont en est exclu. "
            "Les doctests vérifient également les exemples intégrés aux "
            "docstrings. La suite navigateur utilise des données fixes et "
            "contrôle les erreurs JavaScript ainsi que les réponses HTTP. "
            "L’historique Git permet de situer les lots, tandis que README, "
            "LICENSE et NOTICE explicitent l’installation et les licences."
        )
    else:
        source_text = (
            "Le parcours termine en rappelant les limites annoncées dans "
            "STATUS.md. Les opérations démontrées ne remplacent ni les "
            "preuves formelles ni les validations automatiques. La séparation "
            "des chapitres facilite une correction ciblée: une erreur ne "
            "nécessite pas de refaire toutes les autres captures. "
            "L’assemblage final est une étape distincte et peut être relancé "
            "une fois les onze vidéos disponibles."
        )
    supplemental = (
        (
            "Une démonstration choisit des entrées finies et reproductibles. "
            "La réponse calculée illustre le comportement de la méthode sur ces "
            "entrées, tandis que les tests explorent aussi des cas limites. "
            "Il faut donc distinguer un exemple observé d’une preuve générale."
        ),
        (
            "Les complexités décrivent comment le coût évolue quand augmentent "
            "les états, les transitions, l’alphabet ou la longueur du mot. "
            "Le pire cas peut être plus coûteux que l’exemple montré, notamment "
            "lorsqu’une conversion construit un ensemble de sous-ensembles."
        ),
        (
            f"Dans « {chapter.title} », le commentaire oral relie le principe "
            "aux données affichées, puis rappelle une limite de l’approche. "
            "Les résultats issus du catalogue sont injectés depuis l’API, et "
            "le texte ne substitue pas une valeur prévue à la réponse réelle."
        ),
        (
            "La comparaison avec automata-lib sert d’oracle lorsque la "
            "bibliothèque amont fournit déjà la transformation. Pour les "
            "autres cas, les tests peuvent comparer les langages sur tous les "
            "mots jusqu’à une borne annoncée. Chaque stratégie vérifie une "
            "propriété différente et ne doit pas être présentée comme une "
            "preuve plus forte qu’elle ne l’est."
        ),
        (
            "Un automate vide, un état unique, des états inaccessibles et "
            "un état puits sont des configurations qui changent les détails "
            "d’implémentation. Elles sont utiles pour tester les frontières "
            "d’un algorithme, pas seulement son cas nominal. La suite de tests "
            "du dépôt recense ces situations avec les résultats attendus."
        ),
        (
            "Le rythme de cette étape suit la quantité de texte à prononcer, "
            "à environ deux virgule trois mots par seconde, avec une seconde "
            "de marge. Les actions visuelles ont aussi une durée minimale. "
            "Le scénario privilégie donc une explication parlée plutôt qu’un "
            "écran laissé immobile pour atteindre la durée."
        ),
    )
    source_text = f"{source_text} {' '.join(supplemental)}"
    sentences = re.split(r"(?<=[.!?])\s+", source_text.strip())
    output: list[Step] = []
    for index in range(0, len(sentences), 3):
        group = sentences[index : index + 3]
        if len(group) < 3:
            break
        narration = " ".join(group)
        output.append(
            text_step(
                f"Approfondissement — {chapter.title}",
                narration,
                minimum_action=2,
            )
        )
    for narration in (
        "Le résultat est réel. La réponse vient de l’API. Le code reste visible.",
        "Les limites sont précisées. Le résultat complet s’affiche. Les tests le vérifient.",
        "La complexité est montrée. Les entrées restent fixes. La sortie est vérifiable.",
    ):
        output.append(
            text_step(
                f"Rappel — {chapter.title}",
                narration,
                minimum_action=2,
            )
        )
    return output


def _is_compact_stage(visual_html: str) -> bool:
    """Return whether the stage content fits a compact narration card."""
    return not any(
        marker in visual_html
        for marker in (
            'id="source-pane"',
            'class="result"',
            'class="file-grid"',
            'id="terminal"',
        )
    )


def stage_html(title: str, visual_html: str, subtitle: str, editor_url: str) -> str:
    """Create a full-screen demo stage over the real local visual editor."""
    compact_stage = _is_compact_stage(visual_html)
    body_class = ' class="compact-stage"' if compact_stage else ""
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{html.escape(title)}</title>{_STYLE}</head><body{body_class}>
      <iframe id="editor" title="Éditeur réel Automata Extensions"
        src="{html.escape(editor_url, quote=True)}"></iframe>
      <div id="chapter-title">{html.escape(title)}</div>
      <main id="stage">{visual_html}</main>
      <div id="subtitle">{html.escape(subtitle)}</div>
      <span id="cursor">➤</span>{_STAGE_SCRIPT}</body></html>"""


def stage_for_step(page: Page, chapter: Chapter, step: Step, editor_url: str) -> None:
    """Update chapter, visible action, and exact narration subtitle."""
    content = stage_html(
        f"Chapitre {chapter.number:02d} — {chapter.title}",
        step.visual_html,
        step.narration,
        editor_url,
    )
    editor_tour = chapter.number == 3 and step.title == "Simulation et palette"
    compact_stage = _is_compact_stage(step.visual_html)
    if page.locator("#stage").count():
        page.evaluate(
            """({title, visual, narration, editorTour, compactStage}) => {
              document.querySelector('#chapter-title').textContent = title;
              document.querySelector('#stage').innerHTML = visual;
              document.querySelector('#subtitle').textContent = narration;
              document.body.classList.toggle('editor-tour', editorTour);
              document.body.classList.toggle('compact-stage', compactStage);
            }""",
            {
                "title": f"Chapitre {chapter.number:02d} — {chapter.title}",
                "visual": step.visual_html,
                "narration": step.narration,
                "editorTour": editor_tour,
                "compactStage": compact_stage,
            },
        )
    else:
        page.set_content(content, wait_until="domcontentloaded")
        page.evaluate(
            "editorTour => document.body.classList.toggle('editor-tour', editorTour)",
            editor_tour,
        )
    page.locator("#editor").wait_for(state="attached")
    page.wait_for_timeout(250)


def smooth_mouse(page: Page, step_number: int) -> None:
    """Move the actual mouse smoothly to a visible, repeatable screen position."""
    x = 420 + (step_number * 131 % 1050)
    y = 260 + (step_number * 73 % 560)
    page.evaluate(
        """({x, y}) => {
          const cursor = document.querySelector('#cursor');
          cursor.style.left = `${x}px`;
          cursor.style.top = `${y}px`;
        }""",
        {"x": x, "y": y},
    )
    page.mouse.move(x, y, steps=18)


def source_chapter_steps() -> list[Step]:
    """Display the requested real source files and the documented complexity."""
    base = ROOT / "automata_extensions" / "fa"
    return [
        source_step(
            base / "base.py",
            "ExtendedFA — héritage réel",
            (
                "Ce fichier définit ExtendedFA au-dessus de FA et combine les "
                "quatre mixins du projet. La classe de base ne redéfinit pas "
                "l’initialisation de l’automate. La hiérarchie affichée est "
                "celle du code source actuel."
            ),
        ),
        source_step(
            base / "mixins" / "analyse.py",
            "AnalyseMixin — un parcours documenté",
            (
                "Le mixin expose des parcours génériques du graphe sans "
                "conserver d’état de visite entre les appels. Le DFS itératif "
                "utilise une pile explicite et un ensemble visité. Son "
                "implémentation et son exemple doctest sont visibles ici."
            ),
        ),
        source_step(
            base / "dfa.py",
            "Docstring de minimisation et complexité",
            (
                "La méthode minimize délègue à Hopcroft dans automata-lib. "
                "Sa docstring précise les paramètres, le type retourné, "
                "la complexité et les références. Je fais défiler le code "
                "lentement pour garder ces sections lisibles."
            ),
        ),
    ]


def words_per_chapter(plan: dict[int, list[Step]]) -> int:
    """Count all spoken words in the complete narration."""
    return sum(word_count(step.narration) for steps in plan.values() for step in steps)


def write_outputs(
    plan: dict[int, list[Step]],
    actual_step_seconds: dict[tuple[int, int], float] | None = None,
) -> None:
    """Write exact narration, chapter timestamps, totals, and intro/conclusion."""
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    elapsed = 0.0
    actual_step_seconds = actual_step_seconds or {}
    planned_seconds = sum(
        step.duration_seconds for steps in plan.values() for step in steps
    )
    estimated_seconds = sum(
        actual_step_seconds.get((chapter.number, index), step.duration_seconds)
        for chapter in CHAPTERS
        for index, step in enumerate(plan[chapter.number])
    )
    measured_chapters = sum(
        any(
            (chapter.number, index) in actual_step_seconds
            for index in range(len(plan[chapter.number]))
        )
        for chapter in CHAPTERS
    )
    total_label = (
        "Durée totale mesurée"
        if measured_chapters == len(CHAPTERS)
        else "Durée totale estimée (mesuré + plan)"
    )
    lines = [
        "# Minutage et narration",
        "",
        f"- Mots de narration : **{words_per_chapter(plan)}**",
        f"- Durée planifiée des étapes : **{planned_seconds / 60:.2f} min**",
        f"- {total_label} : **{estimated_seconds / 60:.2f} min**",
        f"- Chapitres mesurés : **{measured_chapters}/{len(CHAPTERS)}**",
        "",
    ]
    if not any(
        (10, index) in actual_step_seconds for index in range(len(plan[10]))
    ):
        lines.extend(
            [
                (
                    "Le chapitre Qualité n’étant pas mesuré, cette estimation "
                    "n’inclut pas encore la durée réelle de ses commandes."
                ),
                "",
            ]
        )
    lines.extend(
        [
            (
                "Les résultats cités dans les étapes d’opération sont lus dans "
                "l’API locale. Les temps d’exécution réels des commandes sont "
                "intégrés aux minutages."
            ),
            "",
            "| Début | Chapitre | Étape | Texte exact à dire |",
            "|---:|---|---|---|",
        ]
    )
    chapter_lines: list[str] = []
    for chapter in CHAPTERS:
        chapter_steps = plan[chapter.number]
        chapter_start = elapsed
        chapter_lines.append(f"{format_clock(chapter_start)} {chapter.title}")
        for index, step in enumerate(chapter_steps):
            spoken_text = step.narration.replace("|", "\\|")
            lines.append(
                f"| {format_clock(elapsed)} | {chapter.number:02d}. "
                f"{chapter.title} | {step.title} | {spoken_text} |"
            )
            elapsed += actual_step_seconds.get(
                (chapter.number, index), step.duration_seconds
            )
        if elapsed - chapter_start < 10:
            raise RuntimeError(
                f"Le chapitre {chapter.number} ne dure pas les 10 secondes requises."
            )
    (VIDEO_DIR / "minutage.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (VIDEO_DIR / "chapitres.txt").write_text(
        "\n".join(chapter_lines) + "\n", encoding="utf-8"
    )
    intro = next(chapter for chapter in CHAPTERS if chapter.number == 1)
    conclusion = next(chapter for chapter in CHAPTERS if chapter.number == 11)
    texts = [
        "# Introduction et conclusion",
        "",
        "## Introduction",
        "",
        intro.intro,
        "",
        "## Conclusion",
        "",
        conclusion.intro,
        "",
    ]
    (VIDEO_DIR / "intro_conclusion.md").write_text("\n".join(texts), encoding="utf-8")


def launch_app() -> tuple[str, subprocess.Popen[str]]:
    """Start the local FastAPI editor on an available loopback port."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.server:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    base_url = f"http://127.0.0.1:{port}"
    for _ in range(150):
        if process.poll() is not None:
            details = process.stderr.read() if process.stderr else ""
            raise RuntimeError(f"Le serveur local s’est arrêté.\n{details}")
        try:
            with urllib.request.urlopen(base_url, timeout=0.5) as response:
                if response.status == 200:
                    return base_url, process
        except (OSError, urllib.error.URLError):
            time.sleep(0.1)
    process.terminate()
    raise RuntimeError("Le serveur local n’a pas démarré en 15 secondes.")


def launch_docs_server() -> tuple[ThreadingHTTPServer, str]:
    """Serve local project files so the real PDF can be shown in the browser."""
    handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(
        *args, directory=str(ROOT), **kwargs
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


def install_browser_checks(page: Page) -> list[str]:
    """Collect browser errors which must fail the current recording."""
    errors: list[str] = []
    page.on(
        "console",
        lambda message: (
            errors.append(f"console: {message.text}")
            if message.type == "error"
            else None
        ),
    )
    page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
    page.on(
        "requestfailed",
        lambda request: errors.append(
            f"requestfailed: {request.method} {request.url} {request.failure}"
        ),
    )
    page.on(
        "response",
        lambda response: (
            errors.append(f"HTTP {response.status}: {response.url}")
            if response.status >= 400
            else None
        ),
    )
    return errors


def record_chapter(
    browser: Browser,
    chapter: Chapter,
    steps: list[Step],
    base_url: str,
    docs_url: str,
    strict_errors: bool = True,
) -> dict[tuple[int, int], float]:
    """Record a chapter in its own viewport and video-enabled browser context."""
    chapter_dir = SEGMENT_DIR / f"chapitre-{chapter.number:02d}"
    chapter_dir.mkdir(parents=True, exist_ok=True)
    context: BrowserContext = browser.new_context(
        viewport={"width": 1920, "height": 1080},
        screen={"width": 1920, "height": 1080},
        record_video_dir=str(chapter_dir),
        record_video_size={"width": 1920, "height": 1080},
    )
    page = context.new_page()
    errors = install_browser_checks(page)
    actual: dict[tuple[int, int], float] = {}
    video_path: Path | None = None
    try:
        for index, step in enumerate(steps):
            started = time.monotonic()
            stage_for_step(
                page,
                chapter,
                step,
                f"{base_url}/",
            )
            smooth_mouse(page, index)
            if step.action is not None:
                step.action(page, base_url)
            remaining = step.duration_seconds - (time.monotonic() - started)
            if remaining > 0:
                page.wait_for_timeout(remaining * 1000)
            actual[(chapter.number, index)] = max(0.0, time.monotonic() - started)
            if strict_errors and errors:
                raise RuntimeError(
                    f"Erreur navigateur au chapitre {chapter.number}: "
                    + "; ".join(errors)
                )
        if strict_errors and errors:
            raise RuntimeError(
                f"Erreurs navigateur au chapitre {chapter.number}: " + "; ".join(errors)
            )
    except (
        OSError,
        PlaywrightError,
        RuntimeError,
        ValueError,
        subprocess.SubprocessError,
    ):
        RECOVERY_DIR.mkdir(parents=True, exist_ok=True)
        screenshot = RECOVERY_DIR / f"chapitre-{chapter.number:02d}.png"
        page.screenshot(path=str(screenshot), full_page=True)
        print(f"Capture de reprise : {screenshot.relative_to(ROOT)}", file=sys.stderr)
        raise
    finally:
        page_video = page.video
        context.close()
        if page_video is not None:
            video_path = Path(page_video.path())
    if video_path is None or not video_path.is_file():
        raise RuntimeError(f"Aucune vidéo produite pour le chapitre {chapter.number}.")
    destination = VIDEO_DIR / f"chapitre-{chapter.number:02d}.webm"
    os.replace(video_path, destination)
    return actual


def assemble_chapters() -> Path:
    """Concatenate all chapter WebM files into the requested MP4 with ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError(
            "ffmpeg est absent du PATH. Sous Windows, installez-le avec "
            "`winget install Gyan.FFmpeg.Shared`, rouvrez le terminal, puis "
            "vérifiez `ffmpeg -version`."
        )
    chapters = [
        VIDEO_DIR / f"chapitre-{chapter.number:02d}.webm" for chapter in CHAPTERS
    ]
    missing = [path for path in chapters if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Chapitres manquants : " + ", ".join(path.name for path in missing)
        )
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    output = VIDEO_DIR / "demo.mp4"
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".txt",
        prefix="ffmpeg-chapitres-",
        dir=VIDEO_DIR,
        delete=False,
    ) as manifest:
        manifest_path = Path(manifest.name)
        for chapter in chapters:
            escaped = str(chapter.resolve()).replace("\\", "/").replace("'", "'\\''")
            manifest.write(f"file '{escaped}'\n")
    try:
        completed = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(manifest_path),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "21",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(output),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    finally:
        manifest_path.unlink(missing_ok=True)
    if completed.returncode != 0:
        raise RuntimeError(f"ffmpeg a échoué : {completed.stderr.strip()}")
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("ffmpeg n’a pas produit docs/video/demo.mp4.")
    return output


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the public command-line options."""
    parser = argparse.ArgumentParser(
        description=(
            "Enregistre la démonstration par chapitres; les commandes en direct "
            "peuvent allonger le total mesuré."
        )
    )
    parser.add_argument(
        "--cible-minutes",
        type=float,
        default=34,
        help=(
            "durée planifiée des étapes, répartie selon les onze chapitres "
            "(défaut : 34 min)"
        ),
    )
    parser.add_argument(
        "--chapitre",
        type=int,
        choices=range(1, 12),
        metavar="N",
        help="n’enregistrer que le chapitre N",
    )
    parser.add_argument(
        "--assembler",
        action="store_true",
        help="concaténer les onze fichiers chapitre-XX.webm dans demo.mp4",
    )
    args = parser.parse_args(argv)
    if args.cible_minutes <= 0 or not math.isfinite(args.cible_minutes):
        parser.error("--cible-minutes doit être un nombre positif et fini.")
    if args.cible_minutes < MINIMUM_PLANNED_MINUTES:
        parser.error(f"La durée prévue minimale est {MINIMUM_PLANNED_MINUTES} minutes.")
    return args


def run(args: argparse.Namespace) -> int:
    """Start services, prepare output, record selected chapters, and report totals."""
    if args.assembler:
        result = assemble_chapters()
        print(f"Vidéo assemblée : {result.relative_to(ROOT)}")
        return 0

    pdf_path = ensure_documentation_pdf()
    base_url, process = launch_app()
    docs_server, docs_url = launch_docs_server()
    actual_times: dict[tuple[int, int], float] = {}
    server_context = Recording(base_url, docs_url, process, docs_server)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=False,
                args=[
                    "--window-position=0,0",
                    "--window-size=1920,1080",
                ],
            )
            preflight = browser.new_page(viewport={"width": 1920, "height": 1080})
            preflight_errors = install_browser_checks(preflight)
            preflight.goto(base_url, wait_until="domcontentloaded")
            operations = catalog_operations(preflight, base_url)
            doc_data = documentation_operation_data()
            operation_steps = chapters_for_catalog(
                operations, base_url, preflight, doc_data
            )
            operation_steps[2].extend(source_chapter_steps())
            operation_steps[3].extend(editor_tour_steps())
            operation_steps[10].extend(quality_steps(docs_url, pdf_path))
            plan = build_plan(operation_steps, args.cible_minutes)
            selected = (
                [chapter for chapter in CHAPTERS if chapter.number == args.chapitre]
                if args.chapitre
                else list(CHAPTERS)
            )
            print(
                f"Durée planifiée des étapes: "
                f"{sum(step.duration_seconds for steps in plan.values() for step in steps) / 60:.2f} min "
                "(hors temps réel des commandes); "
                f"{words_per_chapter(plan)} mots; {len(operations)} opérations."
            )
            if (
                sum(step.duration_seconds for steps in plan.values() for step in steps)
                < MINIMUM_PLANNED_MINUTES * 60
            ):
                raise RuntimeError("La durée calculée est inférieure à 31 minutes.")
            if preflight_errors:
                raise RuntimeError(
                    "Erreur navigateur pendant la préparation: "
                    + "; ".join(preflight_errors)
                )
            preflight.close()
            for chapter in selected:
                actual_times.update(
                    record_chapter(
                        browser,
                        chapter,
                        plan[chapter.number],
                        base_url,
                        docs_url,
                    )
                )
            browser.close()
        write_outputs(plan, actual_times)
        actual_duration = sum(actual_times.values()) / 60
        print(
            f"Enregistrement terminé: {actual_duration:.2f} min mesurées "
            f"sur les chapitres enregistrés."
        )
        print(f"PDF de documentation: {pdf_path.relative_to(ROOT)}")
        if args.chapitre is None:
            print(
                "Assemblez les vidéos avec: python scripts/record_demo.py --assembler"
            )
        return 0
    finally:
        if server_context.docs_server is not None:
            server_context.docs_server.shutdown()
            server_context.docs_server.server_close()
        if server_context.server_process is not None:
            server_context.server_process.terminate()
            try:
                server_context.server_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server_context.server_process.kill()
                server_context.server_process.wait(timeout=5)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    args = parse_args(argv)
    try:
        return run(args)
    except (
        OSError,
        PlaywrightError,
        RuntimeError,
        ValueError,
        subprocess.SubprocessError,
    ) as error:
        print(f"Échec de l’enregistrement: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
