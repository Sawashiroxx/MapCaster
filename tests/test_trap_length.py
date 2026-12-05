"""Eckige Fallenflächen: Breite nach der Größe, Länge eigens (z. B. 2 x 4 Felder)."""

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QPixmap
from pytestqt.qtbot import QtBot

from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.scene import Scene
from mapcaster.domain.token import Token, TokenKind, snap_to_grid
from mapcaster.persistence.scene_file import load_scene, save_scene
from mapcaster.ui.map_view import MapView
from mapcaster.ui.token_dialog import TokenDialog

GRID = GridSpec(100)
MAP_COLOR = QColor("#3cb44a")
GANG = Token(1, "Speere", 500, 500, 2.0, "#c0392b", kind=TokenKind.TRAP, length=4.0)


def test_length_is_checked_and_snaps_on_its_own() -> None:
    assert GANG.area_length == 4.0
    assert replace(GANG, length=0.0).area_length == 2.0  # quadratisch
    with pytest.raises(ValueError, match="Länge"):
        replace(GANG, length=7.0)
    # Breite 2 (Kreuzung), Länge 3 (Feldmitte).
    assert snap_to_grid(510, 520, 2.0, GRID, 3.0) == (500, 550)


def _table(qtbot: QtBot) -> MapView:
    view = MapView(interactive=False)
    qtbot.addWidget(view)
    view.resize(400, 400)
    pixmap = QPixmap(1000, 1000)
    pixmap.fill(MAP_COLOR)
    view.set_pixmap(pixmap)
    return view


def test_found_trap_covers_its_long_area_and_hidden_one_nothing(qtbot: QtBot) -> None:
    view = _table(qtbot)
    empty = view.grab().toImage()
    view.set_tokens((replace(GANG, hidden=True),), GRID)
    assert view.grab().toImage() == empty  # versteckt: nichts zu sehen
    view.set_tokens((GANG,), GRID)
    image = view.grab().toImage()
    # Karte 500/500 -> Fenster 200/200, 1 Feld = 40 px. 4 Felder hoch: bis 120 px weg.
    assert image.pixelColor(200, 200 + 70) != MAP_COLOR  # 1,75 Felder tiefer: Falle
    assert image.pixelColor(200 + 60, 200) == MAP_COLOR  # 1,5 Felder seitlich: frei
    assert image.pixelColor(200, 200 + 100) == MAP_COLOR  # 2,5 Felder tiefer: frei


def test_length_is_saved_only_when_set(tmp_path: Path) -> None:
    fog = FogLayer(1000, 1000)
    scene = Scene(
        map_path=tmp_path / "k.png",
        map_size=(1000, 1000),
        grid=GRID,
        show_grid=True,
        true_scale=False,
        center=(500, 500),
        fog=fog.snapshot(),
        tokens=(GANG, replace(GANG, token_id=2, length=0.0)),
    )
    save_scene(tmp_path / "a.mcscene", scene)
    text = (tmp_path / "a.mcscene").read_text(encoding="utf-8")
    assert text.count('"length"') == 1
    assert load_scene(tmp_path / "a.mcscene").tokens == scene.tokens


def test_dialog_offers_length_for_traps_only(qtbot: QtBot) -> None:
    trap = TokenDialog(GANG)
    qtbot.addWidget(trap)
    assert trap.length_box.isVisibleTo(trap)
    trap.length_box.setCurrentIndex(trap.length_box.findData(6.0))
    assert trap.values().length == 6.0
    hero = TokenDialog(Token(2, "Ayla", 0, 0))
    qtbot.addWidget(hero)
    assert not hero.length_box.isVisibleTo(hero)
    assert hero.values().length == 0.0
