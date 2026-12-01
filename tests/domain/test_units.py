"""Tests für die Maßeinheiten."""

import pytest

from mapcaster.domain.units import Units


def test_distances() -> None:
    assert [Units.METRIC.distance(n) for n in (0, 1, 4)] == ["0 m", "1,5 m", "6 m"]
    assert [Units.IMPERIAL.distance(n) for n in (0, 1, 4)] == ["0 Fuß", "5 Fuß", "20 Fuß"]


@pytest.mark.parametrize("units", Units)
def test_table_lengths_convert_both_ways(units: Units) -> None:
    assert units.to_cm(units.from_cm(62.5)) == pytest.approx(62.5)
    assert units.label
    assert units.short_name
    assert units.field_on_table


def test_one_inch_is_two_and_a_half_centimeters() -> None:
    assert Units.IMPERIAL.to_cm(10) == pytest.approx(25.4)
    assert Units.METRIC.to_cm(10) == 10
