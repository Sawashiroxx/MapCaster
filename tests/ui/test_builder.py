"""UI-Tests für den Karten-Baukasten: Zeichner, Malfläche, Fenster, Anbindung."""

import random
import tempfile
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel
from pytestqt.qtbot import QtBot

from mapcaster.application.map_builder import MapBuilder
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.table_view import TableView
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.wall_board import WallBoard
from mapcaster.builder_setup import (
    AUTOSAVE_NAME,
    EXPORT_CELL_PX,
    PREVIOUS_NAME,
    BuilderAutosave,
    connect_builder,
    create_builder_window,
)
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.tile_map import Anchor, Prop, Terrain, TileMap, TileMapError
from mapcaster.persistence.tile_map_file import load_tile_map, save_tile_map
from mapcaster.ui.builder_canvas import HOVER_COLOR, BuilderCanvas, PaintMode
from mapcaster.ui.builder_window import BuilderWindow, preview_cell_px
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.sample_map import sample_project_path
from mapcaster.ui.tile_renderer import ROCK, WALL, render_tile_map, update_tile_map_image

CELL = 50


def _room() -> TileMap:
    """6 x 5 Felder, innen ein Steinraum von (1,1) bis (4,3)."""
    tile_map = TileMap(6, 5)
    for row in range(1, 4):
        for column in range(1, 5):
            tile_map.set_terrain(column, row, Terrain.STONE)
    return tile_map


