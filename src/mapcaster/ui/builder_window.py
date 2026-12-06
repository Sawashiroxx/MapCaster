"""Fenster des Karten-Baukastens.

Links die Werkzeuge (Untergrund, Objekte, Karte), rechts die Malfläche.
Malen und Rückgängig laufen direkt über den :class:`MapBuilder`. Alles mit
Dateien meldet das Fenster per Signal; das erledigt ``app.py`` (die UI darf
laut Schichtenregel nicht auf Dateien zugreifen).
"""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QImage, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from mapcaster.application.map_builder import MapBuilder, Tool
from mapcaster.domain.tile_map import (
    MAX_SIZE,
    MIN_SIZE,
    Anchor,
    Prop,
    Terrain,
    TileMap,
    TileMapError,
)
from mapcaster.ui.builder_canvas import BuilderCanvas, PaintMode
from mapcaster.ui.card import Card
from mapcaster.ui.sample_map import sample_project_path
from mapcaster.ui.tile_renderer import render_tile_map, update_tile_map_image

WINDOW_TITLE = "Karten-Baukasten"
SIDEBAR_WIDTH = 280  # mit Platz für den Bildlauf
PROJECT_FILTER = "MapCaster-Baukasten (*.mcmap)"
IMAGE_FILTER = "PNG-Bild (*.png)"
HINT_TEXT = "Links malen, rechts radieren."
# Vorschau: so viele Pixel pro Feld, dass die Karte etwa 1600 px groß wird.
PREVIEW_TARGET_PX = 1600
PREVIEW_MIN_CELL = 8
PREVIEW_MAX_CELL = 40

