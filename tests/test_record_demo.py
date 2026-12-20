"""Focused tests for the demo recorder's current CLI and timeline."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.record_demo import (
    CHAPTERS,
    Step,
    build_plan,
    catalog_operations,
    complexity_docstring,
    parse_args,
    resolve_narration,
    stage_html,
    step_duration,
    word_count,
    write_outputs,
)


def test_step_duration_adds_speech_time_and_action_floor() -> None:
    narration = " ".join(["mot"] * 23)

    assert step_duration(narration, 2) == pytest.approx(12)
    assert step_duration("trois mots seulement", 8) == pytest.approx(
        3 / 2.3 + 8
    )
    with pytest.raises(ValueError, match="négative"):
        step_duration("Texte.", -1)


def test_current_catalog_builds_the_eleven_chapter_plan() -> None:
    plan = build_plan(catalog_operations())

    assert list(plan) == list(range(1, 12))
    assert len(CHAPTERS) == 11
    assert sum(step.duration_seconds for steps in plan.values() for step in steps) > 31 * 60


def test_recorder_accepts_a_single_valid_chapter() -> None:
    assert parse_args(["--chapitre", "9"]).chapitre == 9

    with pytest.raises(SystemExit):
        parse_args(["--chapitre", "12"])


def test_catalog_documentation_exposes_algorithm_complexities() -> None:
    assert "O(V + E)" in complexity_docstring({"key": "dfs_iterative"})
    assert "2**V" in complexity_docstring({"key": "determinize"})


def test_counterexample_narration_uses_the_returned_word() -> None:
    operation = {"key": "counterexample"}
    payload = {
        "automaton": {"states": ["q0"], "initial_state": "q0"},
        "parameters": {},
    }

    narration = resolve_narration(
        "Contre-exemple trouvé : {resultat}.",
        operation,
        payload,
        {"value": "ab"},
    )

    assert narration == "Contre-exemple trouvé : ab."


def test_word_count_matches_duration_input() -> None:
    assert word_count("Le résultat réel est lu dans l’API.") == 7


def test_stage_positions_title_and_compacts_narration_cards() -> None:
    card = stage_html("Chapitre", "<h2>Introduction</h2>", "Texte", "http://localhost")
    result = stage_html(
        "Chapitre", '<pre class="result">{}</pre>', "Texte", "http://localhost"
    )

    assert "#chapter-title { position: fixed; z-index: 20; top: 62px;" in card
    assert 'body class="compact-stage"' in card
    assert 'body class="compact-stage"' not in result
    assert "transition: left .35s ease, top .35s ease;" in card


def test_timing_outputs_include_measured_chapter_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("scripts.record_demo.VIDEO_DIR", tmp_path)
    plan = {
        chapter.number: [
            Step("Étape", " ".join(["mot"] * 25), "<h2>Résultat</h2>", 10)
        ]
        for chapter in CHAPTERS
    }

    write_outputs(plan, {(1, 0): 20})

    timing = (tmp_path / "minutage.md").read_text(encoding="utf-8")
    chapter_times = (tmp_path / "chapitres.txt").read_text(encoding="utf-8")
    assert "Chapitres mesurés : **1/11**" in timing
    assert "Durée totale estimée (mesuré + plan)" in timing
    assert "00:20 Architecture et code" in chapter_times
