"""Tests für Token (Figuren)."""

import math
from typing import Any

import pytest

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import (
    MAX_NAME_LENGTH,
    MAX_SIGHT,
    Condition,
    Token,
    TokenKind,
    next_name,
    snap_to_grid,
)

GRID = GridSpec(100)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"token_id": -1}, "negativ"),
        ({"name": "  "}, "Name"),
        ({"name": "x" * (MAX_NAME_LENGTH + 1)}, "Name"),
        ({"size": 1.5}, "Größe"),
        ({"color": "red"}, "Farbe"),
        ({"color": "#C0392B"}, "Farbe"),
        ({"x": math.nan}, "endlichen"),
        ({"y": math.inf}, "endlichen"),
    ],
)
def test_invalid_tokens_are_rejected(changes: dict[str, object], message: str) -> None:
    values: dict[str, object] = {"token_id": 1, "name": "Goblin", "x": 0.0, "y": 0.0}
    values.update(changes)
    with pytest.raises(ValueError, match=message):
        Token(**values)  # type: ignore[arg-type]


def test_radius_follows_grid_and_size() -> None:
    assert Token(1, "Oger", 0, 0, size=2.0).radius(GRID) == 100
    assert Token(1, "Ratte", 0, 0, size=0.5).radius(GridSpec(70)) == 17.5


def test_contains_uses_circle() -> None:
    token = Token(1, "Ork", 100, 100)

    assert token.contains(149, 100, GRID)
    assert not token.contains(140, 140, GRID)  # Ecke des Feldes, außerhalb des Kreises


@pytest.mark.parametrize(
    ("name", "initials"),
    [("Goblin 12", "G12"), ("thorin", "T"), ("  Ork", "O"), ("4", "4")],
)
def test_initials(name: str, initials: str) -> None:
    assert Token(1, name, 0, 0).initials == initials


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Goblin 1", "Goblin 2"),
        ("Goblin 9", "Goblin 10"),
        ("Goblin", "Goblin 2"),
        ("x" * MAX_NAME_LENGTH, "x" * MAX_NAME_LENGTH),
        ("x" * (MAX_NAME_LENGTH - 1) + "9", "x" * (MAX_NAME_LENGTH - 1) + "9"),
    ],
)
def test_next_name(name: str, expected: str) -> None:
    assert next_name(name) == expected


@pytest.mark.parametrize(
    ("size", "point", "expected"),
    [
        (1.0, (123, 178), (150, 150)),  # Feldmitte
        (3.0, (123, 178), (150, 150)),
        (0.5, (10, 10), (50, 50)),
        (2.0, (123, 178), (100, 200)),  # Kreuzung der Linien
        (4.0, (151, 249), (200, 200)),
    ],
)
def test_snap_to_grid(
    size: float, point: tuple[float, float], expected: tuple[float, float]
) -> None:
    assert snap_to_grid(*point, size, GRID) == expected


def test_snap_respects_grid_offset() -> None:
    assert snap_to_grid(123, 178, 1.0, GridSpec(100, 10, 20)) == (160, 170)


@pytest.mark.parametrize("sight", [-1, MAX_SIGHT + 1, True, 1.5])
def test_invalid_sight_is_rejected(sight: Any) -> None:
    with pytest.raises(ValueError, match="Sichtweite"):
        Token(1, "Held", 0, 0, sight=sight)


def test_double_conditions_are_rejected_and_all_have_labels() -> None:
    with pytest.raises(ValueError, match="doppelt"):
        Token(1, "Held", 0, 0, conditions=(Condition.PRONE, Condition.PRONE))
    assert all(condition.label and condition.short for condition in Condition)


@pytest.mark.parametrize("light", [-1, MAX_SIGHT + 1, True, 1.5])
def test_invalid_light_is_rejected(light: Any) -> None:
    with pytest.raises(ValueError, match="Leuchtweite"):
        Token(1, "Fackel", 0, 0, light=light)


def test_big_trap_is_grabbed_only_at_its_marker() -> None:
    grid = GridSpec(100)
    trap = Token(1, "Grube", 500, 500, size=4.0, kind=TokenKind.TRAP)

    # Nur das Warnzeichen (ein Feld, auch als Quadrat) greift die Falle.
    assert trap.contains(548, 548, grid)
    assert not trap.contains(560, 500, grid)
    assert not trap.contains(650, 650, grid)  # auf der Fläche: frei für Pinsel und Figuren
    small = Token(2, "Splitter", 500, 500, size=0.5, kind=TokenKind.TRAP)
    assert small.contains(524, 524, grid)
    assert not small.contains(530, 500, grid)
