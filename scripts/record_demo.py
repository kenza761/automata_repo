"""Record the Automata Extensions demonstration as resumable chapter videos."""

from __future__ import annotations

import argparse
import html
import inspect
import json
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
from string import Formatter
from typing import Any

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Locator,
    Page,
    Request,
    expect,
    sync_playwright,
)
from playwright.sync_api import (
    Error as PlaywrightError,
)

ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = ROOT / "docs" / "video"
NARRATION_PATH = VIDEO_DIR / "narration.fr.json"
SEGMENT_DIR = VIDEO_DIR / "chapitres"
RECOVERY_DIR = VIDEO_DIR / "reprise"
WORDS_PER_SECOND = 2.3
MINIMUM_PLANNED_SECONDS = 31 * 60
MAXIMUM_PLANNED_SECONDS = 58 * 60
_RUNTIME_NARRATION_KEYS = frozenset(
    {"nb_tests", "nb_doctests", "couverture", "nb_commits"}
)


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str


@dataclass
class Step:
    title: str
    narration: str
    visual_html: str
    minimum_action_seconds: float = 2.0
    action: Callable[[Page, str], Any] | None = None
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


_CHAPTER_TITLES = {
    1: "Introduction",
    2: "Architecture et code",
    3: "Prise en main de l’éditeur",
    4: "Analyse et structure",
    5: "Relations entre automates",
    6: "Minimisation",
    7: "NFA et opérations",
    8: "Regex et conversions",
    9: "Grammaires et niveau 3",
    10: "Qualité du projet",
    11: "Conclusion",
}


def load_narration() -> dict[str, Any]:
    """Load and validate the single source of spoken French text."""
    data = json.loads(NARRATION_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{NARRATION_PATH} doit contenir un objet JSON.")
    for required in ("ordre_operation", "etapes", "chapitres_operations", "operations"):
        if required not in data:
            raise ValueError(f"Champ requis absent de narration.fr.json : {required}.")
    return data


NARRATION = load_narration()
CHAPTER_NUMBERS = sorted(
    {int(number) for number in NARRATION["chapitres_operations"]}
    | {
        int(match.group(1))
        for key in NARRATION["etapes"]
        if (match := re.match(r"ch(\d{2})_", key))
    }
)
CHAPTERS = tuple(
    Chapter(number, _CHAPTER_TITLES.get(number, f"Chapitre {number:02d}"))
    for number in CHAPTER_NUMBERS
)

_STYLE = """
<style>
  :root { color-scheme: dark; font-family: "Segoe UI", Arial, sans-serif; }
  * { box-sizing: border-box; }
  html, body { width: 100%; height: 100%; margin: 0; overflow: hidden; }
  body { background: #101522; color: #e8edf7; cursor: none; }
  body:not(.show-overlays) #chapter-title,
  body:not(.show-overlays) #stage,
  body:not(.show-overlays) #subtitle { display: none; }
  #editor { position: fixed; inset: 0; width: 100%; height: 100%; border: 0; }
  #chapter-title { position: fixed; z-index: 20; top: 62px; left: 42px;
    padding: 14px 22px; background: #111827ee; border: 1px solid #53627a;
    border-radius: 12px; font-size: 30px; font-weight: 700; pointer-events: none; }
  #stage { position: fixed; z-index: 10; top: 136px; left: 42px; bottom: 188px;
    width: min(990px, 61vw); overflow: hidden; background: #131c2b;
    border: 1px solid #566782; border-radius: 16px; padding: 28px;
    box-shadow: 0 16px 70px #0009; pointer-events: none; }
  body.site-result #stage, body.site-result #chapter-title { display: none; }
  body.compact-stage #stage { height: auto; min-height: 160px; max-height: 360px;
    bottom: auto; }
  #stage h2 { margin: 0 0 18px; font-size: 28px; color: #8bd5ff; }
  #stage .description { font-size: 20px; line-height: 1.45; color: #c8d3e2; }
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
    """Return spoken duration plus the time reserved for the visual action."""
    if minimum_action_seconds < 0:
        raise ValueError("La durée minimale d’action ne peut pas être négative.")
    return word_count(narration) / WORDS_PER_SECOND + minimum_action_seconds


def format_clock(seconds: float) -> str:
    """Format non-negative seconds as YouTube's MM:SS chapter timestamp."""
    whole_seconds = max(0, int(seconds))
    return f"{whole_seconds // 60:02d}:{whole_seconds % 60:02d}"


def make_automaton(kind: str, chapter: int) -> dict[str, Any]:
    """Return the dedicated chapter fixture in editor-document format."""
    if chapter == 3:
        return {
            "type": "DFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "q0", "x": 100, "y": 180},
                {"id": "q1", "x": 360, "y": 100},
                {"id": "q2", "x": 620, "y": 180},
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
    if chapter == 4:
        return {
            "type": "DFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "q0", "x": 100, "y": 180},
                {"id": "q1", "x": 340, "y": 100},
                {"id": "sink", "x": 580, "y": 180},
                {"id": "away", "x": 820, "y": 100},
            ],
            "initial_state": "q0",
            "final_states": ["q1"],
            "transitions": [
                {"source": "q0", "target": "q1", "symbols": ["a"]},
                {"source": "q0", "target": "sink", "symbols": ["b"]},
                {"source": "q1", "target": "q1", "symbols": ["a"]},
                {"source": "q1", "target": "sink", "symbols": ["b"]},
                {"source": "sink", "target": "sink", "symbols": ["a", "b"]},
                {"source": "away", "target": "away", "symbols": ["a", "b"]},
            ],
        }
    if chapter == 5:
        return {
            "type": "DFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "q0", "x": 120, "y": 180},
                {"id": "q1", "x": 380, "y": 180},
            ],
            "initial_state": "q0",
            "final_states": ["q1"],
            "transitions": [
                {"source": "q0", "target": "q1", "symbols": ["a"]},
                {"source": "q0", "target": "q0", "symbols": ["b"]},
                {"source": "q1", "target": "q1", "symbols": ["a"]},
                {"source": "q1", "target": "q0", "symbols": ["b"]},
            ],
        }
    if chapter == 6:
        return {
            "type": "DFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "q0", "x": 100, "y": 180},
                {"id": "q1", "x": 340, "y": 100},
                {"id": "q2", "x": 580, "y": 180},
            ],
            "initial_state": "q0",
            "final_states": ["q1", "q2"],
            "transitions": [
                {"source": "q0", "target": "q1", "symbols": ["a"]},
                {"source": "q0", "target": "q2", "symbols": ["b"]},
                {"source": "q1", "target": "q1", "symbols": ["a", "b"]},
                {"source": "q2", "target": "q2", "symbols": ["a", "b"]},
            ],
        }
    if chapter == 7:
        return {
            "type": "NFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "n0", "x": 100, "y": 180},
                {"id": "n1", "x": 340, "y": 100},
                {"id": "n2", "x": 580, "y": 180},
            ],
            "initial_state": "n0",
            "final_states": ["n2"],
            "transitions": [
                {"source": "n0", "target": "n1", "symbols": ["ε"]},
                {"source": "n1", "target": "n1", "symbols": ["a"]},
                {"source": "n1", "target": "n2", "symbols": ["b"]},
            ],
        }
    if chapter == 8:
        from app.services import regex_to_dfa_by_derivatives, regex_to_nfa
        from app.editor_format import automaton_to_editor

        automaton = (
            regex_to_nfa("(a|b)*ab", input_symbols=frozenset({"a", "b"}))
            if kind == "NFA"
            else regex_to_dfa_by_derivatives(
                "(a|b)*ab", input_symbols=frozenset({"a", "b"})
            )
        )
        return automaton_to_editor(automaton)
    if chapter == 9:
        return {
            "type": "DFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "q0", "x": 100, "y": 180},
                {"id": "q1", "x": 360, "y": 180},
                {"id": "sink", "x": 620, "y": 180},
            ],
            "initial_state": "q0",
            "final_states": ["q1"],
            "transitions": [
                {"source": "q0", "target": "q0", "symbols": ["a"]},
                {"source": "q0", "target": "q1", "symbols": ["b"]},
                {"source": "q1", "target": "sink", "symbols": ["a", "b"]},
                {"source": "sink", "target": "sink", "symbols": ["a", "b"]},
            ],
        }
    raise ValueError(f"Aucune fixture n’est définie pour le chapitre {chapter:02d}.")


