"""Tests für die Nebel-Werkzeuge."""

from pathlib import Path

import pytest

from mapcaster.application.fog_tools import (
    DEFAULT_BRUSH_RADIUS,
    MAX_BRUSH_RADIUS,
    MAX_UNDO,
    MIN_BRUSH_RADIUS,
    FogEditor,
    FogTool,
)
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.fog import FogLayer

MAP = BattleMap(source=Path("gruft.png"), width=400, height=300)


@pytest.fixture
def editor() -> tuple[FogEditor, list[float]]:
    editor = FogEditor()
    seen: list[float] = []
    editor.add_listener(lambda fog: seen.append(fog.revealed_fraction()))
    return editor, seen


def test_without_map_everything_is_ignored(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, seen = editor

    fog_editor.brush_at(10, 10)
    fog_editor.apply_rect(0, 0, 10, 10)
    fog_editor.reveal_all()
    fog_editor.hide_all()

    assert fog_editor.fog is None
    assert seen == []


def test_new_map_starts_fogged_and_notifies(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, seen = editor

    fog_editor.start_new_map(MAP)

    assert isinstance(fog_editor.fog, FogLayer)
    assert (fog_editor.fog.map_width, fog_editor.fog.map_height) == (400, 300)
    assert seen == [0.0]


def test_new_map_replaces_old_fog(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, _seen = editor
    fog_editor.start_new_map(MAP)
    fog_editor.reveal_all()

    fog_editor.start_new_map(MAP)

    assert fog_editor.fog is not None
    assert fog_editor.fog.revealed_fraction() == 0.0


def test_defaults() -> None:
    fog_editor = FogEditor()

    assert fog_editor.tool is FogTool.REVEAL_BRUSH
    assert fog_editor.brush_radius == DEFAULT_BRUSH_RADIUS


def test_reveal_brush(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, seen = editor
    fog_editor.start_new_map(MAP)

    fog_editor.brush_at(200, 150)

    assert fog_editor.fog is not None
    assert not fog_editor.fog.is_fogged(200, 150)
    assert len(seen) == 2


def test_hide_brush(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, _seen = editor
    fog_editor.start_new_map(MAP)
    fog_editor.reveal_all()
    fog_editor.tool = FogTool.HIDE_BRUSH

    fog_editor.brush_at(200, 150)

    assert fog_editor.fog is not None
    assert fog_editor.fog.is_fogged(200, 150)
    assert not fog_editor.fog.is_fogged(10, 10)


def test_brush_outside_map_does_not_notify(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, seen = editor
    fog_editor.start_new_map(MAP)

    fog_editor.brush_at(-500, -500)

    assert seen == [0.0]


def test_rect_tools_ignore_brush_and_brush_tools_ignore_rect(
    editor: tuple[FogEditor, list[float]],
) -> None:
    fog_editor, seen = editor
    fog_editor.start_new_map(MAP)

    fog_editor.apply_rect(0, 0, 100, 100)  # Pinsel aktiv: Rechteck ignoriert
    fog_editor.tool = FogTool.REVEAL_RECT
    fog_editor.brush_at(200, 150)  # Rechteck aktiv: Pinsel ignoriert

    assert seen == [0.0]


def test_reveal_and_hide_rect(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, _seen = editor
    fog_editor.start_new_map(MAP)
    fog_editor.tool = FogTool.REVEAL_RECT

    fog_editor.apply_rect(0, 0, 200, 300)
    assert fog_editor.fog is not None
    assert fog_editor.fog.revealed_fraction() == pytest.approx(0.5)

    fog_editor.tool = FogTool.HIDE_RECT
    fog_editor.apply_rect(0, 0, 100, 300)
    assert fog_editor.fog.revealed_fraction() == pytest.approx(0.25)


def test_reveal_all_and_hide_all_notify(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, seen = editor
    fog_editor.start_new_map(MAP)

    fog_editor.reveal_all()
    fog_editor.hide_all()

    assert seen == [0.0, 1.0, 0.0]


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [(-5, MIN_BRUSH_RADIUS), (0, MIN_BRUSH_RADIUS), (123.7, 123), (10**6, MAX_BRUSH_RADIUS)],
)
def test_brush_radius_is_clamped(wanted: float, expected: int) -> None:
    fog_editor = FogEditor()

    fog_editor.brush_radius = wanted  # type: ignore[assignment]

    assert fog_editor.brush_radius == expected


@pytest.mark.parametrize(
    ("tool", "is_brush", "reveals"),
    [
        (FogTool.REVEAL_BRUSH, True, True),
        (FogTool.HIDE_BRUSH, True, False),
        (FogTool.REVEAL_RECT, False, True),
        (FogTool.HIDE_RECT, False, False),
    ],
)
def test_tool_properties(tool: FogTool, is_brush: bool, reveals: bool) -> None:
    assert tool.is_brush is is_brush
    assert tool.reveals is reveals


def test_rect_outside_map_does_not_notify(editor: tuple[FogEditor, list[float]]) -> None:
    fog_editor, seen = editor
    fog_editor.start_new_map(MAP)
    fog_editor.tool = FogTool.REVEAL_RECT

    fog_editor.apply_rect(1000, 1000, 2000, 2000)

    assert seen == [0.0]


# --- Rückgängig -----------------------------------------------------------


def _editor_with_map() -> FogEditor:
    editor = FogEditor()
    editor.start_new_map(BattleMap(Path("karte.png"), 400, 300))
    return editor


def test_undo_takes_back_one_whole_brush_stroke() -> None:
    editor = _editor_with_map()
    assert not editor.can_undo

    editor.begin_stroke()
    editor.brush_at(100, 100)
    editor.brush_at(200, 100)
    editor.begin_stroke()
    editor.brush_at(300, 200)
    assert editor.fog is not None

    assert editor.undo()
    assert editor.fog.is_fogged(300, 200)
    assert not editor.fog.is_fogged(200, 100)  # erster Strich bleibt
    assert editor.undo()
    assert editor.fog.revealed_fraction() == 0.0
    assert not editor.undo()


def test_stroke_outside_map_saves_nothing() -> None:
    editor = _editor_with_map()

    editor.begin_stroke()
    editor.brush_at(-5000, -5000)

    assert not editor.can_undo


def test_rect_and_all_buttons_are_undoable() -> None:
    editor = _editor_with_map()
    assert editor.fog is not None
    editor.tool = FogTool.REVEAL_RECT
    editor.apply_rect(0, 0, 100, 100)
    editor.apply_rect(-50, -50, -10, -10)  # außerhalb: kein Schritt
    editor.reveal_all()
    editor.hide_all()

    editor.undo()
    assert editor.fog.revealed_fraction() == 1.0
    editor.undo()
    assert not editor.fog.is_fogged(50, 50)
    assert editor.fog.is_fogged(200, 200)
    editor.undo()
    assert editor.fog.revealed_fraction() == 0.0
    assert not editor.can_undo


def test_undo_is_limited_and_new_map_or_scene_clears_it() -> None:
    editor = _editor_with_map()
    for _ in range(MAX_UNDO):
        editor.reveal_all()
        editor.hide_all()
    assert len(editor._history) == MAX_UNDO

    editor.start_new_map(BattleMap(Path("karte.png"), 400, 300))
    assert not editor.can_undo
    editor.reveal_all()
    assert editor.fog is not None
    editor.restore(editor.fog.snapshot())
    assert not editor.can_undo


def test_fast_stroke_has_no_gaps_but_new_stroke_starts_fresh() -> None:
    editor = _editor_with_map()
    editor.brush_radius = 10
    assert editor.fog is not None

    editor.begin_stroke()
    editor.brush_at(50, 50)
    editor.brush_at(350, 50)
    editor.begin_stroke()
    editor.brush_at(50, 250)

    assert not any(editor.fog.is_fogged(x, 50) for x in range(50, 351))
    assert editor.fog.is_fogged(200, 150)  # keine Linie zum nächsten Strich
    assert editor.undo()
    assert editor.undo()
    assert editor.fog.revealed_fraction() == 0.0


def test_steps_without_effect_are_not_undoable() -> None:
    editor = _editor_with_map()

    editor.hide_all()
    editor.tool = FogTool.HIDE_RECT
    editor.apply_rect(0, 0, 100, 100)
    editor.tool = FogTool.HIDE_BRUSH
    editor.begin_stroke()
    editor.brush_at(50, 50)

    assert not editor.can_undo


def test_painting_on_after_undo_is_a_step_of_its_own() -> None:
    editor = _editor_with_map()
    assert editor.fog is not None
    editor.begin_stroke()
    editor.brush_at(50, 50)
    editor.undo()

    editor.brush_at(60, 50)

    assert editor.can_undo
    assert editor.undo()
    assert editor.fog.revealed_fraction() == 0.0


def test_undo_without_map() -> None:
    assert not FogEditor().undo()


def test_revealed_areas_are_one_undo_step() -> None:
    editor = _editor_with_map()
    assert editor.fog is not None
    square = [(0.0, 0.0), (50.0, 0.0), (50.0, 50.0), (0.0, 50.0)]
    other = [(100.0, 100.0), (150.0, 100.0), (150.0, 150.0), (100.0, 150.0)]

    editor.reveal_areas([square, other])
    assert not editor.fog.is_fogged(25, 25)
    assert not editor.fog.is_fogged(125, 125)
    editor.reveal_areas([square])  # nichts Neues: kein Schritt
    editor.undo()

    assert editor.fog.revealed_fraction() == 0.0
    assert not editor.can_undo
    FogEditor().reveal_areas([square])  # ohne Karte passiert nichts
