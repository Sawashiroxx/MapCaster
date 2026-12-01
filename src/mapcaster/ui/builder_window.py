"""Fenster des Karten-Baukastens.

Links die Werkzeuge (Untergrund, Objekte, Karte), rechts die Malfläche.
Malen und Rückgängig laufen direkt über den :class:`MapBuilder`. Alles mit
Dateien meldet das Fenster per Signal; das erledigt ``app.py`` (die UI darf
laut Schichtenregel nicht auf Dateien zugreifen).
"""

from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from mapcaster.application.map_builder import MapBuilder, Tool
from mapcaster.domain.tile_map import MAX_SIZE, MIN_SIZE, Prop, Terrain, TileMap, TileMapError
from mapcaster.ui.builder_canvas import BuilderCanvas
from mapcaster.ui.card import Card
from mapcaster.ui.sample_map import sample_project_path
from mapcaster.ui.tile_renderer import render_tile_map

WINDOW_TITLE = "Karten-Baukasten"
SIDEBAR_WIDTH = 260
PROJECT_FILTER = "MapCaster-Baukasten (*.mcmap)"
IMAGE_FILTER = "PNG-Bild (*.png)"
HINT_TEXT = "Links malen, rechts radieren.\nStrg+Z macht rückgängig."
# Vorschau: so viele Pixel pro Feld, dass die Karte etwa 1600 px groß wird.
PREVIEW_TARGET_PX = 1600
PREVIEW_MIN_CELL = 8
PREVIEW_MAX_CELL = 40

TERRAIN_TOOLS: tuple[tuple[Terrain, str], ...] = (
    (Terrain.STONE, "Steinboden"),
    (Terrain.WOOD, "Holzboden"),
    (Terrain.GRASS, "Gras"),
    (Terrain.WATER, "Wasser"),
    (Terrain.ROCK, "Fels"),
)
PROP_TOOLS: tuple[tuple[Prop, str], ...] = (
    (Prop.DOOR, "Tür"),
    (Prop.PILLAR, "Säule"),
    (Prop.CHEST, "Truhe"),
    (Prop.TORCH, "Fackel"),
    (Prop.STAIRS, "Treppe"),
    (Prop.RUBBLE, "Geröll"),
)