def other_automaton(kind: str, chapter: int) -> dict[str, Any]:
    """Return the companion automaton for the chapter's two-machine examples."""
    if chapter == 5:
        return {
            "type": "DFA",
            "input_symbols": ["a", "b"],
            "states": [
                {"id": "r0", "x": 100, "y": 180},
                {"id": "r1", "x": 360, "y": 180},
            ],
            "initial_state": "r0",
            "final_states": ["r1"],
            "transitions": [
                {"source": "r0", "target": "r0", "symbols": ["a"]},
                {"source": "r0", "target": "r1", "symbols": ["b"]},
                {"source": "r1", "target": "r0", "symbols": ["a"]},
                {"source": "r1", "target": "r1", "symbols": ["b"]},
            ],
        }
    return make_automaton(kind, chapter)


def operation_payload(spec: dict[str, Any], chapter: int) -> dict[str, Any]:
    """Build deterministic inputs using the fixture assigned to a chapter."""
    allowed_types = spec["automaton_types"]
    if chapter == 7:
        kind = "NFA"
    elif chapter == 8 and spec["key"] == "nfa_to_dfa":
        kind = "NFA"
    else:
        kind = "DFA" if "DFA" in allowed_types else allowed_types[0]
    automaton = make_automaton(kind, chapter)
    parameters: dict[str, Any] = {}
    argument = spec["argument_type"]
    state_ids = [state["id"] for state in automaton["states"]]
    if argument in {"optional_state", "state"}:
        parameters["state"] = state_ids[0]
    elif argument == "state_pair":
        parameters.update(first_state=state_ids[0], second_state=state_ids[-1])
    elif argument == "states":
        parameters["states"] = state_ids
    elif argument == "trap_state":
        parameters["trap_state"] = "new_sink"
    elif argument in {"word", "grammar_word"}:
        parameters["word"] = "ab" if chapter != 9 else "aab"
    elif argument == "product":
        parameters["predicate"] = "intersection"
    elif argument == "regex":
        parameters.update(regex="(a|b)*ab", input_symbols=["a", "b"])
    elif argument == "grammar":
        parameters["grammar"] = "S -> aS | b"
    second = (
        other_automaton(kind, chapter)
        if argument in {"other", "product"}
        else None
    )
    return {
        "operation": spec["key"],
        "automaton": automaton,
        "parameters": parameters,
        **({"other": second} if second is not None else {}),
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


def catalog_operations(page: Page | None = None, base_url: str = "") -> list[dict[str, Any]]:
    """Read the actual API catalog or its service definitions without a browser."""
    if page is None:
        from app.services import OPERATION_CATALOG

        operations = [
            {
                "family": spec.family,
                "key": spec.key,
                "label": spec.label,
                "explanation": spec.explanation,
                "argument_type": spec.argument,
                "automaton_types": [
                    automaton_type.__name__.removeprefix("Extended")
                    for automaton_type in spec.automaton_types
                ],
                "method": spec.method,
                "executor": spec.executor,
            }
            for spec in OPERATION_CATALOG
        ]
    else:
        catalog = request_json(page, f"{base_url}/api/catalog")
        operations = [
            {"family": family["name"], **operation}
            for family in catalog["families"]
            for operation in family["operations"]
        ]
        from app.services import OPERATION_CATALOG

        service_specs = {spec.key: spec for spec in OPERATION_CATALOG}
        for operation in operations:
            service_spec = service_specs[operation["key"]]
            operation["method"] = service_spec.method
            operation["executor"] = service_spec.executor
    if len(operations) != len({operation["key"] for operation in operations}):
        raise RuntimeError("Le catalogue contient des identifiants dupliqués.")
    return operations


def result_value(result: dict[str, Any], operation_key: str) -> str:
    """Format the actual API value as requested by the narration placeholders."""
    if result.get("automaton") is not None:
        return f"un automate de {len(result['automaton']['states'])} états"
    value = result.get("value")
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str):
        return value or "ε"
    if value is None:
        if operation_key == "counterexample":
            return "aucun contre-exemple"
        if operation_key == "to_regular_grammar":
            return result.get("text", "")
        raise RuntimeError(
            f"L’API n’a pas produit de valeur exploitable pour {operation_key}."
        )
    raise RuntimeError(f"Type de résultat API non pris en charge : {type(value).__name__}.")


