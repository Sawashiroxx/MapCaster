"""Fenster des Welt-Baukastens: Weltkarte aus Hexfeldern malen.

Wie der Karten-Baukasten meldet das Fenster Dateiwünsche nur per Signal;
Speichern, Öffnen und "Auf den Tisch" verbindet ``world_setup``.
"""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QImage, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from mapcaster.application.world_builder import WorldBuilder, WorldTool
from mapcaster.domain.hex_map import (
    MAX_LABEL_LENGTH,
    MAX_SIZE,
    MIN_SIZE,
    SQRT3,
    HexMap,
    HexMapError,
    HexTerrain,
    Site,
    Way,
)
from mapcaster.ui.card import Card
from mapcaster.ui.hex_renderer import render_hex_map, update_hex_image
from mapcaster.ui.world_canvas import WorldCanvas, WorldMode

WINDOW_TITLE = "Welt-Baukasten"
SIDEBAR_WIDTH = 280
PROJECT_FILTER = "MapCaster-Weltkarte (*.mcworld)"
IMAGE_FILTER = "PNG-Bild (*.png)"
SCENE_FILTER = "MapCaster-Szene (*.mcscene)"
HINT_TEXT = (
    "Links malen, rechts radieren (wird Meer).\n"
    "Straße/Fluss: über die Waben ziehen; rechts nimmt sie weg.\n"
    "Namen: Modus Namen, dann Wabe anklicken.\n"
    "Szene: Wabe anklicken und Szene wählen; am Tisch öffnet sie sich per Klick."
)
# Vorschau: so groß, dass die Karte etwa 1600 px breit wird.
PREVIEW_TARGET_PX = 1600
PREVIEW_MIN_SIZE = 6.0
PREVIEW_MAX_SIZE = 36.0

MODES: tuple[tuple[WorldMode, str, str, str], ...] = (
    (WorldMode.BRUSH, "Pinsel", "P", "Wabe für Wabe malen"),
    (WorldMode.FILL, "Füllen", "F", "Füllt zusammenhängendes gleiches Gelände"),
    (WorldMode.NAME, "Namen", "", "Wabe anklicken und benennen, z. B. eine Stadt"),
    (WorldMode.LINK, "Szene", "", "Wabe mit einer gespeicherten Szene verknüpfen (rechts: lösen)"),
)


def preview_size(columns: int) -> float:
    """Wabengröße der Vorschau: groß genug zum Erkennen, klein genug für Tempo."""
    size = PREVIEW_TARGET_PX / (SQRT3 * (columns + 0.5))
    return max(PREVIEW_MIN_SIZE, min(PREVIEW_MAX_SIZE, size))


