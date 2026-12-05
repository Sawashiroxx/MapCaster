"""Universal-VTT-Karten (Dungeondraft & Co.): Bild, Raster, Wände, Türen, Lichter."""

import base64
import json
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.persistence.uvtt_file import UvttError, is_uvtt_file, read_uvtt
from mapcaster.ui.dm_window import MAP_FILE_FILTER
from mapcaster.ui.qt_images import QtImageSizeReader

CELL = 50


def _png(width: int = 4 * CELL, height: int = 3 * CELL) -> bytes:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#7a6a55"))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")  # type: ignore[call-overload]  # PySide will Text
    return bytes(data.data())


def _uvtt(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "format": 0.3,
        "resolution": {
            "map_origin": {"x": 1, "y": 1},
            "map_size": {"x": 4, "y": 3},
            "pixels_per_grid": CELL,
        },
        # Ein Raum: oben eine Wand mit drei Ecken, rechts eine geschlossene Tür.
        "line_of_sight": [
            [{"x": 1, "y": 1}, {"x": 5, "y": 1}, {"x": 5, "y": 2}],
            [{"x": 3, "y": 2}, {"x": 3, "y": 2.001}],  # zu kurz: fällt weg
        ],
        "objects_line_of_sight": [[{"x": 2, "y": 3}, {"x": 3, "y": 3}]],
        "portals": [
            {
                "position": {"x": 5, "y": 2.5},
                "bounds": [{"x": 5, "y": 2}, {"x": 5, "y": 3}],
                "rotation": 1.57,
                "closed": True,
                "freestanding": False,
            },
            {"bounds": [{"x": 1, "y": 3}, {"x": 2, "y": 3}], "closed": False},
        ],
        "lights": [
            {"position": {"x": 2, "y": 2}, "range": 4.4, "intensity": 1, "color": "ffeccd8b"},
            {"position": {"x": 3, "y": 2}, "range": 0},
        ],
        "image": base64.b64encode(_png()).decode("ascii"),
    }
    data.update(changes)
    return data


def _write(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_reads_walls_doors_and_lights_in_map_pixels(tmp_path: Path) -> None:
    uvtt = read_uvtt(_write(tmp_path / "gruft.dd2vtt", _uvtt()))
    assert uvtt.cell_px == CELL
    assert uvtt.suffix == ".png"
    plain = [(w.x0, w.y0, w.x1, w.y1) for w in uvtt.walls if not w.door]
    assert plain == [(0, 0, 200, 0), (200, 0, 200, 50), (50, 100, 100, 100)]
    doors = [(w.x0, w.y0, w.x1, w.y1, w.open) for w in uvtt.walls if w.door]
    assert doors == [(200, 50, 200, 100, False), (0, 100, 50, 100, True)]
    assert [(light.x, light.y, light.reach) for light in uvtt.lights] == [(50, 50, 4)]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("kein json", "nicht lesen"),
        ({"format": 0.3}, "Auflösung"),
        (_uvtt(image=""), "Kartenbild fehlt"),
        (_uvtt(image=base64.b64encode(b"GIF89a....").decode()), "weder PNG"),
        (_uvtt(resolution={"pixels_per_grid": 0}), "unplausibel"),
        (_uvtt(line_of_sight=[[{"x": "a", "y": 1}]]), "Zahl erwartet"),
        (_uvtt(portals={"x": 1}), "Liste"),
    ],
)
def test_broken_files_give_a_clear_message(tmp_path: Path, content: object, message: str) -> None:
    path = tmp_path / "kaputt.uvtt"
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        _write(path, content)
    with pytest.raises(UvttError, match=message):
        read_uvtt(path)


def test_file_types_and_dialog_filter() -> None:
    assert is_uvtt_file(Path("a.DD2VTT"))
    assert is_uvtt_file(Path("a.df2vtt"))
    assert not is_uvtt_file(Path("a.png"))
    assert "*.dd2vtt" in MAP_FILE_FILTER
    assert "*.uvtt" in MAP_FILE_FILTER


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def test_opening_a_uvtt_map_brings_grid_walls_doors_and_lights(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = Workspace(autosave_file=tmp_path / "config" / "zuletzt.mcscene")
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    errors: list[str] = []
    monkeypatch.setattr(dm, "show_error", errors.append)
    source = _write(tmp_path / "Gruft.dd2vtt", _uvtt())

    dm.map_file_chosen.emit(str(source))
    assert not errors
    stored = list((tmp_path / "config" / "importe").iterdir())
    assert len(stored) == 1
    assert stored[0].name.startswith("Gruft-")
    assert stored[0].suffix == ".png"
    assert tools.table.state.grid.cell_px == CELL
    assert len(tools.walls.walls) == 5
    (light,) = tools.tokens.tokens
    assert (light.name, light.hidden, light.light) == ("Licht 1", True, 4)
    assert not tools.walls.can_undo  # mitgebracht, nicht gezeichnet
    assert not tools.tokens.undo()

    # Noch einmal öffnen: dasselbe Bild, keine zweite Datei.
    dm.map_file_chosen.emit(str(source))
    assert len(list((tmp_path / "config" / "importe").iterdir())) == 1

    # Kaputte Datei: Meldung, die Karte von eben bleibt.
    dm.map_file_chosen.emit(str(_write(tmp_path / "kaputt.uvtt", {"format": 1})))
    assert "keine gültige Universal-VTT-Karte" in errors[-1]
    assert len(tools.walls.walls) == 5


def test_tolerates_bom_short_portals_and_walls_under_doors(tmp_path: Path) -> None:
    data = _uvtt(
        portals=[
            {"bounds": [{"x": 5, "y": 2}, {"x": 5, "y": 3}], "closed": False},
            {"bounds": []},
            {"bounds": [{"x": 2, "y": 2}]},
        ],
        line_of_sight=[[{"x": 5, "y": 1}, {"x": 5, "y": 2}, {"x": 5, "y": 3}]],
        objects_line_of_sight=[],
    )
    path = tmp_path / "bom.dd2vtt"
    path.write_text("\ufeff" + json.dumps(data), encoding="utf-8")
    uvtt = read_uvtt(path)
    assert [(w.y0, w.y1, w.door) for w in uvtt.walls] == [(0, 50, False), (50, 100, True)]


def test_imported_map_starts_in_fog_and_survives_a_scene(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    tools = Workspace(autosave_file=tmp_path / "config" / "zuletzt.mcscene")
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    dm.map_file_chosen.emit(str(_write(tmp_path / "Gruft.dd2vtt", _uvtt())))
    assert tools.fog.fog is not None
    assert tools.fog.fog.revealed_fraction() == 0.0  # Spieler sehen erst mal nichts
    before = (tools.walls.walls, tools.tokens.tokens, tools.table.state.grid)

    dm.scene_save_chosen.emit(str(tmp_path / "gruft.mcscene"))
    dm.map_file_chosen.emit(str(_write(tmp_path / "Leer.uvtt", _uvtt(lights=[], portals=[]))))
    dm.scene_open_chosen.emit(str(tmp_path / "gruft.mcscene"))
    assert (tools.walls.walls, tools.tokens.tokens, tools.table.state.grid) == before