def resolve_narration(
    text: str,
    operation: dict[str, Any] | None = None,
    payload: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    runtime_values: dict[str, str] | None = None,
) -> str:
    """Resolve every narration placeholder from API values or measured output."""
    values = dict(runtime_values or {})
    if operation is not None and payload is not None and result is not None:
        values.update(
            resultat=result_value(result, operation["key"]),
            avant=str(len(payload["automaton"]["states"])),
            apres=str(
                len(result["automaton"]["states"])
                if result.get("automaton") is not None
                else len(payload["automaton"]["states"])
            ),
            mot=str(payload.get("parameters", {}).get("word", "ab") or "ε"),
            etat=str(
                payload.get("parameters", {}).get("state")
                or payload.get("parameters", {}).get("first_state")
                or payload["automaton"]["initial_state"]
            ),
        )
    placeholder_names = {
        field_name for _, field_name, _, _ in Formatter().parse(text) if field_name
    }
    missing = sorted(placeholder_names - values.keys())
    if missing:
        raise RuntimeError(
            "Placeholders de narration non résolus: "
            + ", ".join("{" + name + "}" for name in missing)
        )
    try:
        return text.format_map(values)
    except (KeyError, ValueError) as error:
        raise RuntimeError(f"Impossible de résoudre la narration « {text} »: {error}") from error


def _unresolved_runtime_placeholders(
    text: str, runtime_values: dict[str, str]
) -> set[str]:
    """Find runtime-only placeholders without parsing braces in inserted results."""
    return {
        field_name
        for _, field_name, _, _ in Formatter().parse(text)
        if field_name in _RUNTIME_NARRATION_KEYS
        and field_name not in runtime_values
    }


def complexity_docstring(operation: dict[str, Any]) -> str:
    """Read the Complexity section from the method or function docstring."""
    from app import services
    from app.services import OPERATION_CATALOG

    spec = next(item for item in OPERATION_CATALOG if item.key == operation["key"])
    target: Any = None
    if spec.method:
        target = getattr(spec.automaton_types[0], spec.method, None)
    elif spec.executor == "from_regex":
        from automata_extensions import ExtendedNFA

        target = ExtendedNFA.from_regex
    elif spec.executor == "from_regular_grammar":
        from automata_extensions import ExtendedNFA

        target = ExtendedNFA.from_regular_grammar
    elif spec.executor == "derivation_trees":
        from automata_extensions.fa.mixins.grammaire import RegularGrammar

        target = RegularGrammar.derivation_trees
    elif spec.executor:
        target = getattr(services, spec.executor, None)
    doc = inspect.getdoc(target) if target is not None else None
    if not doc:
        return "docstring ou section Complexity absente"
    match = re.search(
        r"(?ms)^Complexity\s*\n[-]+\s*\n(.*?)(?=^[A-Z][A-Za-z ]*\s*\n[-]+\s*$|\Z)",
        doc,
    )
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else "section Complexity absente"


