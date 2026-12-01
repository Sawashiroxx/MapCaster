"""Unit-Tests für die Tischansicht (Raster, Maßstab, Ausschnitt)."""

from pathlib import Path

import pytest

from mapcaster.application.table_view import (
    DEFAULT_CELL_PX,
    NotCalibratedError,
    TableState,
    TableView,
)
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec


def _recording(view: TableView) -> list[TableState]:
    seen: list[TableState] = []
    view.add_listener(seen.append)
    return seen


def test_starts_uncalibrated_with_grid_off_and_fit() -> None:
    state = TableView().state

    assert state.grid == GridSpec(DEFAULT_CELL_PX)
    assert state.show_grid is False
    assert state.true_scale is False
    assert state.pixels_per_inch is None
    assert state.beamer_scale is None


def test_rejects_implausible_stored_calibration() -> None:
    with pytest.raises(ValueError, match="unplausibel"):
        TableView(pixels_per_inch=1)


def test_true_scale_needs_calibration() -> None:
    view = TableView()
    seen = _recording(view)

    with pytest.raises(NotCalibratedError):
        view.set_true_scale(True)

    assert view.state.true_scale is False
    assert seen == []


def test_switching_true_scale_off_works_without_calibration() -> None:
    view = TableView()

    view.set_true_scale(False)

    assert view.state.true_scale is False


def test_beamer_scale_is_pixels_per_inch_over_cell_size() -> None:
    view = TableView(pixels_per_inch=40)
    view.set_grid(100, 0, 0)

    view.set_true_scale(True)

    # 100 Kartenpixel pro Feld sollen 40 Beamerpixel (= 1 Zoll) werden.
    assert view.state.beamer_scale == pytest.approx(0.4)


def test_beamer_scale_is_none_when_true_scale_is_off() -> None:
    view = TableView(pixels_per_inch=40)

    assert view.state.beamer_scale is None


def test_new_map_centers_view_and_keeps_grid() -> None:
    view = TableView()
    view.set_grid(70, 5, 10)
    view.set_show_grid(True)
    seen = _recording(view)

    view.start_new_map(BattleMap(Path("a.png"), 2000, 1000))

    assert view.state.center == (1000, 500)
    assert view.state.grid == GridSpec(70, 5, 10)
    assert view.state.show_grid is True
    assert seen == [view.state]


def test_move_center_adds_offset() -> None:
    view = TableView()
    view.start_new_map(BattleMap(Path("a.png"), 2000, 1000))

    view.move_center(-100, 25.5)

    assert view.state.center == (900, 525.5)


def test_center_stays_on_the_map() -> None:
    view = TableView()
    view.start_new_map(BattleMap(Path("a.png"), 2000, 1000))

    view.move_center(99_999, -99_999)
    assert view.state.center == (2000, 0)

    view.restore(GridSpec(100), show_grid=False, true_scale=False, center=(-5, 5000))
    assert view.state.center == (0, 1000)


def test_invalid_grid_changes_nothing() -> None:
    view = TableView()
    seen = _recording(view)

    with pytest.raises(ValueError, match="Feldgröße"):
        view.set_grid(0, 0, 0)

    assert view.state.grid == GridSpec(DEFAULT_CELL_PX)
    assert seen == []


def test_calibration_update_and_validation() -> None:
    view = TableView()
    seen = _recording(view)

    view.set_pixels_per_inch(38.2)
    with pytest.raises(ValueError, match="unplausibel"):
        view.set_pixels_per_inch(99999)

    assert view.state.pixels_per_inch == 38.2
    assert len(seen) == 1


def test_every_change_notifies_listeners() -> None:
    view = TableView(pixels_per_inch=40)
    seen = _recording(view)

    view.set_show_grid(True)
    view.set_grid(50, 0, 0)
    view.set_true_scale(True)
    view.move_center(1, 1)

    assert len(seen) == 4
    assert seen[-1] == view.state


def test_calibrate_from_measurement() -> None:
    view = TableView()
    seen = _recording(view)

    result = view.calibrate(1000, 25.4)

    assert result == pytest.approx(100)
    assert view.state.pixels_per_inch == pytest.approx(100)
    assert len(seen) == 1


def test_calibrate_rejects_implausible_measurement() -> None:
    view = TableView(pixels_per_inch=40)

    with pytest.raises(ValueError, match="unplausibel"):
        view.calibrate(1000, 0.2)

    assert view.state.pixels_per_inch == 40


def test_darkness_is_checked_and_reset_by_a_new_map() -> None:
    view = TableView()
    view.set_darkness(80)
    assert view.state.darkness == 80
    for wrong in (-1, 101):
        with pytest.raises(ValueError, match="Dunkelheit"):
            view.set_darkness(wrong)
    assert view.state.darkness == 80

    view.start_new_map(BattleMap(Path("a.png"), 100, 100))

    assert view.state.darkness == 0
