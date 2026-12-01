"""Tests für das Umschalten der Maßeinheiten."""

from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication, QInputDialog
from pytestqt.qtbot import QtBot

from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.token import Token
from mapcaster.domain.units import Units
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.token_dialog import TokenDialog
from mapcaster.units_setup import connect_units


def _start(
    qtbot: QtBot, tmp_path: Path, units: Units = Units.METRIC
) -> tuple[DmWindow, BeamerWindow, SettingsService]:
    dm, beamer = DmWindow(THEMES, DEFAULT_THEME_ID), BeamerWindow()
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    service = SettingsService(
        AppSettings(units=units.value), JsonSettingsRepository(tmp_path / "s.json")
    )
    connect_units(dm, beamer, service)
    return dm, beamer, service


def _choose(dm: DmWindow, units: Units) -> None:
    next(a for a in dm._units_group.actions() if a.data() == units.value).trigger()


def test_switching_changes_everything_shown_and_is_saved(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    dm, beamer, service = _start(qtbot, tmp_path)
    dm.grid_panel.set_calibration(40)
    dm.token_panel.sight_box.setValue(8)
    assert "2,54 cm" in dm.grid_panel.calibration_label.text()
    assert "12 m" in dm.token_panel.sight_box.text()

    _choose(dm, Units.IMPERIAL)

    assert "1 Zoll" in dm.grid_panel.calibration_label.text()
    assert "1 Zoll" in dm.grid_panel.true_scale_action.toolTip()
    assert "40 Fuß" in dm.token_panel.sight_box.text()
    assert beamer.map_view._units is Units.IMPERIAL
    assert service.current.units == "imperial"


def test_saved_units_are_shown_at_start(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    dm, beamer, _service = _start(qtbot, tmp_path, Units.IMPERIAL)

    assert dm.units is Units.IMPERIAL
    assert beamer.map_view._units is Units.IMPERIAL
    checked = [a.data() for a in dm._units_group.actions() if a.isChecked()]
    assert checked == ["imperial"]


@pytest.mark.parametrize(
    "case", [(Units.METRIC, "Zentimetern", 20.0), (Units.IMPERIAL, "Zoll", 50.8)]
)
def test_calibration_asks_in_the_chosen_unit(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[Units, str, float],
) -> None:
    units, word, expected_cm = case
    dm, _beamer, _service = _start(qtbot, tmp_path, units)
    questions: list[str] = []

    def ask(*args: Any) -> tuple[float, bool]:
        questions.append(args[2])
        return 20.0, True

    monkeypatch.setattr(QInputDialog, "getDouble", ask)

    assert dm.ask_calibration_cm() == pytest.approx(expected_cm)
    assert word in questions[0]


def test_token_dialog_uses_the_units(qtbot: QtBot) -> None:
    dialog = TokenDialog(Token(1, "Held", 0, 0, sight=6), units=Units.IMPERIAL)
    qtbot.addWidget(dialog)

    assert "30 Fuß" in dialog.sight_box.text()


@pytest.mark.parametrize(("units", "error"), [("ellen", ValueError), (5, TypeError)])
def test_invalid_units_in_settings_are_rejected(units: Any, error: type[Exception]) -> None:
    with pytest.raises(error, match=r"units|Maßeinheiten"):
        AppSettings(units=units)