def verify_catalog(operations: list[dict[str, Any]]) -> dict[str, int]:
    """Require every site operation to occur exactly once in the JSON chapters."""
    catalog_keys = [operation["key"] for operation in operations]
    chapter_keys = [
        key
        for chapter_operations in NARRATION["chapitres_operations"].values()
        for key in chapter_operations
    ]
    missing_entries = sorted(set(catalog_keys) - set(NARRATION["operations"]))
    missing_chapters = sorted(set(catalog_keys) - set(chapter_keys))
    duplicate_chapters = sorted(
        key for key in set(chapter_keys) if chapter_keys.count(key) > 1
    )
    unknown_entries = sorted(set(NARRATION["operations"]) - set(catalog_keys))
    if missing_entries or missing_chapters or duplicate_chapters or unknown_entries:
        raise RuntimeError(
            "Catalogue narration incohérent : "
            f"entrées manquantes={missing_entries}, chapitres manquants={missing_chapters}, "
            f"doublons={duplicate_chapters}, clés inconnues={unknown_entries}."
        )
    required_order = ["idee", "commentaire", "complexite"]
    for key in catalog_keys:
        entry = NARRATION["operations"][key]
        missing_fields = [field for field in required_order if field not in entry]
        if missing_fields:
            raise RuntimeError(
                f"Entrée narration « {key} » sans les champs {missing_fields}."
            )
        unknown_placeholders = {
            field_name
            for value in entry.values()
            if isinstance(value, str)
            for _, field_name, _, _ in Formatter().parse(value)
            if field_name and "{" + field_name + "}" not in NARRATION["placeholders"]
        }
        if unknown_placeholders:
            raise RuntimeError(
                f"Placeholders inconnus pour « {key} » : "
                + ", ".join(sorted(unknown_placeholders))
            )
    declared_placeholders = set(NARRATION["placeholders"])
    for key, text in NARRATION["etapes"].items():
        unknown_placeholders = {
            "{" + field_name + "}"
            for _, field_name, _, _ in Formatter().parse(text)
            if field_name and "{" + field_name + "}" not in declared_placeholders
        }
        if unknown_placeholders:
            raise RuntimeError(
                f"Placeholders inconnus pour l’étape « {key} » : "
                + ", ".join(sorted(unknown_placeholders))
            )
    return {
        key: int(chapter)
        for chapter, keys in NARRATION["chapitres_operations"].items()
        for key in keys
    }


def editor_text(result: dict[str, Any], operation_key: str) -> str:
    """Return the human-readable text used by the site's own result panel."""
    value = result.get("value")
    if isinstance(value, bool):
        if operation_key == "accepts":
            return "Le mot est accepté." if value else "Le mot est refusé."
        return "Oui." if value else "Non."
    return result.get("text", "")


def install_editor_document(
    editor: Any, document: dict[str, Any]
) -> tuple[int, str]:
    """Open an editor fixture through the site's real document import control."""
    tabs = editor.locator("#tabs button")
    previous_count = tabs.count()
    tabs.nth(previous_count - 1).click()
    name = f"chapter-{previous_count}.json"
    editor.locator("#open-file").set_input_files(
        {
            "name": name,
            "mimeType": "application/json",
            "buffer": json.dumps(document, ensure_ascii=False).encode("utf-8"),
        }
    )
    tabs.nth(previous_count).wait_for(state="visible")
    return previous_count, name


