"""Tests für die Lichter."""

import dataclasses

import pytest

from mapcaster.application.lighting import LightPlan
from mapcaster.application.sight import seen_areas
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token, TokenKind
from mapcaster.domain.visibility import polygon_contains, visibility_polygon
from mapcaster.domain.wall import Wall

GRID = GridSpec(100)
TORCH = Token(1, "Fackel", 200, 500, hidden=True, light=8)
WALL = Wall(500, 0, 500, 1000)


def test_only_tokens_with_light_shine_and_walls_cast_shadows() -> None:
    (light,) = LightPlan().lights([TORCH, Token(2, "Ork", 800, 500)], (WALL,), GRID)

    assert (light.x, light.y, light.radius) == (200, 500, 800)
    assert polygon_contains(light.outline, 400, 500)
    assert not polygon_contains(light.outline, 700, 500)


def test_only_changed_lights_are_calculated_again(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[float] = []

    def counting(
        x: float, y: float, walls: tuple[Wall, ...], radius: float
    ) -> tuple[tuple[float, float], ...]:
        calls.append(x)
        return visibility_polygon(x, y, walls, radius)

    monkeypatch.setattr("mapcaster.application.lighting.visibility_polygon", counting)
    plan = LightPlan()
    moved = Token(2, "Held", 900, 500, light=4)
    plan.lights([TORCH, Token(2, "Held", 800, 500, light=4)], (WALL,), GRID)
    plan.lights([TORCH, moved], (WALL,), GRID)
    assert calls == [200, 800, 900]

    plan.lights([TORCH, moved], (), GRID)  # andere Wände: alles neu
    assert calls == [200, 800, 900, 200, 900]


@pytest.mark.parametrize("kind", list(TokenKind))
def test_hidden_monsters_and_objects_give_no_light(kind: TokenKind) -> None:
    shown = Token(1, "X", 100, 100, kind=kind, light=3)
    hidden = dataclasses.replace(shown, hidden=True)
    grid = GridSpec(100)

    assert len(LightPlan().lights([shown], (), grid)) == 1
    # Versteckte Figuren leuchten: So ist die Vorlage "Fackel" gemacht.
    assert len(LightPlan().lights([hidden], (), grid)) == (kind is TokenKind.FIGURE)
    assert len(seen_areas([dataclasses.replace(hidden, sight=3)], (), grid)) == (
        kind is TokenKind.FIGURE
    )
