"""Focused tests for the demo recorder's timeline and narration."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.record_demo import (
    BASE_SECONDS,
    CHAPTERS,
    MINIMUM_PLANNED_MINUTES,
    Step,
    documentation_operation_data,
    operation_narration,
    parse_args,
    planned_chapter_seconds,
    result_comment,
    stage_html,
    step_duration,
    word_count,
    write_outputs,
)


def test_step_duration_uses_spoken_word_rate_and_action_floor() -> None:
    narration = " ".join(["mot"] * 23)

    assert step_duration(narration, 2) == pytest.approx(11)
    assert step_duration("trois mots seulement", 8) == 8


def test_chapter_targets_sum_to_the_stated_approximate_duration() -> None:
    targets = planned_chapter_seconds(34)

    assert len(targets) == 11
    assert sum(targets.values()) == pytest.approx(34 * 60)
    assert sum(chapter.target_minutes for chapter in CHAPTERS) * 60 == BASE_SECONDS


def test_recorder_keeps_the_minimum_duration_requirement() -> None:
    with pytest.raises(SystemExit) as error:
        parse_args(["--cible-minutes", str(MINIMUM_PLANNED_MINUTES - 1)])

    assert error.value.code == 2


def test_catalog_documentation_provides_algorithm_complexities() -> None:
    docs = documentation_operation_data()

    assert "O(V + E)" in docs["dfs_iterative"]["complexité"]
    assert "sous-ensembles" in docs["determinize"]["principe"]


def test_counterexample_narration_uses_the_actual_returned_word() -> None:
    operation = {
        "key": "counterexample",
        "label": "Contre-exemple",
        "explanation": "Retourne un mot qui distingue les deux langages.",
        "family": "Relations entre deux automates",
    }

    assert result_comment(operation, {"value": "ab"}) == (
        "le contre-exemple réellement renvoyé est « ab »"
    )
    narration = operation_narration(operation, {"value": "ab"}, {})
    assert "« ab »" in narration
    assert "Complexité" in narration
    assert len(narration.split(". ")) >= 3


def test_word_count_matches_duration_input() -> None:
    narration = "Le résultat réel est lu dans l’API."

    assert word_count(narration) == 7


def test_stage_positions_title_below_brand_and_compacts_narration_cards() -> None:
    card = stage_html("Chapitre", "<h2>Introduction</h2>", "Texte", "http://localhost")
    result = stage_html(
        "Chapitre", '<pre class="result">{}</pre>', "Texte", "http://localhost"
    )

    assert "#chapter-title { position: fixed; z-index: 20; top: 62px;" in card
    assert 'body class="compact-stage"' in card
    assert 'body class="compact-stage"' not in result
    assert "transition: left .35s ease, top .35s ease;" in card


def test_timing_outputs_include_measured_action_overruns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("scripts.record_demo.VIDEO_DIR", tmp_path)
    plan = {
        chapter.number: [
            Step("Étape", "Lecture de la sortie.", "<h2>Résultat</h2>", 10)
        ]
        for chapter in CHAPTERS
    }

    write_outputs(plan, {(1, 0): 20})

    timing = (tmp_path / "minutage.md").read_text(encoding="utf-8")
    chapter_times = (tmp_path / "chapitres.txt").read_text(encoding="utf-8")
    assert "Durée planifiée des étapes : **1.83 min**" in timing
    assert "Durée totale estimée (mesuré + plan) : **2.00 min**" in timing
    assert "Chapitres mesurés : **1/11**" in timing
    assert "n’inclut pas encore la durée réelle de ses commandes" in timing
    assert "00:20 Architecture et code" in chapter_times
