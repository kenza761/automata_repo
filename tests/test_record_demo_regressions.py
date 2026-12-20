"""Regression tests for browser failures in the demo recorder."""

from __future__ import annotations

import subprocess

import pytest
from playwright.sync_api import Page, expect

from scripts.record_demo import (
    CHAPTERS,
    Step,
    _is_expected_extension_abort,
    _unresolved_runtime_placeholders,
    build_plan,
    catalog_operations,
    launch_app,
    special_action,
    stage_for_step,
)


@pytest.mark.parametrize(
    ("url", "failure", "expected"),
    [
        ("chrome-extension://pdf-viewer/page", "net::ERR_ABORTED", True),
        ("http://127.0.0.1/documentation.pdf", "net::ERR_ABORTED", False),
        ("chrome-extension://pdf-viewer/page", "net::ERR_FAILED", False),
    ],
)
def test_only_ignores_aborted_chrome_extension_requests(
    url: str, failure: str | None, expected: bool
) -> None:
    assert _is_expected_extension_abort(url, failure) is expected


def test_result_json_braces_are_not_treated_as_runtime_placeholders() -> None:
    plan = build_plan(catalog_operations())
    narration = next(
        step.narration
        for step in plan[9]
        if step.title == "derivation_trees — commentaire"
    )

    assert '"label": "Q0"' in narration
    assert _unresolved_runtime_placeholders(narration, {}) == set()
    assert _unresolved_runtime_placeholders("Résultat : {nb_tests}.", {}) == {
        "nb_tests"
    }


def test_chapter_three_draws_transitions_after_cytoscape_fits(page: Page) -> None:
    base_url, process = launch_app()
    try:
        page.set_viewport_size({"width": 1920, "height": 1080})
        page.set_default_timeout(2_000)
        step = Step("Dessin", "Création d’un automate.", "<h2>Dessin</h2>")
        stage_for_step(page, CHAPTERS[2], step, f"{base_url}/", "")

        special_action("ch03_dessin_etats", page, base_url)
        special_action("ch03_dessin_initial_final", page, base_url)
        special_action("ch03_dessin_fleches", page, base_url)
        special_action("ch03_dessin_boucles", page, base_url)

        editor = page.frame_locator("#editor")
        expect(editor.locator("#validation-text")).to_contain_text("Valide")
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