def run_site_operation(
    page: Page,
    operation: dict[str, Any],
    payload: dict[str, Any],
    expected: dict[str, Any],
    preserve_editor: bool = False,
) -> None:
    """Execute an operation through the editor and display its own result panel."""
    if not preserve_editor:
        page.locator("#editor").evaluate("(frame) => { frame.src = frame.src; }")
        page.frame_locator("#editor").locator("#help-card").wait_for(state="attached")
    editor = page.frame_locator("#editor")
    second_name = ""
    if not preserve_editor:
        first_tab, _ = install_editor_document(editor, payload["automaton"])
        if "other" in payload:
            _second_tab, second_name = install_editor_document(editor, payload["other"])
            second_name = second_name.removesuffix(".json")
            editor.locator("#tabs button").nth(first_tab).click()
    editor.locator("#all-operations-button").click()
    editor.locator("#command-search").fill(operation["key"])
    choice = editor.locator(
        f'.operation-option[data-operation-key="{operation["key"]}"]'
    )
    choice.wait_for(state="visible")
    choice.click()
    parameters = payload.get("parameters", {})
    argument = operation["argument_type"]
    fields = {
        "word": "argument-word",
        "grammar_word": "argument-word",
        "trap_state": "argument-trap-state",
        "regex": "argument-regex",
        "grammar": "argument-grammar",
    }
    for key, element_id in fields.items():
        if key in parameters:
            editor.locator(f"#{element_id}").fill(str(parameters[key]))
    if argument in {"optional_state", "state"}:
        editor.locator("#argument-state").select_option(str(parameters["state"]))
    elif argument == "state_pair":
        editor.locator("#argument-first-state").select_option(
            str(parameters["first_state"])
        )
        editor.locator("#argument-second-state").select_option(
            str(parameters["second_state"])
        )
    elif argument == "states":
        editor.locator("#argument-states").select_option(parameters["states"])
    elif argument in {"other", "product"}:
        editor.locator("#argument-other").select_option(label=second_name)
        if argument == "product":
            editor.locator("#argument-predicate").select_option(
                parameters["predicate"]
            )
    elif argument == "regex":
        editor.locator("#argument-alphabet").fill(
            ", ".join(parameters["input_symbols"])
        )
    editor.locator("#operation-run").click()
    editor.locator("#operation-result").wait_for(state="visible", timeout=15_000)
    error = editor.locator("#operation-error")
    if not error.is_hidden():
        raise RuntimeError(
            f"Opération {operation['key']} dans l’éditeur: {error.inner_text()}"
        )
    observed = editor.locator("#operation-text").inner_text()
    expected_text = editor_text(expected, operation["key"])
    if observed != expected_text:
        raise RuntimeError(
            f"Résultat UI différent de l’API pour {operation['key']}: "
            f"{observed!r} != {expected_text!r}."
        )
    for image_id in ("operation-before-image", "operation-result-image"):
        image = editor.locator(f"#{image_id}")
        image.wait_for(state="visible")
        if not image.get_attribute("src"):
            raise RuntimeError(f"L’image {image_id} du résultat est vide.")


def operation_steps(
    operation: dict[str, Any],
    chapter: int,
    page: Page | None,
    base_url: str,
) -> list[Step]:
    """Create one operation's steps in the JSON-defined order."""
    entry = NARRATION["operations"][operation["key"]]
    payload = operation_payload(operation, chapter)
    if page is None:
        from app.server import execute as execute_api

        result = execute_api(payload)
    else:
        result = request_json(page, f"{base_url}/api/execute", payload)
    output: list[Step] = []
    for field in NARRATION["ordre_operation"]:
        if field == "demonstration":
            action = (
                None
                if page is None
                else lambda current_page, _url, op=operation, body=payload, expected=result, keep=chapter == 3: run_site_operation(
                    current_page, op, body, expected, preserve_editor=keep
                )
            )
            output.append(
                Step(
                    f"{operation['key']} — demonstration",
                    "",
                    "",
                    4,
                    action,
                )
            )
            continue
        if field not in entry:
            continue
        narration = (
            entry[field]
            if result is None
            else resolve_narration(entry[field], operation, payload, result)
        )
        output.append(
            Step(
                f"{operation['key']} — {field}",
                narration,
                (
                    f"<h2>{html.escape(operation['label'])}</h2>"
                    if field == "idee"
                    else ""
                ),
                1,
            )
        )
    return output


def chapters_for_catalog(
    operations: list[dict[str, Any]],
    base_url: str,
    docs_url: str,
    page: Page | None,
) -> dict[int, list[Step]]:
    """Build chapter plans from the JSON steps and catalog operation lists."""
    chapter_by_operation = verify_catalog(operations)
    output = {chapter.number: [] for chapter in CHAPTERS}
    catalog_by_key = {operation["key"]: operation for operation in operations}
    for chapter in CHAPTERS:
        special_keys = [
            key
            for key in NARRATION["etapes"]
            if key.startswith(f"ch{chapter.number:02d}_")
        ]
        operation_keys = NARRATION["chapitres_operations"].get(
            f"{chapter.number:02d}", []
        )
        palette_step = "ch03_palette"
        for key in special_keys:
            if chapter.number == 3 and key == palette_step:
                continue
            output[chapter.number].append(
                special_step(key, NARRATION["etapes"][key], page, docs_url)
            )
        for key in operation_keys:
            if chapter_by_operation[key] != chapter.number:
                raise RuntimeError(f"Chapitre incohérent pour l’opération {key}.")
            output[chapter.number].extend(
                operation_steps(catalog_by_key[key], chapter.number, page, base_url)
            )
        if chapter.number == 3 and palette_step in NARRATION["etapes"]:
            output[chapter.number].append(
                special_step(
                    palette_step,
                    NARRATION["etapes"][palette_step],
                    page,
                    docs_url,
                )
            )
    return output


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


