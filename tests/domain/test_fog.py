"""Unit-Tests für den Fog of War."""

import math

import pytest

from mapcaster.domain.battle_map import Rect, fit_into, view_to_map
from mapcaster.domain.fog import FOGGED, MAX_CELLS_PER_SIDE, REVEALED, CellRect, FogLayer


def test_starts_completely_fogged() -> None:
    fog = FogLayer(100, 80)

    assert fog.revealed_fraction() == 0.0
    assert set(fog.cells) == {FOGGED}
    assert len(fog.cells) == fog.columns * fog.rows


def test_small_map_uses_one_pixel_per_cell() -> None:
    fog = FogLayer(1920, 1080)

    assert (fog.cell_size, fog.columns, fog.rows) == (1, 1920, 1080)


def test_large_map_is_capped_and_rounded_up() -> None:
    fog = FogLayer(5000, 3001)

    assert fog.cell_size == 3
    assert fog.columns == math.ceil(5000 / 3)
    assert fog.rows == math.ceil(3001 / 3)
    assert max(fog.columns, fog.rows) <= MAX_CELLS_PER_SIDE


@pytest.mark.parametrize(("width", "height"), [(0, 10), (10, 0), (-1, 5)])
def test_rejects_invalid_size(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="Ungültige Kartengröße"):
        FogLayer(width, height)


def test_reveal_circle_reveals_inside_only() -> None:
    fog = FogLayer(200, 200)

    changed = fog.reveal_circle(100, 100, 20)

    assert changed is not None
    assert not fog.is_fogged(100, 100)
    assert not fog.is_fogged(115, 100)
    assert fog.is_fogged(125, 100)  # außerhalb des Radius
    assert fog.is_fogged(115, 115)  # Ecke des umgebenden Quadrats, nicht im Kreis


def test_circle_area_matches_pi_r_squared() -> None:
    fog = FogLayer(400, 400)

    fog.reveal_circle(200, 200, 50)

    revealed = fog.cells.count(REVEALED)
    assert revealed == pytest.approx(math.pi * 50 * 50, rel=0.02)


def test_hide_circle_puts_fog_back() -> None:
    fog = FogLayer(200, 200)
    fog.reveal_all()

    fog.hide_circle(50, 50, 10)

    assert fog.is_fogged(50, 50)
    assert not fog.is_fogged(150, 150)


def test_circle_at_edge_is_clipped() -> None:
    fog = FogLayer(100, 100)

    changed = fog.reveal_circle(0, 0, 10)

    assert changed == CellRect(0, 0, 10, 10)
    assert not fog.is_fogged(1, 1)


@pytest.mark.parametrize(("x", "y", "radius"), [(-50, -50, 10), (500, 50, 20), (50, 50, 0)])
def test_circle_outside_or_empty_changes_nothing(x: float, y: float, radius: float) -> None:
    fog = FogLayer(100, 100)

    assert fog.reveal_circle(x, y, radius) is None
    assert fog.revealed_fraction() == 0.0


def test_rect_with_reversed_corners() -> None:
    fog = FogLayer(100, 100)

    changed = fog.reveal_rect(60, 40, 20, 10)

    assert changed == CellRect(20, 10, 60, 40)
    assert not fog.is_fogged(20, 10)
    assert not fog.is_fogged(59, 39)
    assert fog.is_fogged(60, 40)
    assert fog.cells.count(REVEALED) == 40 * 30


def test_rect_is_clipped_to_map() -> None:
    fog = FogLayer(50, 50)

    changed = fog.reveal_rect(-10, -10, 1000, 20)

    assert changed == CellRect(0, 0, 50, 20)


def test_rect_outside_changes_nothing() -> None:
    fog = FogLayer(50, 50)

    assert fog.hide_rect(100, 100, 200, 200) is None


def test_hide_rect() -> None:
    fog = FogLayer(50, 50)
    fog.reveal_all()

    fog.hide_rect(0, 0, 10, 10)

    assert fog.cells.count(FOGGED) == 100


