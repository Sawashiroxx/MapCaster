"""UI-Tests: echte Bilddateien lesen, Karte in beiden Fenstern anzeigen, Dateidialog."""

import struct
import zlib
from pathlib import Path

import pytest
from PySide6.QtGui import (
    QAction,
    QColor,
    QImage,
    QImageIOHandler,
    QImageWriter,
    QKeySequence,
    QPixmap,
)
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from mapcaster.application.map_session import MapLoadError
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.battle_map import Rect
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.keystone import Keystone
from mapcaster.domain.token import Token
from mapcaster.domain.wall import Wall
from mapcaster.ui.beamer_window import BACKGROUND_COLOR, BeamerWindow
from mapcaster.ui.dm_window import MAP_FILE_FILTER, DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.map_view import MapView
from mapcaster.ui.qt_images import QtImageSizeReader, load_pixmap

MAP_COLOR = QColor("#3c8f4a")


def _write_image(path: Path, width: int, height: int) -> Path:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    # Ohne Formatangabe wählt Qt das Format anhand der Dateiendung.
    assert image.save(str(path))
    return path


def _pixmap(width: int, height: int) -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill(MAP_COLOR)
    return pixmap


@pytest.mark.parametrize("suffix", ["png", "jpg", "jpeg", "webp"])
def test_reader_reports_real_image_size(qtbot: QtBot, tmp_path: Path, suffix: str) -> None:
    path = _write_image(tmp_path / f"karte.{suffix}", 320, 180)

    assert QtImageSizeReader().read_size(path) == (320, 180)
    assert load_pixmap(path).size().toTuple() == (320, 180)