class WorldWindow(QMainWindow):
    """Welt-Baukasten mit Werkzeugen links und der Karte rechts.

    Signals:
        open_file_chosen: Weltkarte öffnen (Pfad).
        save_file_chosen: Weltkarte speichern (Pfad).
        export_file_chosen: Als Bild speichern (Pfad).
        show_on_table_requested: Karte im DM-Fenster und am Tisch öffnen.
        discarding: Ungespeichertes wird gleich verworfen (Sicherung aufheben).
        settled: Nichts Ungespeichertes mehr (Sicherung kann weg).
    """

    open_file_chosen = Signal(str)
    save_file_chosen = Signal(str)
    export_file_chosen = Signal(str)
    show_on_table_requested = Signal()
    discarding = Signal()
    settled = Signal()

    def __init__(self, builder: WorldBuilder, parent: QWidget | None = None) -> None:
        """Baut das Fenster auf und zeigt die Karte des Baukastens."""
        super().__init__(parent)
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(1300, 850)
        self._builder = builder
        self.builder = builder
        self._dirty = False
        # Datei, in die Strg+S speichert; ``None``: erst fragen.
        self._file: Path | None = None
        self._shown: tuple[HexMap, QImage, float] | None = None
        self._last_dir = str(Path.home())
        # Viele Waben pro Mausbewegung: einmal neu zeichnen, wenn Qt frei ist.
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(0)
        self._render_timer.timeout.connect(lambda: self._render(self._builder.hex_map))

        self.canvas = WorldCanvas()
        self.canvas.stroke_started.connect(builder.begin_stroke)
        self.canvas.cell_painted.connect(builder.paint)
        self.canvas.cell_erased.connect(builder.erase)
        self.canvas.stroke_finished.connect(builder.end_stroke)
        self.canvas.cell_filled.connect(self._on_fill)
        self.canvas.cell_named.connect(self._on_name)
        self.canvas.cell_linked.connect(self._on_link)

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
        self._render(builder.hex_map)

    # --- Aufbau ---------------------------------------------------------------

    def _create_sidebar(self) -> QScrollArea:
        cards = QWidget()
        cards.setObjectName("sidebar")
        side_layout = QVBoxLayout(cards)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(12)
        self._tool_group = QActionGroup(self)
        self._tool_group.setExclusive(True)
        self.tool_actions: dict[WorldTool, QAction] = {}
        # Datei oben: Speichern und "Auf den Tisch" ohne Bildlauf erreichbar.
        side_layout.addWidget(self._file_card())
        side_layout.addWidget(self._mode_card())
        side_layout.addWidget(self._tool_card("Gelände", tuple((t, t.label) for t in HexTerrain)))
        side_layout.addWidget(self._tool_card("Orte", tuple((s, s.label) for s in Site)))
        side_layout.addWidget(self._tool_card("Wege", tuple((w, w.label) for w in Way)))
        side_layout.addWidget(self._size_card())
        hint = QLabel(HINT_TEXT)
        hint.setObjectName("cardHint")
        hint.setWordWrap(True)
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
        self.mode_actions: dict[WorldMode, QAction] = {}
        row = QGridLayout()
        row.setSpacing(6)
        for index, (mode, text, shortcut, tooltip) in enumerate(MODES):
            action = self._card_action(text, tooltip, shortcut)
            action.setCheckable(True)
            action.triggered.connect(
                lambda _checked=False, chosen=mode: self.canvas.set_mode(chosen)
            )
            group.addAction(action)
            self.mode_actions[mode] = action
            row.addWidget(card.button_for(action), index // 2, index % 2)
        self.mode_actions[WorldMode.BRUSH].setChecked(True)
        card.body.addLayout(row)
        self.undo_action = self._card_action("Rückgängig", "Letzten Schritt zurücknehmen", "Ctrl+Z")
        self.undo_action.triggered.connect(self._builder.undo)
        card.body.addWidget(card.button_for(self.undo_action))
        return card

    def _tool_card(self, title: str, tools: tuple[tuple[WorldTool, str], ...]) -> Card:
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
        self.columns_box = self._size_box(self._builder.hex_map.columns)
        self.rows_box = self._size_box(self._builder.hex_map.rows)
        form.addRow("Spalten", self.columns_box)
        form.addRow("Zeilen", self.rows_box)
        card.body.addLayout(form)
        hint = QLabel("Gilt für „Neu (Meer)“.")
        hint.setObjectName("cardHint")
        card.body.addWidget(hint)
        return card

    def _file_card(self) -> Card:
        card = Card("Datei")
        self.new_action = self._card_action("Neu (Meer)", "Neue Weltkarte; Größe unten einstellen")
        self.new_action.triggered.connect(self._new_map)
        self.open_action = self._card_action("Öffnen …", "Gespeicherte Weltkarte öffnen", "Ctrl+O")
        self.open_action.triggered.connect(self._choose_open_file)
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
            "Auf den Tisch", "In MapCaster öffnen, im Nebel: Du deckst auf", "Ctrl+Return"
        )
        self.table_action.triggered.connect(self.show_on_table_requested.emit)
        grid = QGridLayout()
        grid.setSpacing(6)
        for index, action in enumerate(
            (
                self.new_action,
                self.open_action,
                self.save_action,
                self.save_as_action,
                self.export_action,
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
        box.setSuffix(" Waben")
        return box

    # --- Zustand --------------------------------------------------------------

    @property
    def is_dirty(self) -> bool:
        """Ob es ungespeicherte Änderungen gibt."""
        return self._dirty

    @property
    def render_pending(self) -> bool:
        """Ob eine neue Vorschau noch aussteht."""
        return self._render_timer.isActive()

    def mark_saved(self, file: str | None = None) -> None:
        """Nach Speichern oder Öffnen: keine ungespeicherten Änderungen.

        Args:
            file: Gespeicherte oder geöffnete Datei; dorthin speichert Strg+S künftig.
        """
        if file is not None:
            self._file = Path(file)
        self._dirty = False
        self._update_title()
        self.settled.emit()

    def _announce_discard(self) -> None:
        if self._dirty:
            self.discarding.emit()

    def _choose_tool(self, tool: WorldTool) -> None:
        self._builder.tool = tool

    def _on_fill(self, column: int, row: int, erase: bool) -> None:
        if erase:
            chosen = self._builder.tool
            self._builder.tool = HexTerrain.SEA
            try:
                self._builder.fill(column, row)
            finally:
                self._builder.tool = chosen
        else:
            self._builder.fill(column, row)

    def _on_name(self, column: int, row: int) -> None:
        current = self._builder.hex_map.label(column, row)
        text, accepted = QInputDialog.getText(
            self,
            "Name",
            f"Name dieser Wabe (leer = keiner, höchstens {MAX_LABEL_LENGTH}):",
            text=current,
        )
        if not accepted:
            return
        try:
            self._builder.name(column, row, text)
        except HexMapError as error:
            self.show_error(str(error))

    def _on_link(self, column: int, row: int, unlink: bool) -> None:
        if unlink:
            self._builder.link(column, row, "")
            return
        path, _filter = QFileDialog.getOpenFileName(
            self, "Szene für diese Wabe", self._last_dir, SCENE_FILTER
        )
        if path:
            self._last_dir = str(Path(path).parent)
            try:
                self._builder.link(column, row, str(Path(path).absolute()))
            except HexMapError as error:
                self.show_error(str(error))

    def _on_map_changed(self, _hex_map: HexMap) -> None:
        self._dirty = True
        self._update_title()
        self._render_timer.start()

    def _render(self, hex_map: HexMap) -> None:
        size = preview_size(hex_map.columns)
        shown = self._shown
        new_ways = shown is not None and any(shown[0].ways(way) != hex_map.ways(way) for way in Way)
        if (
            shown is None
            or new_ways
            or (shown[0].columns, shown[0].rows)
            != (
                hex_map.columns,
                hex_map.rows,
            )
        ):
            # Wege sind lange Linienzüge: Ein Stück Neuzeichnen gäbe Knicke.
            image = render_hex_map(hex_map, size)
        else:
            old, image, size = shown
            update_hex_image(image, hex_map, size, _changed_cells(old, hex_map))
        self._shown = (hex_map.copy(), image, size)
        self.canvas.set_image(image, size, hex_map.columns, hex_map.rows)
        self.canvas.set_marks(tuple(hex_map.links()))
        self.columns_box.setValue(hex_map.columns)
        self.rows_box.setValue(hex_map.rows)

    def _update_title(self) -> None:
        title = WINDOW_TITLE if self._file is None else f"{WINDOW_TITLE} \u2013 {self._file.stem}"
        self.setWindowTitle(f"{title} *" if self._dirty else title)

    # --- Aktionen -------------------------------------------------------------

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        return self.ask_yes_no(
            "Änderungen verwerfen?",
            "Die Weltkarte hat ungespeicherte Änderungen. Trotzdem fortfahren?",
        )

    def _new_map(self) -> None:
        if not self._confirm_discard():
            return
        self._announce_discard()
        try:
            self._builder.new_map(self.columns_box.value(), self.rows_box.value())
        except HexMapError as error:  # Spinboxen verhindern das, aber sicher ist sicher
            self.show_error(str(error))
            return
        self._file = None
        self.mark_saved()

    def _choose_open_file(self) -> None:
        if not self._confirm_discard():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self, "Weltkarte öffnen", self._last_dir, PROJECT_FILTER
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
            self, "Weltkarte speichern", self._last_dir, PROJECT_FILTER
        )
        if path:
            self._last_dir = str(Path(path).parent)
            self.save_file_chosen.emit(str(_with_suffix(path, ".mcworld")))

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


def _changed_cells(old: HexMap, new: HexMap) -> list[tuple[int, int]]:
    """Waben, deren Gelände, Ort oder Name sich geändert hat."""
    cells = [
        (column, row)
        for row in range(new.rows)
        for column in range(new.columns)
        if old.terrain(column, row) is not new.terrain(column, row)
    ]
    for way in Way:
        for first, second in old.ways(way) ^ new.ways(way):
            cells.extend((first, second))
    for mapping_old, mapping_new in ((old.sites(), new.sites()), (old.labels(), new.labels())):
        cells.extend(
            cell
            for cell in set(mapping_old) | set(mapping_new)
            if mapping_old.get(cell) != mapping_new.get(cell)
        )
    return cells


def _with_suffix(path: str, suffix: str) -> Path:
    """Hängt die Endung an, wenn sie fehlt."""
    result = Path(path)
    return result if result.suffix.lower() == suffix else result.with_name(result.name + suffix)