def special_visual(key: str, docs_url: str) -> str:
    """Display a special step's real project file or terminal, when applicable."""
    source_files = {
        "ch02_extendedfa": ROOT / "automata_extensions" / "fa" / "base.py",
        "ch02_mixin": ROOT
        / "automata_extensions"
        / "fa"
        / "mixins"
        / "analyse.py",
        "ch02_immuable": ROOT / "automata_extensions" / "fa" / "dfa.py",
    }
    if key in source_files:
        path = source_files[key]
        source = path.read_text(encoding="utf-8")
        return (
            f"<h2>{html.escape(path.name)}</h2>"
            f'<div class="description">{html.escape(path.relative_to(ROOT).as_posix())}</div>'
            f'<div id="source-pane"><pre>{html.escape(source)}</pre></div>'
        )
    file_paths = {
        "ch10_readme": ROOT / "README.md",
        "ch10_licence": ROOT / "LICENSE",
        "ch10_notice": ROOT / "NOTICE",
    }
    if key in file_paths:
        path = file_paths[key]
        if key == "ch10_licence":
            notice = (ROOT / "NOTICE").read_text(
                encoding="utf-8", errors="replace"
            )
            content = (
                path.read_text(encoding="utf-8", errors="replace")
                + "\n\n--- NOTICE ---\n"
                + notice
            )
        else:
            content = path.read_text(encoding="utf-8", errors="replace")
        return (
            f"<h2>{html.escape(path.name)}</h2>"
            f'<div id="source-pane"><pre>{html.escape(content[:6000])}</pre></div>'
        )
    if key.startswith("ch10_") and key in {
        "ch10_pytest",
        "ch10_doctests",
        "ch10_couverture",
        "ch10_git",
    }:
        return '<h2>Terminal</h2><div id="terminal"></div>'
    if key == "ch10_pdf":
        return (
            '<h2>Documentation PDF</h2><iframe title="Documentation PDF" '
            f'src="{html.escape(docs_url)}/docs/documentation.pdf"></iframe>'
        )
    return f"<h2>{html.escape(key)}</h2>"


def special_action(
    key: str, page: Page, base_url: str
) -> dict[str, str] | None:
    """Run the visible interaction assigned to a JSON special-step key."""
    editor = page.frame_locator("#editor")
    if key == "ch03_dessin_etats":
        help_close = editor.locator("#help-close")
        if help_close.is_visible():
            help_close.click()
        canvas = editor.locator("#cy")
        editor.locator("#tool-state").click()
        points = {"q0": (330, 330), "q1": (690, 230), "q2": (1050, 330)}
        for _state, point in points.items():
            canvas.click(position={"x": point[0], "y": point[1]})
        return None
    if key == "ch03_dessin_initial_final":
        editor.locator("#tool-select").click()
        canvas = editor.locator("#cy")
        _click_canvas_state(canvas, "q2", double_click=True)
        editor.locator("#state-dialog").wait_for(state="visible")
        editor.locator("#state-initial").uncheck()
        editor.locator("#state-final").check()
        editor.locator('#state-form button[type="submit"]').click()
        return None
    if key in {"ch03_dessin_fleches", "ch03_dessin_boucles"}:
        canvas = editor.locator("#cy")
        edges = (
            (
                ("q0", "q1", "a"),
                ("q1", "q2", "b"),
                ("q2", "q1", "a"),
                ("q2", "q0", "b"),
            )
            if key == "ch03_dessin_fleches"
            else (("q0", "q0", "b"), ("q1", "q1", "a"))
        )
        editor.locator("#tool-transition").click()
        for source, target, symbol in edges:
            _click_canvas_state(canvas, source)
            _click_canvas_state(canvas, target)
            editor.locator("#transition-dialog").wait_for(state="visible")
            editor.locator("#transition-labels").fill(symbol)
            editor.locator('#transition-form button[type="submit"]').click()
        return None
    if key == "ch03_validation":
        status = editor.locator("#validation-text").inner_text().lower()
        if not any(word in status for word in ("valide", "complet")):
            raise RuntimeError(f"Validation de l’automate dessinée en échec : {status}.")
        return None
    if key == "ch03_test_acceptes":
        for word in ("ab", "bab", "aab", "abab"):
            editor.locator("#word-input").fill(word)
            editor.locator("#run-button").click()
            expect(editor.locator("#run-status")).to_have_text(
                "Accepté", timeout=10_000
            )
        return None
    if key == "ch03_test_refuses":
        for word in ("ba", "abb", ""):
            editor.locator("#word-input").fill(word)
            editor.locator("#run-button").click()
            expect(editor.locator("#run-status")).to_have_text(
                "Refusé", timeout=10_000
            )
        return None
    if key == "ch03_pas_a_pas":
        editor.locator("#word-input").fill("aab")
        editor.locator("#step-button").click()
        for _ in range(3):
            editor.locator("#next-step-button").click()
        expect(editor.locator("#run-status")).to_have_text(
            "Accepté", timeout=10_000
        )
        return None
    if key == "ch03_palette":
        operation = next(
            item for item in catalog_operations(page, base_url)
            if item["key"] == "minimize"
        )
        payload = operation_payload(operation, 3)
        expected = request_json(page, f"{base_url}/api/execute", payload)
        run_site_operation(page, operation, payload, expected, preserve_editor=True)
        return None
    if key in {"ch10_pytest", "ch10_doctests", "ch10_couverture", "ch10_git"}:
        commands = {
            "ch10_pytest": (
                [sys.executable, "-m", "pytest"],
                r"(\d+)\s+passed\b",
                "nb_tests",
            ),
            "ch10_doctests": (
                [sys.executable, "-m", "pytest", "--doctest-modules", "automata_extensions"],
                r"(\d+)\s+passed\b",
                "nb_doctests",
            ),
            "ch10_couverture": (
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "--cov=automata_extensions",
                    "--cov=app",
                    "--cov-report=term",
                ],
                r"TOTAL\s+\d+\s+\d+\s+(\d+%)",
                "couverture",
            ),
            "ch10_git": (
                ["git", "rev-list", "--count", "HEAD"],
                r"^\s*(\d+)\s*$",
                "nb_commits",
            ),
        }
        command, pattern, value_key = commands[key]
        output = run_terminal_command(
            page, subprocess.list2cmdline(command), " ".join(command[1:])
        )
        match = re.search(pattern, output, re.MULTILINE)
        if not match:
            raise RuntimeError(
                f"Impossible de lire {value_key} dans la sortie réelle de la commande."
            )
        return {value_key: match.group(1)}
    return None