def test_rotated_photo_reports_size_as_displayed(qtbot: QtBot, tmp_path: Path) -> None:
    # JPG mit EXIF-Drehung um 90°: Größe und Bild müssen gedreht ankommen,
    # sonst passen später Fog-Koordinaten nicht zum angezeigten Bild.
    path = tmp_path / "foto.jpg"
    image = QImage(320, 180, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    writer = QImageWriter(str(path))
    writer.setTransformation(QImageIOHandler.Transformation.TransformationRotate90)
    assert writer.write(image)

    assert QtImageSizeReader().read_size(path) == (180, 320)
    assert load_pixmap(path).size().toTuple() == (180, 320)


FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_exif_rotated_file_from_other_programs(qtbot: QtBot) -> None:
    # Gespeichert mit Pillow wie von einer Handykamera: 400 x 200 Pixel,
    # EXIF-Orientierung 6 (= 90° drehen). Angezeigt wird es 200 x 400.
    # Qt meldet hier mit size() die ungedrehte Größe, deshalb dieser Test.
    path = FIXTURES / "exif-rotate90.jpg"

    assert QtImageSizeReader().read_size(path) == (200, 400)
    assert load_pixmap(path).size().toTuple() == (200, 400)


def test_reader_rejects_too_large_image_with_clear_message(qtbot: QtBot, tmp_path: Path) -> None:
    # PNG von Hand: 20000 x 20000 Pixel (1,6 GB). Bilddaten braucht der Größenleser nicht.
    path = tmp_path / "riesig.png"
    path.write_bytes(_png_header(20000, 20000))

    with pytest.raises(MapLoadError, match="zu groß"):
        QtImageSizeReader().read_size(path)


def test_large_map_below_limit_loads(qtbot: QtBot, tmp_path: Path) -> None:
    # 9000 x 9000 = 309 MB: lag über Qts Standardgrenze von 256 MB.
    path = tmp_path / "gross.png"
    image = QImage(9000, 9000, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(path))

    assert QtImageSizeReader().read_size(path) == (9000, 9000)
    assert load_pixmap(path).size().toTuple() == (9000, 9000)


def _png_header(width: int, height: int) -> bytes:
    """PNG mit gültigem Kopf und leeren Bilddaten: reicht, um die Größe zu lesen."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b""))
        + chunk(b"IEND", b"")
    )


def test_reader_rejects_file_that_is_no_image(qtbot: QtBot, tmp_path: Path) -> None:
    fake = tmp_path / "karte.png"
    fake.write_text("das ist kein Bild", encoding="utf-8")

    with pytest.raises(MapLoadError, match="nicht als Bild"):
        QtImageSizeReader().read_size(fake)
    with pytest.raises(MapLoadError, match="nicht geladen"):
        load_pixmap(fake)


def test_map_view_without_pixmap_has_no_rect(qtbot: QtBot) -> None:
    view = MapView()
    qtbot.addWidget(view)
    view.resize(400, 400)

    assert not view.has_map
    assert view.map_rect() is None


def test_map_view_paints_map_letterboxed(qtbot: QtBot) -> None:
    # Eltern-Widget mit bekannter Farbe, damit man den freien Rand erkennt.
    parent = QWidget()
    parent.setStyleSheet("background-color: #ff00ff;")
    qtbot.addWidget(parent)
    view = MapView(parent)
    view.resize(400, 400)
    view.set_pixmap(_pixmap(200, 100))

    assert view.map_rect() == Rect(0, 100, 400, 200)
    image = view.grab().toImage()
    assert image.pixelColor(200, 200) == MAP_COLOR  # Mitte: Karte
    assert image.pixelColor(200, 20) != MAP_COLOR  # oberer Rand: keine Karte


def test_beamer_shows_map_and_keeps_black_border(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)
    window.resize(400, 400)
    window.show_map(_pixmap(200, 100))
    with qtbot.waitExposed(window):
        window.show()

    image = window.grab().toImage()
    assert image.pixelColor(200, 200) == MAP_COLOR
    assert image.pixelColor(200, 20) == BACKGROUND_COLOR


def test_dm_window_switches_from_placeholder_to_map(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    window.show()
    assert not window.map_view.isVisible()

    window.show_map(_pixmap(50, 50))

    assert window.map_view.isVisible()
    assert window.map_view.has_map


def _open_action(window: DmWindow) -> QAction:
    actions = [a for a in window.findChildren(QAction) if a.text() == "Karte &öffnen …"]
    assert len(actions) == 1
    return actions[0]


def test_open_action_uses_ctrl_o_and_emits_chosen_file(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    seen_filters: list[str] = []

    def fake_dialog(_parent: object, _title: str, _dir: str, file_filter: str) -> tuple[str, str]:
        seen_filters.append(file_filter)
        return "/tmp/gruft.png", file_filter

    monkeypatch.setattr(QFileDialog, "getOpenFileName", fake_dialog)
    action = _open_action(window)

    assert action.shortcut() == QKeySequence("Ctrl+O")
    with qtbot.waitSignal(window.map_file_chosen, timeout=1000) as blocker:
        action.trigger()
    assert blocker.args == ["/tmp/gruft.png"]
    assert seen_filters == [MAP_FILE_FILTER]
    assert "*.png" in MAP_FILE_FILTER
    assert "*.jpg" in MAP_FILE_FILTER


def test_cancelled_dialog_emits_nothing(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_args: ("", ""))

    with qtbot.assertNotEmitted(window.map_file_chosen):
        _open_action(window).trigger()


def test_show_error_opens_warning(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    shown: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, text: shown.append(text))

    window.show_error("Datei kaputt")

    assert shown == ["Datei kaputt"]


def _players_see_anything(view: MapView) -> bool:
    image = view.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    return any(
        QColor(image.pixel(x, y)).lightness() > 0
        for y in range(image.height())
        for x in range(image.width())
    )


@pytest.mark.parametrize("map_size", [(1000, 800), (1237, 911), (3001, 2003), (2000, 133)])
@pytest.mark.parametrize("window", [(320, 180), (321, 183), (167, 259)])
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("warped", [False, True])
def test_closed_fog_hides_everything_up_to_the_map_border(
    qtbot: QtBot, map_size: tuple[int, int], window: tuple[int, int], rotation: int, warped: bool
) -> None:
    view = MapView()
    if warped:
        view.set_keystone(Keystone(((0.07, 0.03), (0.91, 0.0), (1.0, 0.97), (0.02, 1.0))))
    view.set_rotation(rotation)
    qtbot.addWidget(view)
    view.setStyleSheet("background: black")
    view.resize(*window)
    pixmap = QPixmap(*map_size)
    pixmap.fill(QColor("white"))
    view.set_pixmap(pixmap)
    fog = FogLayer(*map_size)
    view.set_fog(fog_to_image(fog), fog.cell_size)
    width, height = map_size
    # Figuren und offene Türen am Rand ragen über die Karte hinaus.
    view.set_tokens(
        (
            Token(1, "A", 0, height / 2, size=4.0),
            Token(2, "B", width, height / 2, size=4.0),
            Token(3, "C", width / 2, 0, size=4.0),
            Token(4, "D", width / 2, height, size=4.0),
        ),
        GridSpec(100),
    )
    view.set_walls((Wall(0, 10, 0, 110, door=True, open=True),))

    assert not _players_see_anything(view)
    view.set_fixed_scale(0.31, (0.0, height / 2))
    assert not _players_see_anything(view)