def preview_cell_px(columns: int, rows: int) -> int:
    """Pixel pro Feld für die Vorschau: groß genug zum Erkennen, klein genug für Tempo."""
    return max(PREVIEW_MIN_CELL, min(PREVIEW_MAX_CELL, PREVIEW_TARGET_PX // max(columns, rows)))


class BuilderWindow(QMainWindow):
    """Baukasten-Fenster.

    Signals:
        open_file_chosen: Baukasten-Datei (Pfad) öffnen.
        save_file_chosen: Unter diesem Pfad speichern.
        export_file_chosen: Als PNG-Bild unter diesem Pfad speichern.
        show_on_table_requested: Karte in MapCaster öffnen (DM-Fenster und Beamer).
    """

    open_file_chosen = Signal(str)
    save_file_chosen = Signal(str)
    export_file_chosen = Signal(str)
    show_on_table_requested = Signal()

    def __init__(self, builder: MapBuilder, parent: QWidget | None = None) -> None:
        """Baut das Fenster auf und zeigt die aktuelle Karte des Baukastens."""
        super().__init__(parent)
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(1300, 850)
        self._builder = builder
        self._dirty = False
        self._last_dir = str(Path.home())
        # Eine schnelle Mausbewegung malt oft mehrere Felder auf einmal. Neu
        # gezeichnet wird erst, wenn Qt wieder frei ist: einmal für alle.
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(0)
        self._render_timer.timeout.connect(lambda: self._render(self._builder.tile_map))

        self.canvas = BuilderCanvas()
        self.canvas.stroke_started.connect(builder.begin_stroke)
        self.canvas.cell_painted.connect(builder.paint)
        self.canvas.cell_erased.connect(builder.erase)
        self.canvas.stroke_finished.connect(builder.end_stroke)

        sidebar = QWidget()
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(12)
        self._tool_group = QActionGroup(self)
        self._tool_group.setExclusive(True)
        self.tool_actions: dict[Tool, QAction] = {}
        side_layout.addWidget(self._tool_card("Untergrund", TERRAIN_TOOLS))
        side_layout.addWidget(self._tool_card("Objekte", PROP_TOOLS))
        side_layout.addWidget(self._map_card())
        hint = QLabel(HINT_TEXT)
        hint.setObjectName("cardHint")
        side_layout.addWidget(hint)
        side_layout.addStretch()
        self.tool_actions[builder.tool].setChecked(True)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        layout.addWidget(sidebar)
        layout.addWidget(self.canvas, stretch=1)
        self.setCentralWidget(central)

        builder.add_listener(self._on_map_changed)
        self._render(builder.tile_map)

    # --- Aufbau ---------------------------------------------------------------

    def _tool_card(self, title: str, tools: tuple[tuple[Tool, str], ...]) -> Card:
        card = Card(title)
        grid = QGridLayout()
        grid.setSpacing(6)
        for index, (tool, text) in enumerate(tools):
            action = QAction(text, self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, chosen=tool: self._choose_tool(chosen))
            self._tool_group.addAction(action)
            self.tool_actions[tool] = action
            grid.addWidget(card.button_for(action), index // 2, index % 2)
        card.body.addLayout(grid)
        return card

    def _map_card(self) -> Card:
        card = Card("Karte")
        form = QFormLayout()
        self.columns_box = self._size_box(self._builder.tile_map.columns)
        self.rows_box = self._size_box(self._builder.tile_map.rows)
        form.addRow("Spalten", self.columns_box)
        form.addRow("Zeilen", self.rows_box)
        card.body.addLayout(form)

        self.new_action = self._card_action("Neu (leer)", "Neue leere Karte in dieser Größe")
        self.new_action.triggered.connect(self._new_map)
        self.open_action = self._card_action("Öffnen …", "Gespeicherte Karte öffnen", "Ctrl+O")
        self.open_action.triggered.connect(self._choose_open_file)
        self.sample_action = self._card_action("Beispiel", "Die versunkene Gruft weiterbauen")
        self.sample_action.triggered.connect(self._open_sample)
        self.save_action = self._card_action("Speichern …", "Zum Weiterbauen speichern", "Ctrl+S")
        self.save_action.triggered.connect(self._choose_save_file)
        self.export_action = self._card_action("Als Bild …", "Als PNG-Bild speichern")
        self.export_action.triggered.connect(self._choose_export_file)
        self.table_action = self._card_action(
            "Auf den Tisch", "In MapCaster öffnen: DM-Fenster und Beamer", "Ctrl+Return"
        )
        self.table_action.triggered.connect(self.show_on_table_requested.emit)
        self.undo_action = QAction("Rückgängig", self)
        self.undo_action.setShortcut(QKeySequence(QKeySequence.StandardKey.Undo))
        self.undo_action.triggered.connect(self._builder.undo)
        card.addAction(self.undo_action)

        grid = QGridLayout()
        grid.setSpacing(6)
        for index, action in enumerate(
            (self.new_action, self.sample_action, self.open_action, self.save_action)
        ):
            grid.addWidget(card.button_for(action), index // 2, index % 2)
        card.body.addLayout(grid)
        card.body.addWidget(card.button_for(self.export_action))
        card.body.addWidget(card.button_for(self.table_action))
        return card

    def _card_action(self, text: str, tooltip: str, shortcut: str = "") -> QAction:
        action = QAction(text, self)
        action.setToolTip(tooltip)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        return action

    @staticmethod
    def _size_box(value: int) -> QSpinBox:
        box = QSpinBox()
        box.setRange(MIN_SIZE, MAX_SIZE)
        box.setValue(value)
        box.setSuffix(" Felder")
        return box

    # --- Zustand --------------------------------------------------------------

    @property
    def is_dirty(self) -> bool:
        """Ob es ungespeicherte Änderungen gibt."""
        return self._dirty

    def mark_saved(self) -> None:
        """Nach erfolgreichem Speichern oder Öffnen: keine ungespeicherten Änderungen."""
        self._dirty = False
        self._update_title()

    def _choose_tool(self, tool: Tool) -> None:
        self._builder.tool = tool

    def _on_map_changed(self, tile_map: TileMap) -> None:
        self._dirty = True
        self._update_title()
        self.columns_box.setValue(tile_map.columns)
        self.rows_box.setValue(tile_map.rows)
        self._render_timer.start()

    @property
    def render_pending(self) -> bool:
        """Ob eine neue Vorschau noch aussteht."""
        return self._render_timer.isActive()

    def _render(self, tile_map: TileMap) -> None:
        cell = preview_cell_px(tile_map.columns, tile_map.rows)
        self.canvas.set_image(render_tile_map(tile_map, cell), tile_map.columns, tile_map.rows)
        self.columns_box.setValue(tile_map.columns)
        self.rows_box.setValue(tile_map.rows)

    def _update_title(self) -> None:
        self.setWindowTitle(f"{WINDOW_TITLE} *" if self._dirty else WINDOW_TITLE)

    # --- Aktionen -------------------------------------------------------------

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        return self.ask_yes_no(
            "Änderungen verwerfen?",
            "Die Karte hat ungespeicherte Änderungen. Trotzdem fortfahren?",
        )

    def _new_map(self) -> None:
        if not self._confirm_discard():
            return
        try:
            self._builder.new_map(self.columns_box.value(), self.rows_box.value())
        except TileMapError as error:  # Spinboxen verhindern das, aber sicher ist sicher
            self.show_error(str(error))
            return
        self.mark_saved()

    def _open_sample(self) -> None:
        if self._confirm_discard():
            self.open_file_chosen.emit(str(sample_project_path()))

    def _choose_open_file(self) -> None:
        if not self._confirm_discard():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self, "Baukasten-Karte öffnen", self._last_dir, PROJECT_FILTER
        )
        if path:
            self._last_dir = str(Path(path).parent)
            self.open_file_chosen.emit(path)

    def _choose_save_file(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(
            self, "Baukasten-Karte speichern", self._last_dir, PROJECT_FILTER
        )
        if path:
            self._last_dir = str(Path(path).parent)
            self.save_file_chosen.emit(str(_with_suffix(path, ".mcmap")))

    def _choose_export_file(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(
            self, "Als Bild speichern", self._last_dir, IMAGE_FILTER
        )
        if path:
            self._last_dir = str(Path(path).parent)
            self.export_file_chosen.emit(str(_with_suffix(path, ".png")))

    # --- Meldungen ------------------------------------------------------------

    def show_error(self, message: str) -> None:
        """Zeigt einen Fehler an."""
        QMessageBox.warning(self, WINDOW_TITLE, message)

    def ask_yes_no(self, title: str, text: str) -> bool:
        """Ja/Nein-Frage; ``True`` bei "Ja"."""
        answer = QMessageBox.question(self, title, text)
        return answer == QMessageBox.StandardButton.Yes

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Name von Qt
        """Fragt vor dem Schließen nach, wenn noch nicht gespeichert wurde."""
        if self._confirm_discard():
            event.accept()
        else:
            event.ignore()


def _with_suffix(path: str, suffix: str) -> Path:
    """Hängt die Endung an, wenn sie fehlt (Dateidialoge tun das nicht überall)."""
    result = Path(path)
    return result if result.suffix.lower() == suffix else result.with_name(result.name + suffix)
