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
