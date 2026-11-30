"""Unit-Tests für Raster und Kalibrierung."""

import math

import pytest

from mapcaster.domain.grid import (
    MAX_CELL_PX,
    MAX_PIXELS_PER_INCH,
    MIN_CELL_PX,
    MIN_PIXELS_PER_INCH,
    GridSpec,
    check_pixels_per_inch,
    pixels_per_inch,
)


def test_lines_without_offset_include_both_edges() -> None:
    grid = GridSpec(100)

    assert grid.vertical_lines(300) == [0, 100, 200, 300]
    assert grid.horizontal_lines(250) == [0, 100, 200]


def test_offset_shifts_lines() -> None:
    grid = GridSpec(100, offset_x=30, offset_y=99)

    assert grid.vertical_lines(300) == [30, 130, 230]
    assert grid.horizontal_lines(300) == [99, 199, 299]


@pytest.mark.parametrize(("offset", "first"), [(130, 30), (-30, 70), (100, 0)])
def test_offset_works_modulo_cell_size(offset: float, first: float) -> None:
    assert GridSpec(100, offset_x=offset).vertical_lines(150)[0] == pytest.approx(first)


def test_fractional_cell_size() -> None:
    lines = GridSpec(70.5).vertical_lines(141)

    assert lines == [0, 70.5, 141]


@pytest.mark.parametrize("cell", [MIN_CELL_PX, 70, MAX_CELL_PX])
def test_accepts_cell_sizes_in_range(cell: float) -> None:
    assert GridSpec(cell).cell_px == cell


@pytest.mark.parametrize("cell", [MIN_CELL_PX - 0.1, 0, -10, MAX_CELL_PX + 1])
def test_rejects_cell_sizes_out_of_range(cell: float) -> None:
    with pytest.raises(ValueError, match="Feldgröße"):
        GridSpec(cell)


@pytest.mark.parametrize(
    ("cell", "ox", "oy"), [(math.nan, 0, 0), (70, math.inf, 0), (70, 0, -math.inf)]
)
def test_rejects_non_finite_values(cell: float, ox: float, oy: float) -> None:
    with pytest.raises(ValueError, match="endliche"):
        GridSpec(cell, ox, oy)


def test_pixels_per_inch_from_measurement() -> None:
    # 1000 px Linie misst 25,4 cm = 10 Zoll -> 100 px pro Zoll.
    assert pixels_per_inch(1000, 25.4) == pytest.approx(100)
    assert pixels_per_inch(800, 50.8) == pytest.approx(40)


@pytest.mark.parametrize(("line", "cm"), [(0, 10), (-5, 10), (1000, 0), (1000, -1)])
def test_pixels_per_inch_rejects_non_positive(line: float, cm: float) -> None:
    with pytest.raises(ValueError, match="positiv"):
        pixels_per_inch(line, cm)


def test_pixels_per_inch_rejects_implausible_result() -> None:
    # 1000 px auf 0,5 cm wären 5080 px pro Zoll: kein Beamer schafft das.
    with pytest.raises(ValueError, match="unplausibel"):
        pixels_per_inch(1000, 0.5)


@pytest.mark.parametrize("value", [MIN_PIXELS_PER_INCH, 96, MAX_PIXELS_PER_INCH])
def test_check_pixels_per_inch_accepts_bounds(value: float) -> None:
    check_pixels_per_inch(value)


@pytest.mark.parametrize("value", [MIN_PIXELS_PER_INCH - 0.01, MAX_PIXELS_PER_INCH + 0.01])
def test_check_pixels_per_inch_rejects_outside(value: float) -> None:
    with pytest.raises(ValueError, match="unplausibel"):
        check_pixels_per_inch(value)
