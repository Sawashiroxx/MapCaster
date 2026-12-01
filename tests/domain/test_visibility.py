"""Tests für das Sichtpolygon."""

import math
import random

import pytest

from mapcaster.domain.visibility import CIRCLE_RAYS, polygon_contains, visibility_polygon
from mapcaster.domain.wall import Wall


def test_open_field_is_a_circle() -> None:
    polygon = visibility_polygon(0, 0, [], 100)

    assert len(polygon) == CIRCLE_RAYS
    assert all(math.hypot(px, py) == pytest.approx(100) for px, py in polygon)
    assert polygon_contains(polygon, 50, 50)
    assert not polygon_contains(polygon, 90, 90)  # Ecke außerhalb des Kreises


def test_wall_casts_a_shadow() -> None:
    wall = Wall(50, -30, 50, 30)
    polygon = visibility_polygon(0, 0, [wall], 200)

    assert polygon_contains(polygon, 40, 0)  # vor der Wand
    assert not polygon_contains(polygon, 100, 0)  # dahinter im Schatten
    assert not polygon_contains(polygon, 150, 20)
    assert polygon_contains(polygon, 100, 100)  # schräg daneben frei


def test_view_goes_around_the_corner_edge() -> None:
    # Ohne die Strahlen knapp neben der Ecke wäre die Schattenkante ungenau.
    wall = Wall(50, 0, 50, 100)
    polygon = visibility_polygon(0, 0, [wall], 300)

    assert polygon_contains(polygon, 200, -5)
    assert not polygon_contains(polygon, 200, 10)


def test_open_door_lets_sight_through_closed_does_not() -> None:
    closed = Wall(50, -30, 50, 30, door=True)
    opened = Wall(50, -30, 50, 30, door=True, open=True)

    assert not polygon_contains(visibility_polygon(0, 0, [closed], 200), 100, 0)
    assert polygon_contains(visibility_polygon(0, 0, [opened], 200), 100, 0)


def test_walls_out_of_range_are_ignored() -> None:
    far = Wall(500, -30, 500, 30)

    assert len(visibility_polygon(0, 0, [far], 100)) == CIRCLE_RAYS


def test_wall_end_outside_radius_adds_no_corner_rays() -> None:
    long_wall = Wall(50, -500, 50, 500)

    polygon = visibility_polygon(0, 0, [long_wall], 100)

    assert len(polygon) == CIRCLE_RAYS
    assert max(px for px, _ in polygon) == pytest.approx(50)


def test_parallel_wall_does_not_break_rays() -> None:
    # Strahl entlang der Wand (parallel) darf nicht durch null teilen.
    wall = Wall(10, 0, 90, 0)
    polygon = visibility_polygon(0, 0, [wall], 100)

    assert polygon_contains(polygon, 50, 20)


@pytest.mark.parametrize("radius", [0, -5, math.inf, math.nan])
def test_invalid_radius(radius: float) -> None:
    with pytest.raises(ValueError, match="Sichtweite"):
        visibility_polygon(0, 0, [], radius)


def test_polygon_contains_square() -> None:
    square = ((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0))

    assert polygon_contains(square, 5, 5)
    assert not polygon_contains(square, 15, 5)
    assert not polygon_contains(square, 5, -1)


def test_nothing_escapes_through_the_corners_of_a_closed_room() -> None:
    generator = random.Random(5)
    for _ in range(300):
        corners = generator.randint(3, 8)
        cx, cy = generator.uniform(0, 3000), generator.uniform(0, 3000)
        turn = generator.uniform(0, 6)
        points = [
            (
                cx + 300 * math.cos(turn + 2 * math.pi * i / corners),
                cy + 300 * math.sin(turn + 2 * math.pi * i / corners),
            )
            for i in range(corners)
        ]
        walls = [Wall(*points[i], *points[(i + 1) % corners]) for i in range(corners)]
        x, y = cx + generator.uniform(-60, 60), cy + generator.uniform(-60, 60)

        polygon = visibility_polygon(x, y, walls, 2000)

        assert max(math.hypot(px - cx, py - cy) for px, py in polygon) < 300.01