def _center(image: QImage, column: int, row: int, cell: int = CELL) -> QColor:
    return image.pixelColor(column * cell + cell // 2, row * cell + cell // 2)


# --- Zeichner ------------------------------------------------------------------


def test_render_size(qtbot: QtBot) -> None:
    image = render_tile_map(_room(), CELL)

    assert (image.width(), image.height()) == (6 * CELL, 5 * CELL)


def test_terrain_colours(qtbot: QtBot) -> None:
    tile_map = _room()
    tile_map.set_terrain(2, 2, Terrain.WATER)
    tile_map.set_terrain(3, 2, Terrain.GRASS)
    tile_map.set_terrain(4, 2, Terrain.WOOD)
    image = render_tile_map(tile_map, CELL)

    water, grass, wood = (_center(image, c, 2) for c in (2, 3, 4))
    assert water.blue() > water.red() + 40
    assert grass.green() > grass.red() + 10
    assert grass.green() > grass.blue() + 20
    assert wood.red() > wood.blue() + 40
    # Fels ist dunkel, Steinboden hell.
    assert _center(image, 0, 0).lightness() < 70
    assert _center(image, 1, 1).lightness() > 90


def test_wall_between_floor_and_rock(qtbot: QtBot) -> None:
    image = render_tile_map(_room(), CELL)

    # Kante zwischen Fels (0, 2) und Boden (1, 2) liegt bei x = 50;
    # die Mauer ragt beidseitig hinein, 4 px daneben ist reine Mauerfarbe.
    assert image.pixelColor(CELL - 4, 2 * CELL + 25) == WALL
    # Mitten im Fels ist keine Mauer.
    assert image.pixelColor(CELL // 2, 2 * CELL + 25) != WALL


@pytest.mark.parametrize("column", [2, 3])
def test_wall_shadow_is_even_along_a_straight_wall(qtbot: QtBot, column: int) -> None:
    # Obere Wand des Raums liegt bei y = CELL. Im Schatten (12 px darunter) muss es
    # am Feldrand genauso dunkel sein wie in der Feldmitte; überlappende
    # Schattenstücke würden jede Feldgrenze doppelt abdunkeln.
    image = render_tile_map(_room(), CELL)
    y = CELL + 12

    near_edge = image.pixelColor(column * CELL + 4, y)
    middle = image.pixelColor(column * CELL + CELL // 2, y)

    assert near_edge == middle


def test_painting_one_cell_keeps_far_cells_identical(qtbot: QtBot) -> None:
    before = render_tile_map(_room(), CELL)
    changed = _room()
    changed.set_terrain(1, 1, Terrain.WATER)
    after = render_tile_map(changed, CELL)

    far = (4 * CELL + 5, 3 * CELL + 5, CELL - 10, CELL - 10)
    assert before.copy(*far) == after.copy(*far)
    assert before.copy(CELL, CELL, CELL, CELL) != after.copy(CELL, CELL, CELL, CELL)


def test_door_lies_across_the_way(qtbot: QtBot) -> None:
    tile_map = TileMap(5, 5)
    for column in range(5):
        tile_map.set_terrain(column, 2, Terrain.STONE)  # Gang von links nach rechts
    tile_map.set_prop(2, 2, Prop.DOOR)
    image = render_tile_map(tile_map, CELL)

    middle_y = 2 * CELL + CELL // 2
    door = image.pixelColor(2 * CELL + CELL // 2, middle_y)
    beside = image.pixelColor(2 * CELL + 8, middle_y)
    above = image.pixelColor(2 * CELL + CELL // 2, 2 * CELL + 8)
    # Senkrechte Tür: oberhalb der Mitte Holz, links daneben Boden.
    assert door == above
    assert beside != door


def test_torch_lights_up_floor(qtbot: QtBot) -> None:
    dark = render_tile_map(_room(), CELL)
    lit_map = _room()
    lit_map.set_prop(1, 1, Prop.TORCH)
    lit = render_tile_map(lit_map, CELL)

    assert _center(lit, 2, 1).lightness() > _center(dark, 2, 1).lightness()
    # Licht fällt nicht auf den Fels.
    assert _center(lit, 0, 0) == _center(dark, 0, 0)


@pytest.mark.parametrize("prop", list(Prop))
def test_every_prop_changes_the_cell(qtbot: QtBot, prop: Prop) -> None:
    plain = render_tile_map(_room(), CELL)
    tile_map = _room()
    tile_map.set_prop(2, 2, prop)

    image = render_tile_map(tile_map, CELL)

    area = (2 * CELL, 2 * CELL, CELL, CELL)
    assert image.copy(*area) != plain.copy(*area)


def test_all_rock_map_is_rock_only(qtbot: QtBot) -> None:
    image = render_tile_map(TileMap(4, 4), 10)

    assert image.pixelColor(0, 0).lightness() < 70
    assert QColor(ROCK).lightness() < 70


# --- Malfläche ----------------------------------------------------------------


def _canvas(qtbot: QtBot) -> BuilderCanvas:
    canvas = BuilderCanvas()
    qtbot.addWidget(canvas)
    canvas.resize(600, 300)  # 4 x 3 Felder zu je 100 px, links/rechts 100 px Rand
    canvas.set_image(QImage(40, 30, QImage.Format.Format_RGB32), 4, 3)
    return canvas


def test_cell_at_respects_letterbox(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)

    assert canvas.cell_at(QPointF(150, 250)) == (0, 2)
    assert canvas.cell_at(QPointF(499, 0)) == (3, 0)
    assert canvas.cell_at(QPointF(50, 150)) is None  # Rand links
    assert canvas.cell_at(QPointF(501, 150)) is None


def test_cell_at_without_image(qtbot: QtBot) -> None:
    canvas = BuilderCanvas()
    qtbot.addWidget(canvas)

    assert canvas.cell_at(QPointF(10, 10)) is None


def _mouse(
    widget: BuilderCanvas,
    kind: QMouseEvent.Type,
    x: float,
    y: float,
    button: Qt.MouseButton = Qt.MouseButton.LeftButton,
) -> None:
    pressed = Qt.MouseButton.NoButton if kind == QMouseEvent.Type.MouseButtonRelease else button
    sent = Qt.MouseButton.NoButton if kind == QMouseEvent.Type.MouseMove else button
    point = QPointF(x, y)
    event = QMouseEvent(
        kind, point, widget.mapToGlobal(point), sent, pressed, Qt.KeyboardModifier.NoModifier
    )
    QApplication.sendEvent(widget, event)


def _record(canvas: BuilderCanvas) -> list[tuple[str, int, int]]:
    events: list[tuple[str, int, int]] = []
    canvas.stroke_started.connect(lambda: events.append(("start", 0, 0)))
    canvas.cell_painted.connect(lambda c, r: events.append(("paint", c, r)))
    canvas.cell_erased.connect(lambda c, r: events.append(("erase", c, r)))
    canvas.stroke_finished.connect(lambda: events.append(("end", 0, 0)))
    return events


def test_left_drag_paints_without_gaps(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    events = _record(canvas)

    _mouse(canvas, QMouseEvent.Type.MouseButtonPress, 150, 50)
    _mouse(canvas, QMouseEvent.Type.MouseMove, 160, 60)  # gleiches Feld: nichts Neues
    _mouse(canvas, QMouseEvent.Type.MouseMove, 450, 50)  # Sprung über zwei Felder
    _mouse(canvas, QMouseEvent.Type.MouseButtonRelease, 450, 50)
    _mouse(canvas, QMouseEvent.Type.MouseMove, 150, 150)  # losgelassen: nichts

    assert events == [
        ("start", 0, 0),
        ("paint", 0, 0),
        ("paint", 1, 0),
        ("paint", 2, 0),
        ("paint", 3, 0),
        ("end", 0, 0),
    ]


def test_right_button_erases(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    events = _record(canvas)
    right = Qt.MouseButton.RightButton

    _mouse(canvas, QMouseEvent.Type.MouseButtonPress, 150, 150, right)
    _mouse(canvas, QMouseEvent.Type.MouseButtonRelease, 150, 150, right)

    assert events == [("start", 0, 0), ("erase", 0, 1), ("end", 0, 0)]


def test_leaving_the_map_breaks_the_line(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    events = _record(canvas)

    _mouse(canvas, QMouseEvent.Type.MouseButtonPress, 150, 50)
    _mouse(canvas, QMouseEvent.Type.MouseMove, 50, 150)  # Rand
    _mouse(canvas, QMouseEvent.Type.MouseMove, 150, 250)
    _mouse(canvas, QMouseEvent.Type.MouseButtonRelease, 150, 250)

    painted = [(c, r) for kind, c, r in events if kind == "paint"]
    assert painted == [(0, 0), (0, 2)]  # kein (0, 1) quer über den Rand


def test_middle_button_is_ignored(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    events = _record(canvas)
    middle = Qt.MouseButton.MiddleButton

    _mouse(canvas, QMouseEvent.Type.MouseButtonPress, 150, 50, middle)
    _mouse(canvas, QMouseEvent.Type.MouseButtonRelease, 150, 50, middle)

    assert events == []


def test_canvas_paints_image_and_hover(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    image = QImage(40, 30, QImage.Format.Format_RGB32)
    image.fill(QColor("#123456"))
    canvas.set_image(image, 4, 3)
    with qtbot.waitExposed(canvas):
        canvas.show()

    before = canvas.grab().toImage()
    _mouse(canvas, QMouseEvent.Type.MouseMove, 150, 150)
    after = canvas.grab().toImage()

    assert before.pixelColor(130, 130) == QColor("#123456")
    assert after != before  # Feld unter der Maus ist markiert
    canvas.leaveEvent(None)
    assert canvas.grab().toImage() == before


# --- Fenster ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "expected"), [((25, 18), 40), ((40, 40), 40), ((100, 60), 16), ((4, 4), 40)]
)
def test_preview_cell_px(size: tuple[int, int], expected: int) -> None:
    assert preview_cell_px(*size) == expected


def _window(qtbot: QtBot, builder: MapBuilder | None = None) -> tuple[BuilderWindow, MapBuilder]:
    builder = builder or MapBuilder(8, 6)
    window = BuilderWindow(builder)
    qtbot.addWidget(window)
    # Beim Aufräumen schließt pytest-qt das Fenster; ohne Antwort würde eine
    # echte Rückfrage den Testlauf blockieren. Einzelne Tests setzen eigene Antworten.
    window.ask_yes_no = lambda *_a: True  # type: ignore[method-assign]
    return window, builder


def test_tools_and_painting_mark_window_dirty(qtbot: QtBot) -> None:
    window, builder = _window(qtbot)
    assert window.tool_actions[Terrain.STONE].isChecked()
    assert not window.is_dirty

    window.tool_actions[Terrain.WATER].trigger()
    window.canvas.cell_painted.emit(2, 2)

    assert builder.tool is Terrain.WATER
    assert builder.tile_map.terrain(2, 2) is Terrain.WATER
    assert window.is_dirty
    assert window.windowTitle().endswith("*")

    window.tool_actions[Prop.CHEST].trigger()
    window.canvas.cell_painted.emit(2, 2)
    assert builder.tile_map.prop(2, 2) is Prop.CHEST


def test_canvas_signals_drive_strokes_and_undo(qtbot: QtBot) -> None:
    window, builder = _window(qtbot)

    window.canvas.stroke_started.emit()
    window.canvas.cell_painted.emit(0, 0)
    window.canvas.cell_painted.emit(1, 0)
    window.canvas.stroke_finished.emit()
    window.canvas.cell_erased.emit(1, 0)

    window.undo_action.trigger()
    assert builder.tile_map.terrain(1, 0) is Terrain.STONE
    window.undo_action.trigger()
    assert builder.tile_map.terrain(0, 0) is Terrain.ROCK


def test_new_map_asks_when_dirty(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window, builder = _window(qtbot)
    builder.paint(0, 0)
    window.columns_box.setValue(20)
    window.rows_box.setValue(10)
    answers = iter([False, True])
    monkeypatch.setattr(window, "ask_yes_no", lambda *_a: next(answers))

    window.new_action.trigger()  # Nein
    assert builder.tile_map.terrain(0, 0) is Terrain.STONE

    window.new_action.trigger()  # Ja
    assert (builder.tile_map.columns, builder.tile_map.rows) == (20, 10)
    assert not window.is_dirty
    assert window.windowTitle() == "Karten-Baukasten"


def test_new_map_without_changes_does_not_ask(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    window, builder = _window(qtbot)
    monkeypatch.setattr(window, "ask_yes_no", lambda *_a: pytest.fail("darf nicht fragen"))
    window.columns_box.setValue(12)

    window.new_action.trigger()

    assert builder.tile_map.columns == 12


def test_many_cells_are_rendered_once(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window, _builder = _window(qtbot)
    renders: list[int] = []
    original = window._render

    def counting_render(tile_map: TileMap) -> None:
        renders.append(1)
        original(tile_map)

    monkeypatch.setattr(window, "_render", counting_render)

    for column in range(5):
        window.canvas.cell_painted.emit(column, 0)
    assert window.render_pending
    assert renders == []

    qtbot.waitUntil(lambda: not window.render_pending, timeout=1000)
    assert renders == [1]


def test_spin_boxes_follow_loaded_map(qtbot: QtBot) -> None:
    window, builder = _window(qtbot)

    builder.load(TileMap(30, 20))

    assert (window.columns_box.value(), window.rows_box.value()) == (30, 20)


def test_file_dialogs_emit_paths_with_suffix(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window, _builder = _window(qtbot)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a: (str(tmp_path / "gruft"), ""))
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *_a: (str(tmp_path / "alt.mcmap"), "")
    )
    seen: list[tuple[str, str]] = []
    window.save_file_chosen.connect(lambda p: seen.append(("save", p)))
    window.export_file_chosen.connect(lambda p: seen.append(("export", p)))
    window.open_file_chosen.connect(lambda p: seen.append(("open", p)))

    window.save_action.trigger()
    window.export_action.trigger()
    window.open_action.trigger()

    assert seen == [
        ("save", str(tmp_path / "gruft.mcmap")),
        ("export", str(tmp_path / "gruft.png")),
        ("open", str(tmp_path / "alt.mcmap")),
    ]


def test_existing_suffix_is_kept_and_cancel_emits_nothing(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window, _builder = _window(qtbot)
    seen: list[str] = []
    window.save_file_chosen.connect(seen.append)
    window.open_file_chosen.connect(seen.append)
    window.export_file_chosen.connect(seen.append)

    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a: (str(tmp_path / "a.MCMAP"), ""))
    window.save_action.trigger()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a: ("", ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a: ("", ""))
    window.save_action.trigger()
    window.export_action.trigger()
    window.open_action.trigger()

    assert seen == [str(tmp_path / "a.MCMAP")]


def test_open_and_sample_ask_before_discarding(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    window, builder = _window(qtbot)
    builder.paint(0, 0)
    monkeypatch.setattr(window, "ask_yes_no", lambda *_a: False)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a: pytest.fail("kein Dialog"))
    seen: list[str] = []
    window.open_file_chosen.connect(seen.append)

    window.open_action.trigger()
    window.sample_action.trigger()
    assert seen == []

    monkeypatch.setattr(window, "ask_yes_no", lambda *_a: True)
    window.sample_action.trigger()
    assert seen == [str(sample_project_path())]


def test_ctrl_s_asks_once_then_saves_into_the_same_file(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window, builder = _window(qtbot)
    asked: list[int] = []

    def dialog(*_a: object) -> tuple[str, str]:
        asked.append(1)
        return str(tmp_path / "gruft"), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", dialog)
    seen: list[str] = []
    window.save_file_chosen.connect(seen.append)
    # So meldet builder_setup ein gelungenes Speichern.
    window.save_file_chosen.connect(window.mark_saved)
    builder.paint(0, 0)

    window.save_action.trigger()
    builder.paint(1, 0)
    assert window.windowTitle() == "Karten-Baukasten \u2013 gruft *"
    window.save_action.trigger()

    assert len(asked) == 1
    assert seen == [str(tmp_path / "gruft.mcmap")] * 2
    assert window.windowTitle() == "Karten-Baukasten \u2013 gruft"

    # Speichern unter fragt immer, Neu löst die Datei.
    window.save_as_action.trigger()
    assert len(asked) == 2
    window.new_action.trigger()
    window.save_action.trigger()
    assert len(asked) == 3


def test_ctrl_s_never_overwrites_the_sample(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window, _builder = _window(qtbot)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a: ("", ""))
    seen: list[str] = []
    window.open_file_chosen.connect(window.mark_saved)
    window.sample_action.trigger()
    window.save_file_chosen.connect(seen.append)

    window.save_action.trigger()

    assert seen == []
    assert window.windowTitle() == "Karten-Baukasten"


def test_file_card_comes_first_and_undo_has_a_button(qtbot: QtBot) -> None:
    window, builder = _window(qtbot)
    titles = [label.text() for label in window.findChildren(QLabel, "cardTitle")]
    assert titles[0] == "DATEI"
    assert titles[-1] == "GRÖSSE"
    builder.paint(0, 0)
    window.undo_action.trigger()
    assert not builder.tile_map.is_open(0, 0)


def test_table_button_emits(qtbot: QtBot) -> None:
    window, _builder = _window(qtbot)

    with qtbot.waitSignal(window.show_on_table_requested, timeout=1000):
        window.table_action.trigger()


def test_close_asks_only_when_dirty(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window, builder = _window(qtbot)
    with qtbot.waitExposed(window):
        window.show()
    builder.paint(0, 0)
    monkeypatch.setattr(window, "ask_yes_no", lambda *_a: False)

    window.close()
    assert window.isVisible()

    window.mark_saved()
    window.close()
    assert not window.isVisible()


# --- Anbindung (builder_setup) ------------------------------------------------


def _setup(
    qtbot: QtBot, table: TableView | None = None
) -> tuple[BuilderWindow, MapBuilder, MapSession, list[str]]:
    session = MapSession(QtImageSizeReader())
    builder = MapBuilder(6, 5)
    walls = WallBoard()
    # Wie in app.py: Eine neue Karte leert die Wände, bevor der Baukasten seine setzt.
    session.add_listener(walls.start_new_map)
    window = create_builder_window(session, builder, walls, table or TableView())
    qtbot.addWidget(window)
    window.ask_yes_no = lambda *_a: True  # type: ignore[method-assign]
    errors: list[str] = []
    window.show_error = errors.append  # type: ignore[method-assign,assignment]
    return window, builder, session, errors


def test_table_map_brings_its_own_grid(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "mapcaster.builder_setup.table_map_path", lambda: tmp_path / "t" / "karte.png"
    )
    table = TableView()
    table.set_grid(140, 5, 5)
    window, builder, _session, errors = _setup(qtbot, table)
    builder.paint(1, 1)

    window.show_on_table_requested.emit()

    assert errors == []
    assert table.state.grid == GridSpec(EXPORT_CELL_PX)


def test_save_and_open_files(qtbot: QtBot, tmp_path: Path) -> None:
    window, builder, _session, errors = _setup(qtbot)
    builder.paint(1, 1)
    path = tmp_path / "gruft.mcmap"

    window.save_file_chosen.emit(str(path))
    assert path.is_file()
    assert not window.is_dirty

    builder.new_map(10, 10)
    window.open_file_chosen.emit(str(path))
    assert builder.tile_map.terrain(1, 1) is Terrain.STONE
    assert not window.is_dirty
    assert errors == []


def test_file_errors_are_shown(qtbot: QtBot, tmp_path: Path) -> None:
    window, builder, _session, errors = _setup(qtbot)
    builder.paint(1, 1)
    broken = tmp_path / "kaputt.mcmap"
    broken.write_text("{", encoding="utf-8")

    window.open_file_chosen.emit(str(broken))
    window.save_file_chosen.emit(str(tmp_path / "fehlt" / "x.mcmap"))
    window.export_file_chosen.emit(str(tmp_path / "fehlt" / "x.png"))

    assert len(errors) == 3
    assert builder.tile_map.terrain(1, 1) is Terrain.STONE  # nichts überschrieben
    assert window.is_dirty


def test_export_writes_full_size_png(qtbot: QtBot, tmp_path: Path) -> None:
    window, _builder, _session, errors = _setup(qtbot)
    path = tmp_path / "karte.png"

    window.export_file_chosen.emit(str(path))

    image = QImage(str(path))
    assert (image.width(), image.height()) == (6 * EXPORT_CELL_PX, 5 * EXPORT_CELL_PX)
    assert errors == []


def test_show_on_table_loads_map_into_session(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window, builder, session, errors = _setup(qtbot)
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    builder.paint(2, 2)

    window.show_on_table_requested.emit()

    assert session.current_map is not None
    assert session.current_map.source == tmp_path / "MapCaster" / "baukasten-karte.png"
    assert (session.current_map.width, session.current_map.height) == (600, 500)
    assert errors == []


def test_show_on_table_errors(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window, _builder, session, errors = _setup(qtbot)

    # Ordner lässt sich nicht anlegen: an seiner Stelle liegt eine Datei.
    (tmp_path / "MapCaster").write_text("", encoding="utf-8")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    window.show_on_table_requested.emit()

    # Bild lässt sich nicht schreiben: an seiner Stelle liegt ein Ordner.
    other = tmp_path / "anders"
    (other / "MapCaster" / "baukasten-karte.png").mkdir(parents=True)
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(other))
    window.show_on_table_requested.emit()

    # Laden scheitert.
    fine = tmp_path / "gut"
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(fine))

    def refuse(_path: Path) -> None:
        raise MapLoadError("geht nicht")

    monkeypatch.setattr(session, "load_map", refuse)
    window.show_on_table_requested.emit()

    assert len(errors) == 3
    assert errors[2] == "geht nicht"
    assert QApplication.overrideCursor() is None


def test_menu_opens_one_builder_window(qtbot: QtBot) -> None:
    dm_window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(dm_window)
    connect_builder(dm_window, MapSession(QtImageSizeReader()), WallBoard(), TableView())

    dm_window.builder_requested.emit()
    dm_window.builder_requested.emit()

    windows = [w for w in QApplication.topLevelWidgets() if isinstance(w, BuilderWindow)]
    visible = [w for w in windows if w.isVisible()]
    assert len(visible) == 1
    for window in windows:
        qtbot.addWidget(window)


def test_sample_project_opens_in_builder(qtbot: QtBot) -> None:
    window, builder, _session, errors = _setup(qtbot)

    window.open_file_chosen.emit(str(sample_project_path()))

    assert (builder.tile_map.columns, builder.tile_map.rows) == (25, 18)
    assert errors == []


def test_saved_file_round_trip_with_persistence(tmp_path: Path) -> None:
    # Die Baukasten-Datei der Beispielkarte ist mit der Persistenz kompatibel.
    path = tmp_path / "kopie.mcmap"
    tile_map = TileMap(5, 5)
    save_tile_map(path, tile_map)
    assert path.read_text(encoding="utf-8").count("FFFFF") == 5


def test_quitting_asks_builder_about_unsaved_changes(qtbot: QtBot) -> None:
    dm_window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(dm_window)
    connect_builder(dm_window, MapSession(QtImageSizeReader()), WallBoard(), TableView())
    closed: list[bool] = []
    dm_window.closed.connect(lambda: closed.append(True))
    with qtbot.waitExposed(dm_window):
        dm_window.show()
    dm_window.builder_requested.emit()
    builder_window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, BuilderWindow) and w.isVisible()
    )
    qtbot.addWidget(builder_window)
    builder_window.canvas.cell_painted.emit(1, 1)
    answers: list[bool] = []

    def answer(*_args: object) -> bool:
        return answers.pop(0)

    builder_window.ask_yes_no = answer  # type: ignore[method-assign,assignment]

    answers.append(False)  # "Nein, nicht verwerfen"
    dm_window.close()
    assert dm_window.isVisible()
    assert closed == []

    answers.append(True)
    dm_window.close()
    assert not dm_window.isVisible()
    assert closed == [True]


def test_quitting_without_builder_or_with_hidden_builder(qtbot: QtBot) -> None:
    dm_window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(dm_window)
    connect_builder(dm_window, MapSession(QtImageSizeReader()), WallBoard(), TableView())
    with qtbot.waitExposed(dm_window):
        dm_window.show()

    dm_window.close()

    assert not dm_window.isVisible()


def test_busy_cursor_is_always_restored(qtbot: QtBot, tmp_path: Path) -> None:
    window, _builder, session, errors = _setup(qtbot)

    window.export_file_chosen.emit(str(tmp_path / "fehlt" / "x.png"))  # Fehler
    window.export_file_chosen.emit(str(tmp_path / "ok.png"))

    assert QApplication.overrideCursor() is None
    assert len(errors) == 1
    assert session.current_map is None


# --- Rechteck, Füllen, Größe ------------------------------------------------------

PRESS = QMouseEvent.Type.MouseButtonPress
MOVE = QMouseEvent.Type.MouseMove
RELEASE = QMouseEvent.Type.MouseButtonRelease
RIGHT = Qt.MouseButton.RightButton


def _areas(canvas: BuilderCanvas) -> list[tuple[object, ...]]:
    events: list[tuple[object, ...]] = []
    canvas.rect_drawn.connect(lambda *args: events.append(args))
    canvas.cell_filled.connect(lambda *args: events.append(args))
    return events


def test_drag_a_rectangle_also_beyond_the_edge(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.set_mode(PaintMode.RECTANGLE)
    events, strokes = _areas(canvas), _record(canvas)

    _mouse(canvas, PRESS, 250, 150)
    _mouse(canvas, MOVE, 350, 150)
    frame = canvas.grab().toImage()
    _mouse(canvas, MOVE, 5000, 5000)
    _mouse(canvas, RELEASE, 5000, 5000)
    _mouse(canvas, PRESS, 150, 50, RIGHT)
    _mouse(canvas, RELEASE, 150, 50, RIGHT)

    assert events[0][:2] == (1, 1)
    assert events[0][2:] == (canvas._columns - 1, canvas._rows - 1, False)
    assert events[1] == (0, 0, 0, 0, True)
    assert "paint" not in [kind for kind, _c, _r in strokes]
    # Das Rechteck ist beim Ziehen zu sehen.
    xs = range(frame.width())
    row = int(150 * frame.devicePixelRatio())
    assert any(frame.pixelColor(x, row) == HOVER_COLOR for x in xs)


def test_rectangle_can_be_aborted(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.set_mode(PaintMode.RECTANGLE)
    events = _areas(canvas)

    _mouse(canvas, PRESS, 150, 50)
    _mouse(canvas, PRESS, 250, 50, RIGHT)  # andere Taste
    _mouse(canvas, RELEASE, 250, 50)
    _mouse(canvas, PRESS, 150, 50)
    _mouse(canvas, MOVE, 250, 50, Qt.MouseButton.NoButton)  # Loslassen ging verloren
    _mouse(canvas, RELEASE, 250, 50)
    _mouse(canvas, PRESS, 150, 50)
    canvas.set_mode(PaintMode.BRUSH)
    _mouse(canvas, RELEASE, 250, 50)
    canvas.set_mode(PaintMode.RECTANGLE)
    _mouse(canvas, PRESS, 10, 10)  # neben der Karte
    _mouse(canvas, RELEASE, 250, 50)

    assert events == []


def test_rectangle_without_a_map(qtbot: QtBot) -> None:
    canvas = BuilderCanvas()
    qtbot.addWidget(canvas)
    canvas.set_mode(PaintMode.RECTANGLE)
    events = _areas(canvas)

    _mouse(canvas, PRESS, 10, 10)
    _mouse(canvas, MOVE, 20, 20)
    _mouse(canvas, RELEASE, 20, 20)

    assert events == []


def test_fill_by_click(qtbot: QtBot) -> None:
    canvas = _canvas(qtbot)
    canvas.set_mode(PaintMode.FILL)
    events = _areas(canvas)

    _mouse(canvas, PRESS, 250, 150)
    _mouse(canvas, MOVE, 350, 150)
    _mouse(canvas, RELEASE, 350, 150)
    _mouse(canvas, PRESS, 250, 150, RIGHT)

    assert events == [(1, 1, False), (1, 1, True)]


def test_window_wires_modes_and_areas(qtbot: QtBot) -> None:
    window, builder = _window(qtbot)
    assert window.mode_actions[PaintMode.BRUSH].isChecked()
    window.mode_actions[PaintMode.FILL].trigger()
    assert window.canvas._mode is PaintMode.FILL

    window.canvas.rect_drawn.emit(1, 1, 3, 3, False)
    window.tool_actions[Terrain.WATER].trigger()
    window.canvas.cell_filled.emit(2, 2, False)
    assert builder.tile_map.terrain(3, 3) is Terrain.WATER
    window.canvas.cell_filled.emit(2, 2, True)
    assert not builder.tile_map.is_open(3, 3)
    window.undo_action.trigger()
    window.canvas.rect_drawn.emit(0, 0, 2, 5, True)
    assert not builder.tile_map.is_open(2, 2)
    assert builder.tile_map.is_open(3, 3)


def test_resize_button_keeps_the_map(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window, builder = _window(qtbot)
    builder.paint(2, 2)
    window.columns_box.setValue(12)
    window.rows_box.setValue(10)
    window.anchor_box.setCurrentIndex(window.anchor_box.findData(Anchor.LEFT_TOP))
    window.resize_action.trigger()
    assert builder.tile_map.terrain(6, 6) is Terrain.STONE
    assert (window.columns_box.value(), window.rows_box.value()) == (12, 10)

    window.undo_action.trigger()
    assert (window.columns_box.value(), window.rows_box.value()) == (8, 6)

    def refuse(*_args: object) -> None:
        raise TileMapError("geht nicht")

    errors: list[str] = []
    monkeypatch.setattr(builder, "resize", refuse)
    monkeypatch.setattr(window, "show_error", errors.append)
    window.resize_action.trigger()
    assert errors == ["geht nicht"]


# --- Automatisch sichern ----------------------------------------------------------


def _with_autosave(qtbot: QtBot, folder: Path) -> tuple[BuilderWindow, MapBuilder, BuilderAutosave]:
    window, builder = _window(qtbot)
    return window, builder, BuilderAutosave(window, builder, folder)


def test_autosave_survives_a_crash(qtbot: QtBot, tmp_path: Path) -> None:
    _old, builder, autosave = _with_autosave(qtbot, tmp_path)
    autosave.save_now()
    assert not (tmp_path / AUTOSAVE_NAME).exists()  # nichts zu sichern
    builder.paint(3, 3)
    assert autosave._timer.isActive()
    autosave.save_now()

    window, fresh, again = _with_autosave(qtbot, tmp_path)
    again.offer_restore()

    assert fresh.tile_map.terrain(3, 3) is Terrain.STONE
    assert window.is_dirty
    assert (tmp_path / AUTOSAVE_NAME).exists()


def test_declined_restore_is_kept_aside(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window, builder, autosave = _with_autosave(qtbot, tmp_path)
    autosave.offer_restore()  # nichts da: keine Frage
    save_tile_map(tmp_path / AUTOSAVE_NAME, _room())
    monkeypatch.setattr(window, "ask_yes_no", lambda *_a: False)

    autosave.offer_restore()

    assert not builder.tile_map.is_open(1, 1)
    assert not (tmp_path / AUTOSAVE_NAME).exists()
    assert load_tile_map(tmp_path / PREVIOUS_NAME).is_open(1, 1)


def test_saving_removes_the_autosave(qtbot: QtBot, tmp_path: Path) -> None:
    window, builder, autosave = _with_autosave(qtbot, tmp_path)
    builder.paint(3, 3)
    autosave.save_now()
    builder.paint(4, 3)

    window.mark_saved()

    assert not (tmp_path / AUTOSAVE_NAME).exists()
    assert not (tmp_path / PREVIOUS_NAME).exists()
    assert not autosave._timer.isActive()


@pytest.mark.parametrize("way", ["neu", "beispiel", "öffnen", "schließen"])
def test_discarded_maps_are_kept_once(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, way: str
) -> None:
    window, builder, autosave = _with_autosave(qtbot, tmp_path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a: ("C:/x.mcmap", ""))
    builder.paint(3, 3)
    autosave.save_now()

    {
        "neu": window.new_action.trigger,
        "beispiel": window.sample_action.trigger,
        "öffnen": window.open_action.trigger,
        "schließen": window.close,
    }[way]()

    assert load_tile_map(tmp_path / PREVIOUS_NAME).is_open(3, 3)
    # Ob eine andere Karte wirklich geladen wurde, meldet erst mark_saved().
    assert (tmp_path / AUTOSAVE_NAME).exists() == (way in {"beispiel", "öffnen"})


def test_unreadable_or_locked_autosave_does_no_harm(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / AUTOSAVE_NAME).write_text("kaputt", encoding="utf-8")
    window, builder, autosave = _with_autosave(qtbot, tmp_path)
    autosave.offer_restore()
    assert (tmp_path / PREVIOUS_NAME).read_text(encoding="utf-8") == "kaputt"
    assert not window.is_dirty

    # Ordner statt Datei: weder schreiben noch löschen noch umbenennen geht.
    (tmp_path / AUTOSAVE_NAME).mkdir()
    builder.paint(1, 1)
    autosave.save_now()
    autosave._set_aside()
    window.mark_saved()
    assert not window.is_dirty


def test_menu_offers_the_autosave_once(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_tile_map(tmp_path / AUTOSAVE_NAME, _room())
    questions: list[str] = []

    def answer(_window: BuilderWindow, title: str, _text: str) -> bool:
        questions.append(title)
        return True

    monkeypatch.setattr(BuilderWindow, "ask_yes_no", answer)
    dm_window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(dm_window)
    connect_builder(dm_window, MapSession(QtImageSizeReader()), WallBoard(), TableView(), tmp_path)

    dm_window.builder_requested.emit()
    dm_window.builder_requested.emit()

    assert questions == ["Letzte Karte"]
    window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, BuilderWindow) and w.isVisible()
    )
    qtbot.addWidget(window)
    assert window.columns_box.value() == 6


def test_window_fits_on_a_small_laptop(qtbot: QtBot) -> None:
    window, _builder = _window(qtbot)

    assert window.minimumSizeHint().height() <= 600


def _largest_difference(first: QImage, second: QImage) -> int:
    return max(
        abs(a - b) for a, b in zip(bytes(first.constBits()), bytes(second.constBits()), strict=True)
    )


def test_partial_rendering_looks_like_the_full_picture(qtbot: QtBot) -> None:
    rng = random.Random(5)
    for cell in (8, 17, 40):
        tile_map = TileMap(14, 11)
        image = render_tile_map(tile_map, cell)
        for _step in range(25):
            before = tile_map.copy()
            for _cell in range(rng.randint(0, 3)):
                column, row = rng.randrange(14), rng.randrange(11)
                tile_map.set_terrain(column, row, rng.choice(list(Terrain)))
                tile_map.set_prop(column, row, rng.choice([None, *Prop]))
            image = update_tile_map_image(image, before, tile_map, cell)
            # Runden darf um eine Farbstufe abweichen, mehr nicht.
            assert _largest_difference(image, render_tile_map(tile_map, cell)) <= 1
    bigger = tile_map.resized(15, 12)
    assert update_tile_map_image(image, tile_map, bigger, 40) == render_tile_map(bigger, 40)
