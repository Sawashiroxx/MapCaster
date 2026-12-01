"""Tests für Flächen und Entfernungen."""

import math

import pytest

from mapcaster.domain.area import CIRCLE_POINTS, Area, AreaShape, snap_to_half_fields
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.units import Units

GRID = GridSpec(100)


def test_distance_counts_diagonals_like_straight_fields() -> None:
    area = Area(AreaShape.MEASURE, 50, 50, 450, 350)

    assert area.fields(GRID) == 4
    assert area.text(GRID, Units.METRIC) == "4 Felder, 6 m"
    assert area.text(GRID, Units.IMPERIAL) == "4 Felder, 20 Fuß"
    assert area.outline(GRID) == ((50, 50), (450, 350))


def test_text_for_one_field_and_half_meters() -> None:
    area = Area(AreaShape.MEASURE, 0, 0, 100, 0)
    assert area.text(GRID, Units.METRIC) == "1 Feld, 1,5 m"
    assert area.text(GRID, Units.IMPERIAL) == "1 Feld, 5 Fuß"


def test_circle_radius_is_rounded_to_fields() -> None:
    outline = Area(AreaShape.CIRCLE, 500, 500, 790, 500).outline(GRID)

    assert len(outline) == CIRCLE_POINTS
    assert all(math.hypot(x - 500, y - 500) == pytest.approx(300) for x, y in outline)


@pytest.mark.parametrize(
    ("shape", "corners"),
    [
        (AreaShape.CONE, [(0, 0), (300, -150), (300, 150)]),
        (AreaShape.LINE, [(0, -50), (300, -50), (300, 50), (0, 50)]),
        (AreaShape.CUBE, [(0, -150), (300, -150), (300, 150), (0, 150)]),
    ],
)
def test_shapes_along_the_drag(shape: AreaShape, corners: list[tuple[float, float]]) -> None:
    outline = Area(shape, 0, 0, 300, 0).outline(GRID)
    assert [pytest.approx(p) for p in corners] == list(outline)

    # Nach unten gezogen: dieselbe Form um 90 Grad gedreht.
    turned = Area(shape, 0, 0, 0, 300).outline(GRID)
    assert [pytest.approx((-y, x)) for x, y in corners] == list(turned)


@pytest.mark.parametrize("shape", [s for s in AreaShape if s is not AreaShape.MEASURE])
def test_too_small_areas_have_no_outline(shape: AreaShape) -> None:
    assert Area(shape, 10, 10, 10, 10).outline(GRID) == ()
    assert Area(shape, 10, 10, 40, 10).outline(GRID) == ()


def test_invalid_numbers_are_rejected() -> None:
    with pytest.raises(ValueError, match="endliche"):
        Area(AreaShape.CIRCLE, math.nan, 0, 1, 1)


def test_snap_to_half_fields() -> None:
    assert snap_to_half_fields(140, 170, GRID) == (150, 150)
    assert snap_to_half_fields(190, 210, GRID) == (200, 200)
    assert snap_to_half_fields(12, 12, GridSpec(100, 10, 10)) == (10, 10)