def _click_canvas_state(
    canvas: Locator, state_id: str, *, double_click: bool = False
) -> None:
    """Click a state at its current rendered position in the Cytoscape canvas."""
    position = canvas.evaluate(
        """(container, id) => {
          const cy = container._cyreg?.cy;
          if (!cy) throw new Error("Instance Cytoscape introuvable.");
          const node = cy.getElementById(id);
          if (node.empty()) throw new Error(`État introuvable : ${id}.`);
          return node.renderedPosition();
        }""",
        state_id,
    )
    if double_click:
        canvas.dblclick(position=position)
    else:
        canvas.click(position=position)


def _is_expected_extension_abort(url: str, failure: str | None) -> bool:
    """Recognize Chrome's cancelled built-in extension requests."""
    return (
        url.startswith("chrome-extension://")
        and failure is not None
        and "ERR_ABORTED" in failure
    )


def special_step(
    key: str, narration: str, page: Page | None, docs_url: str
) -> Step:
    """Create one special narration step exactly as ordered in the JSON file."""
    action = (
        None
        if page is None
        else lambda current_page, base_url, step_key=key: special_action(
            step_key, current_page, base_url
        )
    )
    visual = special_visual(key, docs_url)
    if key == "ch03_dessin_etats":
        action_seconds = 8
    elif key in {"ch03_dessin_initial_final", "ch03_validation"}:
        action_seconds = 4
    elif key in {"ch03_dessin_fleches", "ch03_dessin_boucles"}:
        action_seconds = 12
    elif key in {"ch03_test_acceptes", "ch03_test_refuses"}:
        action_seconds = 12
    elif key == "ch03_pas_a_pas":
        action_seconds = 10
    elif key == "ch03_palette":
        action_seconds = 8
    else:
        action_seconds = 2
    return Step(key, narration, visual, action_seconds, action)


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


def build_plan(
    operations: list[dict[str, Any]],
    base_url: str = "",
    docs_url: str = "",
    page: Page | None = None,
) -> dict[int, list[Step]]:
    """Build the JSON narration plan and enforce its 31–58 minute budget."""
    result = chapters_for_catalog(operations, base_url, docs_url, page)
    total = sum(step.duration_seconds for steps in result.values() for step in steps)
    if not MINIMUM_PLANNED_SECONDS <= total <= MAXIMUM_PLANNED_SECONDS:
        raise RuntimeError(
            f"Durée prévue {total / 60:.2f} min hors de l’intervalle "
            "autorisé [31 ; 58] minutes."
        )
    return result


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


