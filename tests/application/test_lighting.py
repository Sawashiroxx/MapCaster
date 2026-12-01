"""Tests für die Lichter."""

import pytest

from mapcaster.application.lighting import LightPlan
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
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
