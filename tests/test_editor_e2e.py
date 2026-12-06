"""Playwright end-to-end coverage for the visual editor."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from app.services import OPERATION_CATALOG
from scripts.record_demo import CHAPTERS, editor_tour_steps, stage_for_step

_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def editor_server() -> str:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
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
        cwd=_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=os.environ.copy(),
    )
    try:
        for _ in range(120):
            if process.poll() is not None:
                raise RuntimeError("Le serveur FastAPI s'est arrêté au démarrage.")
            try:
                with urllib.request.urlopen(base_url, timeout=0.5) as response:
                    if response.status == 200:
                        break
            except (OSError, urllib.error.URLError):
                time.sleep(0.1)
        else:
            raise RuntimeError("Le serveur FastAPI n'a pas démarré à temps.")
        yield base_url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@pytest.fixture(autouse=True)
def browser_health(page: Page):
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    failed_responses: list[str] = []
    page.on(
        "console",
        lambda message: console_errors.append(message.text)
        if message.type == "error"
        else None,
    )
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on(
        "requestfailed",
        lambda request: failed_requests.append(
            f"{request.method} {request.url}: {request.failure}"
        ),
    )
    page.on(
        "response",
        lambda response: failed_responses.append(
            f"{response.status} {response.url}"
        )
        if response.status >= 400
        else None,
    )
    yield
    assert not console_errors, console_errors
    assert not page_errors, page_errors
    assert not failed_requests, failed_requests
    assert not failed_responses, failed_responses


def test_demo_editor_tour_targets_the_example_button(
    page: Page, editor_server: str
) -> None:
    page.set_viewport_size({"width": 1920, "height": 1080})
    step = editor_tour_steps()[0]
    stage_for_step(page, CHAPTERS[2], step, f"{editor_server}/")

    assert step.action is not None
    step.action(page, editor_server)

    editor = page.frame_locator("#editor")
    expect(editor.locator("#run-status")).to_have_text("Accepté")
    expect(editor.locator("#operation-result")).to_be_visible()


def _draw_two_states_and_transition(
    page: Page, base_url: str
) -> tuple[dict[str, float], dict[str, float]]:
    page.set_viewport_size({"width": 1360, "height": 900})
    page.goto(base_url, wait_until="domcontentloaded")
    expect(page.locator("#run-status")).to_have_text("Prêt")
    canvas = page.locator("#cy")
    bounds = canvas.bounding_box()
    assert bounds is not None
    first = {"x": bounds["width"] * 0.43, "y": bounds["height"] * 0.52}
    second = {"x": bounds["width"] * 0.68, "y": bounds["height"] * 0.52}

    page.locator("#tool-state").click()
    canvas.click(position=first)
    expect(page.locator("#toast")).to_contain_text("q0 ajouté")
    canvas.click(position=second)
    expect(page.locator("#toast")).to_contain_text("q1 ajouté")

    page.locator("#tool-transition").click()
    canvas.click(position=first)
    canvas.click(position=second)
    expect(page.locator("#transition-dialog")).to_be_visible()
    expect(page.locator("#state-dialog")).to_be_hidden()
    page.locator("#transition-labels").fill("a")
    page.locator("#transition-form button[type=submit]").click()
    expect(page.locator("#toast")).to_contain_text("Transition enregistrée")
    return first, second


def _create_transition(
    page: Page,
    source: dict[str, float],
    target: dict[str, float],
    labels: str,
) -> None:
    canvas = page.locator("#cy")
    page.locator("#tool-transition").click()
    canvas.click(position=source)
    if source == target:
        page.wait_for_timeout(400)
    canvas.click(position=target)
    expect(page.locator("#transition-dialog")).to_be_visible()
    page.locator("#transition-labels").fill(labels)
    page.locator("#transition-form button[type=submit]").click()
    expect(page.locator("#toast")).to_contain_text("Transition enregistrée")


def test_empty_editor_guides_the_first_action(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")

    expect(page.locator("#validation-text")).to_have_text("À construire")
    expect(page.locator("#validation-details")).to_contain_text(
        "Ajoutez un état pour commencer."
    )

    canvas = page.locator("#cy")
    bounds = canvas.bounding_box()
    assert bounds is not None
    page.locator("#tool-state").click()
    canvas.click(position={"x": bounds["width"] * 0.6, "y": bounds["height"] * 0.5})

    expect(page.locator("#toast")).to_contain_text("q0 ajouté")
    expect(page.locator("#validation-text")).to_have_text("Valide")


def test_new_user_can_draw_simulate_and_minimize_dfa(
    page: Page, editor_server: str
) -> None:
    page.set_viewport_size({"width": 1360, "height": 900})
    page.goto(editor_server, wait_until="domcontentloaded")
    canvas = page.locator("#cy")
    bounds = canvas.bounding_box()
    assert bounds is not None
    points = [
        {"x": bounds["width"] * x, "y": bounds["height"] * 0.52}
        for x in (0.35, 0.55, 0.75)
    ]

    page.locator("#tool-state").click()
    for point in points:
        canvas.click(position=point)
    expect(page.locator("#toast")).to_contain_text("q2 ajouté")

    for source, target, symbol in (
        (0, 1, "a"),
        (0, 0, "b"),
        (1, 1, "a"),
        (1, 0, "b"),
        (2, 1, "a"),
        (2, 0, "b"),
    ):
        _create_transition(page, points[source], points[target], symbol)

    page.locator("#tool-select").click()
    canvas.dblclick(position=points[1])
    page.locator("#state-final").check()
    page.locator("#state-form button[type=submit]").click()
    page.locator("#word-input").fill("a")
    page.locator("#run-button").click()
    expect(page.locator("#run-status")).to_have_text("Accepté")

    _choose_operation(page, "minimize")
    page.locator("#operation-run").click()
    expect(page.locator("#operation-error")).to_be_hidden()
    expect(page.locator("#operation-result")).to_be_visible(timeout=10_000)
    expect(page.locator("#operation-text")).to_contain_text("2 état(s)")
    for image_id in ("#operation-before-image", "#operation-result-image"):
        image_source = page.locator(image_id).get_attribute("src")
        assert image_source is not None
        assert image_source.startswith("data:image/svg+xml")

    page.locator("#open-operation-result").click()
    expect(page.locator("#open-count")).to_contain_text("2 ouverts")
    assert len(_saved_document(page)["states"]) == 2


def _saved_document(page: Page) -> dict:
    with page.expect_download() as save_info:
        page.locator("#save-button").click()
    return json.loads(
        Path(save_info.value.path()).read_text(encoding="utf-8")
    )


def test_draw_finalize_simulate_and_export_svg(
    page: Page, editor_server: str
) -> None:
    page_errors: list[str] = []
    external_requests: list[str] = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on(
        "request",
        lambda request: external_requests.append(request.url)
        if not request.url.startswith(editor_server)
        else None,
    )

    _, final_position = _draw_two_states_and_transition(page, editor_server)

    with page.expect_download() as save_info:
        page.locator("#save-button").click()
    saved_file = Path(save_info.value.path())
    saved_document = json.loads(saved_file.read_text(encoding="utf-8"))
    assert [state["id"] for state in saved_document["states"]] == ["q0", "q1"]
    assert saved_document["transitions"] == [
        {"source": "q0", "target": "q1", "symbols": ["a"]}
    ]

    page.locator("#tool-select").click()
    page.locator("#cy").dblclick(position=final_position)
    expect(page.locator("#state-dialog")).to_be_visible()
    page.locator("#state-final").check()
    page.get_by_role("button", name="Enregistrer").last.click()
    expect(page.locator("#validation-text")).to_have_text("1 avertissement")

    page.locator("#word-input").fill("a")
    page.locator("#run-button").click()
    expect(page.locator("#run-status")).to_have_text("Accepté")
    expect(page.locator("#step-count")).to_have_text("1/1")

    bounds = page.locator("#cy").bounding_box()
    assert bounds is not None
    page.locator("#tool-state").click()
    page.locator("#cy").click(
        position={"x": bounds["width"] * 0.9, "y": bounds["height"] * 0.8}
    )
    expect(page.locator("#toast")).to_contain_text("q2 ajouté")
    expect(page.locator("#run-status")).to_have_text("Prêt")

    page.locator("#export-format").select_option("svg")
    with page.expect_download() as export_info:
        page.locator("#export-button").click()
    exported_svg = Path(export_info.value.path()).read_text(encoding="utf-8")
    assert "<svg" in exported_svg
    assert not page_errors
    assert not external_requests


def test_mouse_drawing_history_type_switch_and_json_roundtrip(
    page: Page, editor_server: str
) -> None:
    page.set_viewport_size({"width": 1360, "height": 900})
    page.goto(editor_server, wait_until="domcontentloaded")
    canvas = page.locator("#cy")
    bounds = canvas.bounding_box()
    assert bounds is not None
    points = [
        {"x": bounds["width"] * fraction, "y": bounds["height"] * 0.52}
        for fraction in (0.43, 0.59, 0.75)
    ]

    page.locator("#tool-state").click()
    for point in points:
        canvas.click(position=point)
    expect(page.locator("#toast")).to_contain_text("q2 ajouté")

    _create_transition(page, points[0], points[0], "a")
    _create_transition(page, points[0], points[1], "b")
    _create_transition(page, points[1], points[0], "c")
    _create_transition(page, points[1], points[2], "d")

    page.locator("#tool-select").click()
    canvas.dblclick(position=points[1])
    expect(page.locator("#state-dialog")).to_be_visible()
    page.locator("#state-final").check()
    page.locator("#state-form button[type=submit]").click()

    canvas.click(
        position={"x": bounds["width"] * 0.885, "y": bounds["height"] * 0.5},
        button="right",
    )
    expect(page.locator("#toast")).to_contain_text("Élément supprimé")
    assert [state["id"] for state in _saved_document(page)["states"]] == [
        "q0",
        "q1",
    ]

    page.keyboard.press("Control+z")
    assert [state["id"] for state in _saved_document(page)["states"]] == [
        "q0",
        "q1",
        "q2",
    ]
    page.keyboard.press("Control+y")
    assert [state["id"] for state in _saved_document(page)["states"]] == [
        "q0",
        "q1",
    ]

    page.locator("#type-select").select_option("NFA")
    expect(page.locator("#type-select")).to_have_value("NFA")
    page.locator("#type-select").select_option("GNFA")
    expect(page.locator("#validation-text")).to_contain_text("erreur")
    expect(page.locator("#validation-details")).to_be_visible()
    expect(page.locator("#validation-details")).not_to_be_empty()
    page.locator("#type-select").select_option("NFA")
    expect(page.locator("#validation-text")).to_have_text("Valide")

    original = _saved_document(page)
    with page.expect_download() as save_info:
        page.locator("#save-button").click()
    saved_file = Path(save_info.value.path())
    page.locator("#open-file").set_input_files(str(saved_file))
    expect(page.locator("#open-count")).to_contain_text("2 ouverts")
    reloaded = _saved_document(page)
    assert reloaded["type"] == original["type"] == "NFA"
    assert reloaded["initial_state"] == original["initial_state"]
    assert reloaded["final_states"] == original["final_states"]
    assert reloaded["states"] == original["states"]
    assert reloaded["transitions"] == original["transitions"]
    assert reloaded["input_symbols"] == original["input_symbols"]


def test_corrupt_json_import_shows_a_readable_message(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    page.locator("#open-file").set_input_files(
        {
            "name": "corrompu.json",
            "mimeType": "application/json",
            "buffer": b"{",
        }
    )
    expect(page.locator("#toast")).to_contain_text("JSON")


def test_examples_and_second_automaton_selector(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    page.locator("#examples-button").click()
    expect(page.locator(".example-item")).to_have_count(6)
    page.get_by_role("button", name="NFA — transition epsilon").click()
    expect(page.locator("#open-count")).to_contain_text("2 ouverts")
    expect(page.locator("#second-automaton option")).to_have_count(2)
    expect(page.locator("#validation-text")).to_have_text("Valide")


def _open_example(page: Page, title: str) -> None:
    page.locator("#examples-button").click()
    page.get_by_role("button", name=title).click()


def _choose_operation(page: Page, operation: str) -> None:
    page.locator("#all-operations-button").click()
    search = page.locator("#command-search")
    expect(page.locator(".operation-option").first).to_be_visible()
    search.fill(operation)
    choice = page.locator(
        f'.operation-option[data-operation-key="{operation}"]'
    )
    expect(choice).to_be_visible()
    choice.click()


def test_palette_exposes_every_operation_compatible_with_each_type(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    catalog = page.request.get(f"{editor_server}/api/catalog").json()["families"]
    for automaton_type in ("DFA", "NFA", "GNFA"):
        page.locator("#type-select").select_option(automaton_type)
        page.locator("#all-operations-button").click()
        expect(page.locator(".operation-option").first).to_be_visible()
        actual = set(
            page.locator(".operation-option").evaluate_all(
                "options => options.map(option => option.dataset.operationKey)"
            )
        )
        expected = {
            operation["key"]
            for family in catalog
            for operation in family["operations"]
            if automaton_type in operation["automaton_types"]
        }
        assert actual == expected
        page.locator("#command-close").click()


@pytest.mark.parametrize(
    "spec",
    OPERATION_CATALOG,
    ids=lambda spec: spec.key,
)
def test_every_catalog_operation_executes_from_the_editor(
    page: Page, editor_server: str, spec
) -> None:
    automaton_type = spec.automaton_types[0].__name__.removeprefix("Extended")
    first_example, active_example = {
        "DFA": ("DFA — étoile de a", "DFA — finit par ab"),
        "NFA": ("NFA — a étoile puis b", "NFA — transition epsilon"),
        "GNFA": ("GNFA — le mot a", "GNFA — étoile de a ou b"),
    }[automaton_type]
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, first_example)
    _open_example(page, active_example)
    _choose_operation(page, spec.key)

    if spec.argument == "regex":
        page.locator("#argument-regex").fill("a*")
        page.locator("#argument-alphabet").fill("a,b")
    elif spec.argument in {"grammar_word", "word"}:
        page.locator("#argument-word").fill("ab")

    page.locator("#operation-run").click()

    expect(page.locator("#operation-error")).to_be_hidden()
    expect(page.locator("#operation-result")).to_be_visible(timeout=10_000)
    expect(page.locator("#operation-text")).not_to_be_empty()
    for image_id in ("#operation-before-image", "#operation-result-image"):
        image_source = page.locator(image_id).get_attribute("src")
        assert image_source is not None
        assert image_source.startswith("data:image/svg+xml")


@pytest.mark.parametrize(
    ("family", "operation"),
    (
        ("Analyse", "is_empty"),
        ("Structure", "accessible_states"),
        ("Relations", "is_equivalent"),
        ("Minimisation", "minimize"),
        ("Conversions", "to_regex"),
        ("Regex", "regex_to_nfa"),
        ("Grammaires", "from_regular_grammar"),
        ("Simulation", "accepts"),
    ),
)
def test_workbench_executes_a_catalog_sample_for_each_family(
    page: Page, editor_server: str, family: str, operation: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    if family == "Relations":
        _open_example(page, "DFA — finit par ab")

    _choose_operation(page, operation)
    if family == "Relations":
        expect(page.locator("#argument-other option")).to_have_count(2)
        page.locator("#argument-other").select_option(label="DFA — étoile de a")
    elif family == "Regex":
        page.locator("#argument-regex").fill("a*")
        page.locator("#argument-alphabet").fill("a")
    elif family == "Simulation":
        page.locator("#argument-word").fill("aaa")

    page.locator("#operation-run").click()
    expect(page.locator("#operation-result")).to_be_visible()
    expect(page.locator("#operation-text")).not_to_be_empty()
    assert (
        page.locator("#operation-before-image").get_attribute("src") or ""
    ).startswith("data:image/svg+xml")
    assert (
        page.locator("#operation-result-image").get_attribute("src") or ""
    ).startswith("data:image/svg+xml")
    if operation in {"minimize", "regex_to_nfa", "from_regular_grammar"}:
        expect(page.locator("#open-operation-result")).to_be_visible()
    if operation == "accessible_states":
        image_source = page.locator("#operation-result-image").get_attribute("src")
        assert image_source is not None
        highlighted_svg = page.evaluate(
            "source => decodeURIComponent(source.split(',')[1])", image_source
        )
        assert "gold" in highlighted_svg


def test_compare_shows_empty_counterexample_and_both_automata(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    page.locator("#all-operations-button").click()
    page.locator("#command-close").click()
    page.locator('[data-workbench-tab="grammar"]').click()
    page.locator("#grammar-editor").fill("S -> aS | a")
    page.locator(
        '#workbench-grammar [data-operation-key="from_regular_grammar"]'
    ).click()
    page.locator("#operation-run").click()
    expect(page.locator("#operation-result")).to_be_visible()
    page.locator("#open-operation-result").click()
    expect(page.locator("#open-count")).to_contain_text("3 ouverts")
    page.locator('[data-workbench-tab="compare"]').click()

    page.locator("#compare-run").click()

    expect(page.locator("#compare-result")).to_be_visible()
    expect(page.locator("#compare-text")).to_contain_text("ε (mot vide)")
    assert (
        page.locator("#compare-first-image").get_attribute("src") or ""
    ).startswith("data:image/svg+xml")
    assert (
        page.locator("#compare-second-image").get_attribute("src") or ""
    ).startswith("data:image/svg+xml")


def test_grammar_derivation_displays_an_svg_tree(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    page.locator("#all-operations-button").click()
    page.locator("#command-close").click()
    page.locator('[data-workbench-tab="grammar"]').click()
    page.locator("#grammar-word").fill("a")

    page.locator(
        '#workbench-grammar [data-operation-key="derivation_trees"]'
    ).click()
    page.locator("#operation-run").click()

    expect(page.locator("#operation-result")).to_be_visible(timeout=15_000)
    expect(page.locator(".derivation-tree-svg")).to_be_visible()


@pytest.mark.parametrize(
    "operation",
    (
        "regex_to_nfa",
        "regex_to_dfa_by_derivatives",
        "dfa_to_regex_by_state_elimination",
        "dfa_to_regex_by_arden",
    ),
)
def test_regex_tab_runs_each_conversion(
    page: Page, editor_server: str, operation: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    page.locator("#all-operations-button").click()
    page.locator("#command-close").click()
    page.locator('[data-workbench-tab="regex"]').click()
    page.locator(
        f'#workbench-regex [data-operation-key="{operation}"]'
    ).click()
    if operation in {"regex_to_nfa", "regex_to_dfa_by_derivatives"}:
        page.locator("#argument-regex").fill("a*")
        page.locator("#argument-alphabet").fill("a")

    page.locator("#operation-run").click()

    expect(page.locator("#operation-result")).to_be_visible()
    assert (
        page.locator("#operation-result-image").get_attribute("src") or ""
    ).startswith("data:image/svg+xml")
    if operation in {"regex_to_nfa", "regex_to_dfa_by_derivatives"}:
        expect(page.locator("#open-operation-result")).to_be_visible()


def test_grammar_tab_converts_an_automaton_to_text(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    page.locator("#all-operations-button").click()
    page.locator("#command-close").click()
    page.locator('[data-workbench-tab="grammar"]').click()
    page.locator(
        '#workbench-grammar [data-operation-key="to_regular_grammar"]'
    ).click()

    page.locator("#operation-run").click()

    expect(page.locator("#operation-result")).to_be_visible()
    expect(page.locator("#operation-text")).to_contain_text("Q0")


def test_command_palette_supports_keyboard_selection(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    page.locator("#all-operations-button").click()
    search = page.locator("#command-search")
    search.fill("is_empty")
    search.press("ArrowDown")
    search.press("Enter")

    expect(page.locator("#operation-title")).to_have_text("Langage vide ?")
    expect(page.locator("#workbench-panel")).to_be_visible()


def test_operation_forms_cover_each_catalog_argument_type(
    page: Page, editor_server: str
) -> None:
    page.goto(editor_server, wait_until="domcontentloaded")
    _open_example(page, "DFA — étoile de a")
    controls = {
        "bfs": "#argument-state",
        "is_accessible": "#argument-state",
        "are_states_distinguishable": "#argument-first-state",
        "induced_subautomaton": "#argument-states",
        "complete": "#argument-trap-state",
        "cartesian_product": "#argument-predicate",
        "union": "#argument-other",
        "regex_to_nfa": "#argument-alphabet",
        "from_regular_grammar": "#argument-grammar",
        "derivation_trees": "#argument-word",
        "accepts": "#argument-word",
    }

    for operation, selector in controls.items():
        _choose_operation(page, operation)
        expect(page.locator(selector)).to_be_visible()