def stage_html(
    title: str,
    visual_html: str,
    subtitle: str,
    editor_url: str,
    show_text_overlays: bool = False,
) -> str:
    """Create a full-screen demo stage over the real local visual editor."""
    compact_stage = _is_compact_stage(visual_html)
    body_classes = [
        class_name
        for enabled, class_name in (
            (compact_stage, "compact-stage"),
            (show_text_overlays, "show-overlays"),
        )
        if enabled
    ]
    body_class = (
        f' class="{" ".join(body_classes)}"' if body_classes else ""
    )
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{html.escape(title)}</title>{_STYLE}</head><body{body_class}>
      <iframe id="editor" title="Éditeur réel Automata Extensions"
        src="{html.escape(editor_url, quote=True)}"></iframe>
      <div id="chapter-title">{html.escape(title)}</div>
      <main id="stage">{visual_html}</main>
      <div id="subtitle">{html.escape(subtitle)}</div>
      <span id="cursor">➤</span>{_STAGE_SCRIPT}</body></html>"""


def stage_for_step(
    page: Page,
    chapter: Chapter,
    step: Step,
    editor_url: str,
    narration: str,
    show_text_overlays: bool = False,
) -> None:
    """Update chapter, visible action, and exact narration subtitle."""
    content = stage_html(
        f"Chapitre {chapter.number:02d} — {chapter.title}",
        step.visual_html,
        narration,
        editor_url,
        show_text_overlays,
    )
    compact_stage = _is_compact_stage(step.visual_html)
    site_result = not step.visual_html
    if page.locator("#stage").count():
        page.evaluate(
            """({title, visual, narration, siteResult, compactStage}) => {
              document.querySelector('#chapter-title').textContent = title;
              document.querySelector('#stage').innerHTML = visual;
              document.querySelector('#subtitle').textContent = narration;
              document.body.classList.toggle('site-result', siteResult);
              document.body.classList.toggle('compact-stage', compactStage);
            }""",
            {
                "title": f"Chapitre {chapter.number:02d} — {chapter.title}",
                "visual": step.visual_html,
                "narration": narration,
                "siteResult": site_result,
                "compactStage": compact_stage,
            },
        )
    else:
        page.set_content(content, wait_until="domcontentloaded")
        page.evaluate(
            "siteResult => document.body.classList.toggle('site-result', siteResult)",
            site_result,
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
    texts = [
        "# Introduction et conclusion",
        "",
        "## Introduction",
        "",
        *[step.narration for step in plan[1]],
        "",
        "## Conclusion",
        "",
        *[step.narration for step in plan[11]],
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

    def on_request_failed(request: Request) -> None:
        if _is_expected_extension_abort(request.url, request.failure):
            return
        errors.append(
            f"requestfailed: {request.method} {request.url} {request.failure}"
        )

    page.on(
        "console",
        lambda message: (
            errors.append(f"console: {message.text}")
            if message.type == "error"
            else None
        ),
    )
    page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
    page.on("requestfailed", on_request_failed)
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
    show_text_overlays: bool = False,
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
    runtime_values: dict[str, str] = {}
    video_path: Path | None = None
    try:
        for index, step in enumerate(steps):
            started = time.monotonic()
            duration_started = started
            unresolved = _unresolved_runtime_placeholders(
                step.narration, runtime_values
            )
            if unresolved and step.action is None:
                narration = resolve_narration(
                    step.narration, runtime_values=runtime_values
                )
            elif unresolved:
                narration = ""
            else:
                narration = step.narration
            stage_for_step(
                page,
                chapter,
                step,
                f"{base_url}/",
                narration,
                show_text_overlays,
            )
            smooth_mouse(page, index)
            if step.action is not None:
                action_values = step.action(page, base_url)
                if action_values:
                    runtime_values.update(action_values)
                if unresolved:
                    narration = resolve_narration(
                        step.narration, runtime_values=runtime_values
                    )
                page.locator("#subtitle").evaluate(
                    "(element, text) => { element.textContent = text; }",
                    narration,
                )
                step.narration = narration
                step.duration_seconds = step_duration(
                    narration, step.minimum_action_seconds
                )
                if unresolved:
                    duration_started = time.monotonic()
            remaining = step.duration_seconds - (
                time.monotonic() - duration_started
            )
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
        "--dry-run",
        action="store_true",
        help="valider le catalogue et calculer le minutage sans navigateur",
    )
    parser.add_argument(
        "--sous-titres",
        action="store_true",
        help="afficher les sous-titres et les panneaux de texte",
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
    return parser.parse_args(argv)


def dry_run() -> None:
    """Validate JSON coverage and print durations and documented complexities."""
    operations = catalog_operations()
    plan = build_plan(operations)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    total = sum(step.duration_seconds for steps in plan.values() for step in steps)
    print("Durée prévue par chapitre (mots / 2,3 + temps d’action)")
    print("| Chapitre | Mots | Actions (s) | Durée |")
    print("|---|---:|---:|---:|")
    for chapter in CHAPTERS:
        steps = plan[chapter.number]
        words = sum(word_count(step.narration) for step in steps)
        actions = sum(step.minimum_action_seconds for step in steps)
        duration = sum(step.duration_seconds for step in steps)
        print(
            f"| {chapter.number:02d}. {chapter.title} | {words} | "
            f"{actions:.0f} | {format_clock(duration)} |"
        )
    print(
        f"| Total | {words_per_chapter(plan)} | "
        f"{sum(step.minimum_action_seconds for steps in plan.values() for step in steps):.0f} "
        f"| {total / 60:.2f} min |"
    )
    print("\nComplexité dite vs docstring de la méthode")
    print("| Opération | Complexité dite | Docstring |")
    print("|---|---|---|")
    for chapter_number, keys in NARRATION["chapitres_operations"].items():
        for key in keys:
            spoken = NARRATION["operations"][key]["complexite"].replace("|", "\\|")
            documented = complexity_docstring(
                next(operation for operation in operations if operation["key"] == key)
            ).replace("|", "\\|")
            print(f"| `{key}` | {spoken} | {documented} |")


def run(args: argparse.Namespace) -> int:
    """Start services, prepare output, record selected chapters, and report totals."""
    if args.dry_run:
        dry_run()
        return 0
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
            operations = catalog_operations(preflight, base_url)
            plan = build_plan(operations, base_url, docs_url, preflight)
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
                        show_text_overlays=args.sous_titres,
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