def test_reveal_and_hide_all() -> None:
    fog = FogLayer(30, 20)

    fog.reveal_all()
    assert fog.revealed_fraction() == 1.0
    fog.hide_all()
    assert fog.revealed_fraction() == 0.0


def test_outside_map_counts_as_fogged() -> None:
    fog = FogLayer(10, 10)
    fog.reveal_all()

    assert fog.is_fogged(-1, 5)
    assert fog.is_fogged(10, 5)


def test_large_cells_map_coordinates_correctly() -> None:
    fog = FogLayer(6000, 300)  # 3 px pro Zelle

    fog.reveal_rect(3000, 0, 3003, 3)

    assert not fog.is_fogged(3001.5, 1)
    assert fog.is_fogged(2999, 1)
    assert fog.is_fogged(3003, 1)


def test_cells_is_a_copy() -> None:
    fog = FogLayer(10, 10)
    snapshot = fog.cells

    fog.reveal_all()

    assert set(snapshot) == {FOGGED}


def test_view_to_map_is_inverse_of_fit_into() -> None:
    target = fit_into(2000, 1000, Rect(0, 0, 800, 800))  # Karte liegt bei y 200..600

    assert view_to_map(400, 400, target, 2000, 1000) == (1000, 500)
    assert view_to_map(0, 200, target, 2000, 1000) == (0, 0)
    assert view_to_map(800, 600, target, 2000, 1000) == (2000, 1000)
    # Außerhalb der Karte: Koordinaten außerhalb, nicht abgeschnitten.
    assert view_to_map(400, 100, target, 2000, 1000)[1] < 0


@pytest.mark.parametrize("radius", [0.4, 0.6])
def test_tiny_circle_between_cell_centers_changes_nothing(radius: float) -> None:
    # Der Kreis liegt genau auf einer Zellecke und erreicht keine Zellmitte.
    fog = FogLayer(20, 20)

    assert fog.reveal_circle(10, 10, radius) is None
    assert fog.revealed_fraction() == 0.0


def _expected_circle(fog: FogLayer, x: float, y: float, radius: float) -> set[tuple[int, int]]:
    # Referenz zum Nachrechnen: jede Zelle, deren Mitte im Kreis liegt.
    size = fog.cell_size
    return {
        (column, row)
        for row in range(fog.rows)
        for column in range(fog.columns)
        if ((column + 0.5) * size - x) ** 2 + ((row + 0.5) * size - y) ** 2 <= radius**2
    }


def _revealed(fog: FogLayer) -> set[tuple[int, int]]:
    cells = fog.cells
    return {
        (index % fog.columns, index // fog.columns)
        for index, value in enumerate(cells)
        if value == REVEALED
    }


@pytest.mark.parametrize(
    ("x", "y", "radius"),
    [(10.5, 10.5, 2), (10, 10, 3), (7.3, 12.9, 4.6), (0.2, 19.7, 5), (15.5, 3.25, 1.1)],
)
def test_circle_covers_exactly_the_cells_whose_center_is_inside(
    x: float, y: float, radius: float
) -> None:
    fog = FogLayer(20, 20)

    fog.reveal_circle(x, y, radius)

    assert _revealed(fog) == _expected_circle(fog, x, y, radius)


def test_circle_exact_with_large_cells() -> None:
    fog = FogLayer(6000, 60)  # 3 px pro Zelle

    fog.reveal_circle(1000.0, 30.0, 20.0)

    assert _revealed(fog) == _expected_circle(fog, 1000.0, 30.0, 20.0)


def test_view_to_map_respects_horizontal_offset() -> None:
    target = fit_into(1000, 2000, Rect(0, 0, 800, 800))  # Karte liegt bei x 200..600

    assert target.x == 200
    assert view_to_map(200, 0, target, 1000, 2000) == (0, 0)
    assert view_to_map(400, 400, target, 1000, 2000) == (500, 1000)