MODES: tuple[tuple[PaintMode, str, str, str], ...] = (
    (PaintMode.BRUSH, "Pinsel", "P", "Feld für Feld malen"),
    (PaintMode.RECTANGLE, "Rechteck", "R", "Rechteck aufziehen, z. B. ein ganzer Raum"),
    (PaintMode.FILL, "Füllen", "F", "Füllt die Fläche mit gleichem Untergrund (bis zur Tür)"),
)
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
        discarding: Ungespeicherte Änderungen werden gleich verworfen.
        settled: Nichts Ungespeichertes mehr offen.
    """

    open_file_chosen = Signal(str)
    save_file_chosen = Signal(str)
    export_file_chosen = Signal(str)
    show_on_table_requested = Signal()
    discarding = Signal()
    settled = Signal()

    def __init__(self, builder: MapBuilder, parent: QWidget | None = None) -> None:
        """Baut das Fenster auf und zeigt die aktuelle Karte des Baukastens."""
        super().__init__(parent)
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(1300, 850)
        self._builder = builder
        self._dirty = False
        # Datei, in die Strg+S speichert; ``None``: erst fragen.
        self._file: Path | None = None
        # Zuletzt gezeichnete Karte samt Bild.
        self._shown: tuple[TileMap, QImage] | None = None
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
        self.canvas.rect_drawn.connect(self._on_rect)
        self.canvas.cell_filled.connect(self._on_fill)

        sidebar = self._create_sidebar()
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

    def _create_sidebar(self) -> QScrollArea:
        # Mit Bildlauf: Auf Laptops ist die Leiste höher als der Bildschirm.
        cards = QWidget()
        cards.setObjectName("sidebar")
        side_layout = QVBoxLayout(cards)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(12)
        self._tool_group = QActionGroup(self)
        self._tool_group.setExclusive(True)
        self.tool_actions: dict[Tool, QAction] = {}
        # Datei oben: Speichern und "Auf den Tisch" ohne Bildlauf erreichbar.
        side_layout.addWidget(self._file_card())
        side_layout.addWidget(self._mode_card())
        side_layout.addWidget(self._tool_card("Untergrund", TERRAIN_TOOLS))
        side_layout.addWidget(self._tool_card("Objekte", PROP_TOOLS))
        side_layout.addWidget(self._size_card())
        hint = QLabel(HINT_TEXT)
        hint.setObjectName("cardHint")
        side_layout.addWidget(hint)
        side_layout.addStretch()
        sidebar = QScrollArea()
        sidebar.setObjectName("sidebarScroll")
        sidebar.setWidget(cards)
        sidebar.setWidgetResizable(True)
        sidebar.setFrameShape(QFrame.Shape.NoFrame)
        sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        return sidebar

    def _mode_card(self) -> Card:
        card = Card("Malen mit")
        group = QActionGroup(self)
        group.setExclusive(True)
        self.mode_actions: dict[PaintMode, QAction] = {}
        row = QHBoxLayout()
        row.setSpacing(6)
        for mode, text, shortcut, tooltip in MODES:
            action = self._card_action(text, f"{tooltip} ({shortcut})", shortcut)
            action.setCheckable(True)
            action.triggered.connect(
                lambda _checked=False, chosen=mode: self.canvas.set_mode(chosen)
            )
            group.addAction(action)
            self.mode_actions[mode] = action
            row.addWidget(card.button_for(action))
        self.mode_actions[PaintMode.BRUSH].setChecked(True)
        card.body.addLayout(row)
        self.undo_action = self._card_action("Rückgängig", "Letzten Schritt zurücknehmen", "Ctrl+Z")
        self.undo_action.triggered.connect(self._builder.undo)
        card.body.addWidget(card.button_for(self.undo_action))
        return card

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

    def _size_card(self) -> Card:
        card = Card("Größe")
        form = QFormLayout()
        self.columns_box = self._size_box(self._builder.tile_map.columns)
        self.rows_box = self._size_box(self._builder.tile_map.rows)
        form.addRow("Spalten", self.columns_box)
        form.addRow("Zeilen", self.rows_box)
        self.anchor_box = QComboBox()
        # Ohne Tastaturfokus: P, R, F schalten sonst das Malen um statt zu blättern.
        self.anchor_box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for anchor in Anchor:
            self.anchor_box.addItem(anchor.value, anchor)
        self.anchor_box.setToolTip("Wo Felder dazukommen oder wegfallen")
        form.addRow("Ändern", self.anchor_box)
        card.body.addLayout(form)
        self.resize_action = self._card_action(
            "Größe ändern", "Gleiche Karte in dieser Größe, Gebautes bleibt"
        )
        self.resize_action.triggered.connect(self._resize_map)
        card.body.addWidget(card.button_for(self.resize_action))
        return card

    def _file_card(self) -> Card:
        card = Card("Datei")
        self.new_action = self._card_action(
            "Neu (leer)", "Neue leere Karte; Größe unten einstellen"
        )
        self.new_action.triggered.connect(self._new_map)
        self.open_action = self._card_action("Öffnen …", "Gespeicherte Karte öffnen", "Ctrl+O")
        self.open_action.triggered.connect(self._choose_open_file)
        self.sample_action = self._card_action("Beispiel", "Die versunkene Gruft weiterbauen")
        self.sample_action.triggered.connect(self._open_sample)
        self.save_action = self._card_action(
            "Speichern", "Zum Weiterbauen speichern; fragt nur beim ersten Mal", "Ctrl+S"
        )
        self.save_action.triggered.connect(self._save)
        self.save_as_action = self._card_action(
            "Speichern unter …", "In eine neue Datei speichern", "Ctrl+Shift+S"
        )
        self.save_as_action.triggered.connect(self._choose_save_file)
        self.export_action = self._card_action("Als Bild …", "Als PNG-Bild speichern")
        self.export_action.triggered.connect(self._choose_export_file)
        self.table_action = self._card_action(
            "Auf den Tisch", "In MapCaster öffnen: DM-Fenster und Beamer", "Ctrl+Return"
        )
        self.table_action.triggered.connect(self.show_on_table_requested.emit)

        grid = QGridLayout()
        grid.setSpacing(6)
        for index, action in enumerate(
            (
                self.new_action,
                self.sample_action,
                self.open_action,
                self.export_action,
                self.save_action,
                self.save_as_action,
            )
        ):
            grid.addWidget(card.button_for(action), index // 2, index % 2)
        card.body.addLayout(grid)
        card.body.addWidget(card.button_for(self.table_action))
        return card

    def _card_action(self, text: str, tooltip: str, shortcut: str = "") -> QAction:
        action = QAction(text, self)
        action.setToolTip(tooltip)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
            key = (
                shortcut.replace("Ctrl", "Strg")
                .replace("Shift", "Umschalt")
                .replace("Return", "Enter")
            )
            action.setToolTip(f"{tooltip} ({key})")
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

    def mark_saved(self, file: str | None = None) -> None:
        """Nach erfolgreichem Speichern oder Öffnen: keine ungespeicherten Änderungen.

        Args:
            file: Gespeicherte oder geöffnete Datei; dorthin speichert Strg+S
                künftig. Die mitgelieferte Beispielkarte bleibt unberührt.
        """
        if file is not None:
            path = Path(file)
            self._file = None if path == sample_project_path() else path
        self._dirty = False
        self._update_title()
        self.settled.emit()

    def _on_rect(self, x0: int, y0: int, x1: int, y1: int, erase: bool) -> None:
        change = self._builder.erase_rect if erase else self._builder.paint_rect
        change((x0, y0), (x1, y1))

    def _on_fill(self, column: int, row: int, erase: bool) -> None:
        change = self._builder.clear_area if erase else self._builder.fill
        change(column, row)

    def _resize_map(self) -> None:
        try:
            self._builder.resize(
                self.columns_box.value(),
                self.rows_box.value(),
                # Qt gibt den Text zurück, nicht den Enum-Wert.
                Anchor(self.anchor_box.currentData()),
            )
        except TileMapError as error:  # Spinboxen verhindern das, aber sicher ist sicher
            self.show_error(str(error))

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
        if self._shown is None:
            image = render_tile_map(tile_map, cell)
        else:
            # Nur das Geänderte: Auf großen Karten dauert alles fast eine Sekunde.
            image = update_tile_map_image(self._shown[1], self._shown[0], tile_map, cell)
        self._shown = (tile_map.copy(), image)
        self.canvas.set_image(image, tile_map.columns, tile_map.rows)
        self.columns_box.setValue(tile_map.columns)
        self.rows_box.setValue(tile_map.rows)

    def _update_title(self) -> None:
        self.setWindowTitle(_title(WINDOW_TITLE, self._file, dirty=self._dirty))

    # --- Aktionen -------------------------------------------------------------

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        return self.ask_yes_no(
            "Änderungen verwerfen?",
            "Die Karte hat ungespeicherte Änderungen. Trotzdem fortfahren?",
        )

    def _announce_discard(self) -> None:
        if self._dirty:
            self.discarding.emit()

    def _new_map(self) -> None:
        if not self._confirm_discard():
            return
        self._announce_discard()
        try:
            self._builder.new_map(self.columns_box.value(), self.rows_box.value())
        except TileMapError as error:  # Spinboxen verhindern das, aber sicher ist sicher
            self.show_error(str(error))
            return
        self._file = None
        self.mark_saved()

    def _open_sample(self) -> None:
        if self._confirm_discard():
            self._announce_discard()
            self.open_file_chosen.emit(str(sample_project_path()))

    def _choose_open_file(self) -> None:
        if not self._confirm_discard():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self, "Baukasten-Karte öffnen", self._last_dir, PROJECT_FILTER
        )
        if path:
            self._last_dir = str(Path(path).parent)
            self._announce_discard()
            self.open_file_chosen.emit(path)

    def _save(self) -> None:
        if self._file is None:
            self._choose_save_file()
        else:
            self.save_file_chosen.emit(str(self._file))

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
            self._announce_discard()
            self.settled.emit()
            event.accept()
        else:
            event.ignore()


def _title(name: str, file: Path | None, *, dirty: bool) -> str:
    """Fenstertitel: Name, Datei (falls schon gespeichert) und * für Ungespeichertes."""
    title = name if file is None else f"{name} \u2013 {file.stem}"
    return f"{title} *" if dirty else title


def _with_suffix(path: str, suffix: str) -> Path:
    """Hängt die Endung an, wenn sie fehlt (Dateidialoge tun das nicht überall)."""
    result = Path(path)
    return result if result.suffix.lower() == suffix else result.with_name(result.name + suffix)
