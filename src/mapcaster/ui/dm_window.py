"""Das Kontrollfenster des Spielleiters (DM).

Von hier aus wird alles gesteuert: Karte, Tisch, Nebel, Figuren, Wände, Szenen.
Es zeigt die geladene Karte (oder einen Hinweis, solange keine geladen ist),
das Menü "Datei" zum Öffnen einer Karte und zum Beenden sowie das Menü
"Ansicht" zur Theme-Auswahl.
"""

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence, QPixmap, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from mapcaster import __version__
from mapcaster.application.display_profile import ROTATIONS
from mapcaster.application.fog_tools import FogTool
from mapcaster.application.themes import Theme
from mapcaster.domain.battle_map import SUPPORTED_MAP_SUFFIXES, VTT_MAP_SUFFIXES
from mapcaster.domain.display import Display
from mapcaster.domain.initiative import MAX_SCORE, MIN_SCORE
from mapcaster.domain.keystone import Keystone
from mapcaster.domain.token import MAX_HP, Condition, Token
from mapcaster.domain.units import Units
from mapcaster.ui.combat_panel import CombatPanel
from mapcaster.ui.condition_dialog import ConditionDialog
from mapcaster.ui.effect_dialog import EffectDialog
from mapcaster.ui.fog_panel import FogPanel
from mapcaster.ui.grid_panel import GridPanel
from mapcaster.ui.initiative_panel import InitiativePanel
from mapcaster.ui.keystone_dialog import KeystoneDialog
from mapcaster.ui.map_view import MapView
from mapcaster.ui.margin_dialog import MarginDialog
from mapcaster.ui.notice_panel import NoticePanel
from mapcaster.ui.sample_map import sample_map_path
from mapcaster.ui.search_dialog import RevealDialog, SearchDialog
from mapcaster.ui.table_panel import TablePanel
from mapcaster.ui.token_dialog import TokenDialog, TokenValues
from mapcaster.ui.token_panel import TokenPanel
from mapcaster.ui.travel_panel import TravelPanel, WorldReturnPanel
from mapcaster.ui.wall_panel import WallPanel

PLACEHOLDER_TEXT = (
    "Noch keine Karte geladen.\n\nZum Ausprobieren: Datei \u2192 Beispielkarte öffnen"
)
QUIT_SHORTCUT = "Ctrl+Q"

# Breite der Seitenleiste mit den Flächen "Nebel" und "Raster".
# Luft zwischen Inhalt und Bildlaufleiste (Pixel).
SIDEBAR_SLACK = 6
SIDEBAR_WIDTH = 270
OPEN_MAP_SHORTCUT = "Ctrl+O"
SAVE_SCENE_SHORTCUT = "Ctrl+S"
SAVE_SCENE_AS_SHORTCUT = "Ctrl+Shift+S"
OPEN_SCENE_SHORTCUT = "Ctrl+Shift+O"
UNDO_SHORTCUT = "Ctrl+Z"
SHOW_BEAMER_SHORTCUT = "F9"
ZOOM_IN_SHORTCUTS = ("Ctrl++", "Ctrl+=")
ZOOM_OUT_SHORTCUT = "Ctrl+-"
ZOOM_RESET_SHORTCUT = "Ctrl+0"
SCENE_FILE_FILTER = "MapCaster-Szenen (*.mcscene)"
CALIBRATION_QUESTION = (
    "Auf dem Tisch ist jetzt eine weiße Linie zu sehen.\n"
    "Miss sie mit einem Lineal von Ende zu Ende\n"
    "und trag die Länge in {unit} ein:"
)
CALIBRATION_DEFAULT_CM = 30.0
CALIBRATION_MAX_CM = 1000.0
# Zoll sind größer als Zentimeter, deshalb eine Stelle mehr.
CALIBRATION_DECIMALS = {Units.METRIC: 1, Units.IMPERIAL: 2}
_IMAGES = " ".join(f"*.{suffix}" for suffix in sorted(SUPPORTED_MAP_SUFFIXES))
_VTT = " ".join(f"*.{suffix}" for suffix in sorted(VTT_MAP_SUFFIXES))
MAP_FILE_FILTER = (
    f"Karten ({_IMAGES} {_VTT});;Kartenbilder ({_IMAGES});;"
    f"Universal VTT mit Wänden und Türen ({_VTT})"
)
HANDOUT_FILTER = f"Bilder ({_IMAGES})"
NO_RECENT_TEXT = "Noch keine. Mit Szene speichern (Strg+S) legst du welche an."
NO_HISTORY_TEXT = "Noch keine. Entstehen, wenn du ohne Speichern die Karte wechselst."


class DmWindow(QMainWindow):
    """Hauptfenster für den Spielleiter.

    Das Fenster entscheidet nichts selbst. Es meldet Wünsche per Signal,
    die Anwendung (``app.py``) setzt sie um.

    Signals:
        closed: Das Fenster wurde geschlossen. Die Anwendung beendet sich dann,
            auch wenn das Beamer-Fenster noch offen ist.
        theme_selected: Der Nutzer hat ein Theme gewählt (Kennung als Text).
        map_file_chosen: Der Nutzer hat eine Kartendatei gewählt (Pfad als Text).
        update_check_requested: Der Nutzer will jetzt nach Updates suchen.
        auto_update_toggled: "Beim Start nach Updates suchen" wurde umgeschaltet.
        fog_tool_selected: Ein Nebel-Werkzeug wurde gewählt (``FogTool.value``).
        brush_radius_changed: Neuer Pinselradius in Kartenpixeln.
        reveal_all_requested: "Alles aufdecken" wurde bestätigt.
        hide_all_requested: "Alles verdecken" wurde bestätigt.
        undo_requested: Strg+Z / *Bearbeiten → Rückgängig*.
        scene_save_requested: Strg+S: in die offene Szene speichern (ohne Datei: fragen).
        scene_save_chosen: Szene unter diesem Pfad speichern (endet auf ``.mcscene``).
        scene_open_chosen: Diese Szenendatei öffnen.
        restore_last_requested: Die automatisch gesicherte letzte Sitzung laden.
        restore_previous_requested: Die beim Start abgelehnte Sitzung laden.
        history_chosen: Einen früheren Stand (Pfad) öffnen.
        beamer_show_requested: Beamer-Fenster (wieder) zeigen.
        beamer_display_chosen: Bildschirm für den Beamer (Name, leer = automatisch).
        rotation_chosen: Drehung des Tisch-Bilds in Grad.
        keystone_requested: Ecken des Tisch-Bilds anpassen.
        margins_requested: Schwarzen Rand am Tisch einstellen.
        combat_toggled: Kampf-Werkzeuge zeigen (``True``) oder nicht.
        units_chosen: Maßeinheiten gewählt (``Units.value``).
    """

    closed = Signal()
    theme_selected = Signal(str)
    map_file_chosen = Signal(str)
    builder_requested = Signal()
    world_requested = Signal()
    update_check_requested = Signal()
    auto_update_toggled = Signal(bool)
    fog_tool_selected = Signal(str)
    brush_radius_changed = Signal(int)
    reveal_all_requested = Signal()
    hide_all_requested = Signal()
    scene_save_requested = Signal()
    scene_save_chosen = Signal(str)
    undo_requested = Signal()
    scene_open_chosen = Signal(str)
    restore_last_requested = Signal()
    restore_previous_requested = Signal()
    history_chosen = Signal(str)
    beamer_show_requested = Signal()
    beamer_display_chosen = Signal(str)
    rotation_chosen = Signal(int)
    keystone_requested = Signal()
    margins_requested = Signal()
    combat_toggled = Signal(bool)
    units_chosen = Signal(str)

    def __init__(
        self,
        themes: Sequence[Theme],
        current_theme_id: str,
        *,
        check_for_updates: bool = True,
    ) -> None:
        """Baut Menü und Inhalt des Fensters auf.

        Args:
            themes: Alle wählbaren Themes, in Menü-Reihenfolge.
            current_theme_id: Kennung des aktiven Themes (wird im Menü abgehakt).
            check_for_updates: Ob "Beim Start nach Updates suchen" abgehakt ist.
        """
        super().__init__()
        self._close_guards: list[Callable[[], bool]] = []
        self._units = Units.METRIC
        self.setWindowTitle(f"MapCaster {__version__}")
        self.resize(1024, 768)

        placeholder = QLabel(PLACEHOLDER_TEXT)
        placeholder.setObjectName("placeholder")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.map_view = MapView(interactive=True)

        # Seite 0: Hinweis ohne Karte, Seite 1: Karte.
        self._pages = QStackedWidget()
        self._pages.addWidget(placeholder)
        self._pages.addWidget(self.map_view)

        self.fog_panel = FogPanel()
        self.grid_panel = GridPanel()
        self.token_panel = TokenPanel()
        self.wall_panel = WallPanel()
        self.table_panel = TablePanel()
        self.combat_panel = CombatPanel()
        self.combat_panel.setVisible(False)
        self.initiative_panel = InitiativePanel()
        self.initiative_panel.setVisible(False)
        self.notice_panel = NoticePanel()
        self.travel_panel = TravelPanel()
        self.travel_panel.setVisible(False)
        self.world_return_panel = WorldReturnPanel()
        self._connect_fog_panel()
        self._connect_wall_panel()
        # Ohne Karte gibt es keinen Nebel, keine Figuren und keine Wände zu bearbeiten.
        for panel in self._map_panels:
            panel.setEnabled(False)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        layout.addWidget(self._create_sidebar())
        layout.addWidget(self._pages, stretch=1)
        self.setCentralWidget(central)

        self._theme_actions: dict[str, QAction] = {}
        self._create_file_menu()
        self._create_edit_menu()
        self._create_view_menu(themes)
        self._create_beamer_menu()
        self._create_help_menu(check_for_updates=check_for_updates)
        self.set_current_theme(current_theme_id)

    def _create_sidebar(self) -> QScrollArea:
        """Alle Flächen untereinander, bei Bedarf mit Bildlauf."""
        cards = QWidget()
        cards.setObjectName("sidebar")
        side_layout = QVBoxLayout(cards)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(12)
        # Ganz oben: Ein Hinweis soll nicht unten in der Leiste untergehen.
        side_layout.addWidget(self.notice_panel)
        side_layout.addWidget(self.world_return_panel)
        side_layout.addWidget(self.table_panel)
        # Nur auf der Weltkarte zu sehen, dort aber das wichtigste Werkzeug.
        side_layout.addWidget(self.travel_panel)
        side_layout.addWidget(self.fog_panel)
        side_layout.addWidget(self.token_panel)
        side_layout.addWidget(self.combat_panel)
        side_layout.addWidget(self.initiative_panel)
        side_layout.addWidget(self.wall_panel)
        side_layout.addWidget(self.grid_panel)
        side_layout.addStretch()
        # Auf kleinen Bildschirmen passen nicht alle Flächen untereinander.
        sidebar = QScrollArea()
        sidebar.setObjectName("sidebarScroll")
        sidebar.setWidget(cards)
        sidebar.setWidgetResizable(True)
        sidebar.setFrameShape(QFrame.Shape.NoFrame)
        sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._sidebar = sidebar
        self._fit_sidebar()
        return sidebar

    def _fit_sidebar(self) -> None:
        """Leiste so breit wie die breiteste Fläche, auch die gerade ausgeblendeten.

        Ist eine Fläche breiter als die Leiste, schneidet die Leiste alle Flächen
        rechts ab (je nach Schrift und Windows-Skalierung verschieden).
        """
        panels = (self.notice_panel, self.table_panel, *self._map_panels, self.grid_panel)
        panels += (self.travel_panel, self.world_return_panel)
        widest = max(panel.minimumSizeHint().width() for panel in panels)
        scrollbar = self._sidebar.verticalScrollBar().sizeHint().width()
        self._sidebar.setFixedWidth(max(SIDEBAR_WIDTH, widest + scrollbar + SIDEBAR_SLACK))

    def show_notice(self, text: str | None) -> None:
        """Zeigt oben in der Seitenleiste einen Hinweis (``None`` blendet ihn aus)."""
        self.notice_panel.show_notice(text)
        if text is not None:
            self._sidebar.verticalScrollBar().setValue(0)

    def show_map(self, pixmap: QPixmap) -> None:
        """Zeigt eine Karte an Stelle des Hinweistexts und schaltet die Nebel-Werkzeuge frei.

        Args:
            pixmap: Das Kartenbild.
        """
        self.map_view.set_pixmap(pixmap)
        self._pages.setCurrentWidget(self.map_view)
        for panel in self._map_panels:
            panel.setEnabled(True)
        for action in self.combat_panel.tool_actions.values():
            action.setEnabled(True)

    @property
    def _map_panels(self) -> tuple[QWidget, ...]:
        return (
            self.fog_panel,
            self.token_panel,
            self.wall_panel,
            self.combat_panel,
            self.initiative_panel,
        )

    def _connect_wall_panel(self) -> None:
        """Wand-Werkzeug an die Karte; ein Nebel-Werkzeug schaltet es wieder ab."""
        panel = self.wall_panel
        panel.tool_changed.connect(self._on_wall_tool)
        panel.clear_action.triggered.connect(self._confirm_clear_walls)

    def _on_wall_tool(self, tool: str) -> None:
        if tool:
            self.combat_panel.release_tool()
        self.map_view.set_wall_tool(tool or None)

    def _confirm_clear_walls(self) -> None:
        if self.ask_yes_no("Wände", "Alle Wände dieser Karte löschen?"):
            self.wall_panel.clear_requested.emit()

    def _connect_fog_panel(self) -> None:
        """Leitet die Nebel-Fläche an die Signale des Fensters weiter."""
        panel = self.fog_panel
        panel.tool_selected.connect(self._on_fog_tool)
        panel.brush_radius_changed.connect(self.brush_radius_changed.emit)
        panel.reveal_all_clicked.connect(self._confirm_reveal_all)
        panel.hide_all_clicked.connect(self._confirm_hide_all)

    def _on_fog_tool(self, tool_value: str) -> None:
        tool = FogTool(tool_value)
        self.map_view.set_brush_mode(brush=tool.is_brush)
        self.map_view.set_fog_locked(tool is FogTool.OFF)
        # Wer ein Nebel-Werkzeug wählt, will nicht mehr Wände zeichnen.
        self.wall_panel.release_tool()
        self.combat_panel.release_tool()
        self.travel_panel.release_tool()
        self.fog_tool_selected.emit(tool.value)

    def _confirm_reveal_all(self) -> None:
        # Bestätigen: Die Spieler sehen sonst sofort die ganze Karte.
        if self.ask_yes_no("Alles aufdecken", "Die ganze Karte für die Spieler aufdecken?"):
            self.reveal_all_requested.emit()

    def _confirm_hide_all(self) -> None:
        if self.ask_yes_no("Alles verdecken", "Die ganze Karte wieder verdecken?"):
            self.hide_all_requested.emit()

    def ask_text(self, title: str, label: str, text: str) -> str | None:
        """Mehrzeiliger Text, z. B. Notizen. ``None``, wenn abgebrochen wurde."""
        value, accepted = QInputDialog.getMultiLineText(self, title, label, text)
        return value if accepted else None

    def ask_token_values(self, token: Token) -> TokenValues | None:
        """Fragt Werte einer Figur ab. ``None``, wenn abgebrochen wurde."""
        dialog = TokenDialog(token, self, self._units)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        values = dialog.values()
        dialog.deleteLater()
        return values if accepted else None

    def ask_conditions(self, token: Token) -> tuple[Condition, ...] | None:
        """Fragt die Zustände einer Figur ab. ``None``, wenn abgebrochen wurde."""
        dialog = ConditionDialog(token, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        conditions = dialog.conditions()
        dialog.deleteLater()
        return conditions if accepted else None

    def set_combat_visible(self, visible: bool) -> None:
        """Blendet die Kampf-Werkzeuge ein oder aus und hakt das Menü passend ab."""
        self.combat_action.setChecked(visible)
        self.combat_panel.setVisible(visible)
        self.initiative_panel.setVisible(visible)

    def ask_search(self, name: str, radius: int) -> tuple[int, int] | None:
        """Fragt Wurf und Radius (Felder) ab. ``None``, wenn abgebrochen wurde."""
        dialog = SearchDialog(name, radius, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        values = dialog.values()
        dialog.deleteLater()
        return values if accepted else None

    def ask_reveal(self, text: str, rows: Sequence[tuple[int, str]]) -> tuple[int, ...] | None:
        """Bietet Gefundenes zum Aufdecken an. ``None``, wenn abgebrochen wurde."""
        dialog = RevealDialog(text, rows, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        chosen = dialog.chosen()
        dialog.deleteLater()
        return chosen if accepted else None

    def ask_damage(self, token: Token) -> int | None:
        """Fragt Schaden ab (Heilung negativ). ``None``, wenn abgebrochen wurde."""
        value, accepted = QInputDialog.getInt(
            self,
            "Schaden",
            f"{token.name}: TP {token.hp} / {token.hp_max}\n\n"
            "Schaden eintragen, z. B. 7. Heilung mit Minus, z. B. -5.",
            0,
            -MAX_HP,
            MAX_HP,
        )
        return value if accepted else None

    def ask_handout_file(self) -> str | None:
        """Fragt nach dem Bild für die Spieler. ``None``, wenn abgebrochen wurde."""
        path, _filter = QFileDialog.getOpenFileName(self, "Handout zeigen", "", HANDOUT_FILTER)
        return path or None

    def ask_effect(self, name: str) -> tuple[str, int] | None:
        """Fragt Name und Runden eines Effekts ab. ``None``, wenn abgebrochen wurde."""
        dialog = EffectDialog(name, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        values = dialog.values()
        dialog.deleteLater()
        return values if accepted else None

    def ask_initiative(self, name: str, suggestion: int) -> int | None:
        """Fragt den Initiative-Wurf ab. ``None``, wenn abgebrochen wurde."""
        value, accepted = QInputDialog.getInt(
            self, "Initiative", f"Initiative von {name}:", suggestion, MIN_SCORE, MAX_SCORE
        )
        return value if accepted else None

    def ask_calibration_cm(self) -> float | None:
        """Fragt die gemessene Länge der Kalibrierlinie ab.

        Returns:
            Länge in Zentimetern oder ``None``, wenn abgebrochen wurde.
        """
        units = self._units
        value, accepted = QInputDialog.getDouble(
            self,
            "Tisch kalibrieren",
            CALIBRATION_QUESTION.format(unit=units.short_name),
            units.from_cm(CALIBRATION_DEFAULT_CM),
            0.1,
            units.from_cm(CALIBRATION_MAX_CM),
            CALIBRATION_DECIMALS[units],
        )
        return units.to_cm(value) if accepted else None

    def set_units(self, units: Units) -> None:
        """Zeigt Entfernungen und Längen in diesen Einheiten."""
        self._units = units
        self.map_view.set_units(units)
        self.grid_panel.set_units(units)
        self.token_panel.sight_box.set_units(units)
        self.token_panel.light_box.set_units(units)
        for action in self._units_group.actions():
            action.setChecked(action.data() == units.value)

    @property
    def units(self) -> Units:
        """Die eingestellten Maßeinheiten."""
        return self._units

    def show_error(self, message: str) -> None:
        """Zeigt dem Nutzer eine Fehlermeldung.

        Args:
            message: Verständlicher Text, was schiefging.
        """
        QMessageBox.warning(self, "MapCaster", message)

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Name von Qt
        """Neues Aussehen (Theme): Schriften und Ränder ändern die nötige Leistenbreite."""
        super().changeEvent(event)
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange):
            self._fit_sidebar()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Name von Qt
        """Beim Zeigen sind die Schriften bekannt: Leistenbreite anpassen."""
        super().showEvent(event)
        self._fit_sidebar()

    def set_current_theme(self, theme_id: str) -> None:
        """Hakt das Theme im Menü ab, ohne ``theme_selected`` auszulösen.

        Args:
            theme_id: Kennung des aktiven Themes.
        """
        action = self._theme_actions.get(theme_id)
        if action is not None:
            action.setChecked(True)

    def _create_file_menu(self) -> None:
        """Legt das Menü "Datei" mit "Karte öffnen" und "Beenden" an."""
        open_action = QAction("Karte &öffnen …", self)
        open_action.setShortcut(QKeySequence(OPEN_MAP_SHORTCUT))
        open_action.triggered.connect(self._ask_for_map_file)

        builder_action = QAction("Karten-Bau&kasten …", self)
        builder_action.setShortcut(QKeySequence("Ctrl+B"))
        builder_action.setToolTip("Eigene Karten Feld für Feld bauen")
        builder_action.triggered.connect(self.builder_requested.emit)

        world_action = QAction("We&lt-Baukasten …", self)
        world_action.setShortcut(QKeySequence("Ctrl+Shift+B"))
        world_action.setToolTip("Weltkarte aus Hexfeldern malen: Gelände, Orte, Namen")
        world_action.triggered.connect(self.world_requested.emit)

        sample_action = QAction("&Beispielkarte öffnen", self)
        sample_action.setToolTip("Mitgelieferte Testkarte, 25 x 18 Felder zu 100 px")
        sample_action.triggered.connect(lambda: self.map_file_chosen.emit(str(sample_map_path())))

        save_scene_action = QAction("Szene &speichern", self)
        save_scene_action.setShortcut(QKeySequence(SAVE_SCENE_SHORTCUT))
        save_scene_action.setToolTip(
            "In die offene Szene speichern; fragt nur, wenn noch keine Datei dazu gehört"
        )
        save_scene_action.triggered.connect(self.scene_save_requested.emit)

        save_as_action = QAction("Szene speichern &unter …", self)
        save_as_action.setShortcut(QKeySequence(SAVE_SCENE_AS_SHORTCUT))
        save_as_action.setToolTip("Karte, Nebel, Raster und Ausschnitt in eine neue Datei")
        save_as_action.triggered.connect(self._ask_for_scene_save)

        open_scene_action = QAction("S&zene öffnen …", self)
        open_scene_action.setShortcut(QKeySequence(OPEN_SCENE_SHORTCUT))
        open_scene_action.triggered.connect(self._ask_for_scene_file)

        self.recent_menu = QMenu("Zuletzt benutzte Sze&nen", self)
        self.show_recent_scenes(())

        quit_action = QAction("B&eenden", self)
        # Fest auf Strg+Q statt plattformabhängigem Standard: gleich auf Windows und Linux.
        quit_action.setShortcut(QKeySequence(QUIT_SHORTCUT))
        quit_action.triggered.connect(self.close)

        self._create_restore_menu()

        file_menu = self.menuBar().addMenu("&Datei")
        file_menu.addAction(open_action)
        file_menu.addAction(sample_action)
        file_menu.addSeparator()
        file_menu.addAction(save_scene_action)
        file_menu.addAction(save_as_action)
        file_menu.addAction(open_scene_action)
        file_menu.addMenu(self.recent_menu)
        file_menu.addMenu(self.restore_menu)
        file_menu.addSeparator()
        file_menu.addAction(builder_action)
        file_menu.addAction(world_action)
        file_menu.addSeparator()
        file_menu.addAction(quit_action)

    def _create_restore_menu(self) -> None:
        """*Datei → Wiederherstellen*: was nach einem Absturz oder Versehen hilft."""
        restore_action = QAction("&Letzte Sitzung fortsetzen", self)
        restore_action.setToolTip("Lädt den automatisch gesicherten Stand")
        restore_action.triggered.connect(self.restore_last_requested.emit)

        previous_action = QAction("&Abgelehnte Sitzung öffnen", self)
        previous_action.setToolTip("Die Sitzung, die beim Start nicht fortgesetzt wurde")
        previous_action.triggered.connect(self.restore_previous_requested.emit)

        self.history_menu = QMenu("&Frühere Stände", self)
        self.show_history(())

        self.restore_menu = QMenu("&Wiederherstellen", self)
        self.restore_menu.addAction(restore_action)
        self.restore_menu.addAction(previous_action)
        self.restore_menu.addMenu(self.history_menu)

    def show_recent_scenes(self, paths: Sequence[str]) -> None:
        """Füllt *Datei → Zuletzt benutzte Szenen*, die neueste zuerst."""
        self.recent_menu.clear()
        self.recent_menu.setToolTipsVisible(True)
        for path in paths:
            # "&" im Namen wäre sonst eine Tastenmarkierung.
            action = QAction(Path(path).stem.replace("&", "&&"), self.recent_menu)
            action.setToolTip(path)
            action.triggered.connect(lambda _checked=False, path=path: self._open_recent(path))
            self.recent_menu.addAction(action)
        if not paths:
            _add_hint(self.recent_menu, NO_RECENT_TEXT)

    def show_history(self, entries: Sequence[tuple[str, str]]) -> None:
        """Füllt *Wiederherstellen → Frühere Stände* mit (Text, Pfad), neueste zuerst."""
        self.history_menu.clear()
        for text, path in entries:
            action = QAction(text.replace("&", "&&"), self.history_menu)
            action.triggered.connect(lambda _checked=False, path=path: self._open_history(path))
            self.history_menu.addAction(action)
        if not entries:
            _add_hint(self.history_menu, NO_HISTORY_TEXT)

    def _open_history(self, path: str) -> None:
        self.history_chosen.emit(path)

    def _open_recent(self, path: str) -> None:
        self.scene_open_chosen.emit(path)

    def _ask_for_map_file(self) -> None:
        """Öffnet den Dateidialog und meldet die gewählte Datei per Signal."""
        path, _filter = QFileDialog.getOpenFileName(self, "Karte öffnen", "", MAP_FILE_FILTER)
        # Leerer Pfad = Dialog abgebrochen.
        if path:
            self.map_file_chosen.emit(path)

    def ask_scene_save_path(self) -> str | None:
        """Fragt nach der Datei für die Szene. ``None``, wenn abgebrochen wurde."""
        path, _filter = QFileDialog.getSaveFileName(
            self, "Szene speichern unter", "", SCENE_FILE_FILTER
        )
        if not path:
            return None
        if not path.lower().endswith(".mcscene"):
            path += ".mcscene"
        return path

    def _ask_for_scene_save(self) -> None:
        path = self.ask_scene_save_path()
        if path is not None:
            self.scene_save_chosen.emit(path)

    def show_scene_file(self, path: str | None) -> None:
        """Zeigt im Fenstertitel, in welche Szene Strg+S speichert (``None``: keine)."""
        title = f"MapCaster {__version__}"
        if path is not None:
            title += f" \u2013 {Path(path).stem}"
        self.setWindowTitle(title)

    def _ask_for_scene_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Szene öffnen", "", SCENE_FILE_FILTER)
        if path:
            self.scene_open_chosen.emit(path)

    def _create_edit_menu(self) -> None:
        """Menü "Bearbeiten": Rückgängig."""
        undo_action = QAction("&Rückgängig", self)
        undo_action.setShortcut(QKeySequence(UNDO_SHORTCUT))
        undo_action.setToolTip(
            "Nimmt die letzte Aktion zurück: Nebel, Figur, Wand, Tür oder Fläche"
        )
        undo_action.triggered.connect(self.undo_requested.emit)
        self.menuBar().addMenu("&Bearbeiten").addAction(undo_action)
        self.undo_action = undo_action

    def _create_view_menu(self, themes: Sequence[Theme]) -> None:
        """Legt "Ansicht > Theme" mit einem Eintrag pro Theme an."""
        # Oben, was am Spielabend gebraucht wird; unten, was man einmal einstellt.
        view_menu = self.menuBar().addMenu("&Ansicht")
        zoom_in = QAction("&Vergrößern", self)
        zoom_in.setShortcuts([QKeySequence(keys) for keys in ZOOM_IN_SHORTCUTS])
        zoom_in.triggered.connect(self.map_view.zoom_in)
        zoom_out = QAction("Verklei&nern", self)
        zoom_out.setShortcut(QKeySequence(ZOOM_OUT_SHORTCUT))
        zoom_out.triggered.connect(self.map_view.zoom_out)
        zoom_reset = QAction("&Ganze Karte", self)
        zoom_reset.setShortcut(QKeySequence(ZOOM_RESET_SHORTCUT))
        zoom_reset.triggered.connect(self.map_view.reset_zoom)
        for action in (zoom_in, zoom_out, zoom_reset):
            view_menu.addAction(action)
        view_menu.addSeparator()
        self.combat_action = QAction("&Kampf-Werkzeuge", self)
        self.combat_action.setCheckable(True)
        self.combat_action.setToolTip("Messen, Flächen für Zauber und Initiative")
        self.combat_action.toggled.connect(self.combat_panel.setVisible)
        self.combat_action.toggled.connect(self.initiative_panel.setVisible)
        self.combat_action.toggled.connect(self.combat_toggled.emit)
        view_menu.addAction(self.combat_action)
        # Kürzel wirken auch bei ausgeblendeter Fläche und blenden sie dann ein,
        # aber erst mit Karte (wie alle Kartenwerkzeuge).
        for action in self.combat_panel.tool_actions.values():
            if not action.shortcut().isEmpty():
                self.addAction(action)
            action.setEnabled(self._pages.currentWidget() is self.map_view)
            action.triggered.connect(lambda: self.combat_action.setChecked(True))
        view_menu.addSeparator()
        theme_menu = view_menu.addMenu("&Theme")
        # Exklusive Gruppe: Es ist immer genau ein Theme abgehakt.
        group = QActionGroup(self)
        group.setExclusive(True)
        for theme in themes:
            action = QAction(theme.display_name, self)
            action.setCheckable(True)
            action.setData(theme.theme_id)
            group.addAction(action)
            theme_menu.addAction(action)
            self._theme_actions[theme.theme_id] = action
        units_menu = view_menu.addMenu("&Maßeinheiten")
        self._units_group = QActionGroup(self)
        self._units_group.setExclusive(True)
        for units in Units:
            action = QAction(units.label, self)
            action.setCheckable(True)
            action.setData(units.value)
            action.setChecked(units is self._units)
            self._units_group.addAction(action)
            units_menu.addAction(action)
        self._units_group.triggered.connect(
            lambda action: self.units_chosen.emit(str(action.data()))
        )
        # triggered kommt nur bei Klicks des Nutzers, nicht bei setChecked().
        group.triggered.connect(self._on_theme_action)

    def _create_beamer_menu(self) -> None:
        """Legt "Tisch" an: alles, um Beamer oder Fernseher im Tisch einzurichten."""
        show_action = QAction("Tisch-Fenster &zeigen", self)
        show_action.setShortcut(QKeySequence(SHOW_BEAMER_SHORTCUT))
        show_action.setToolTip("Holt das Bild für den Tisch zurück, z. B. nach Alt+F4")
        show_action.triggered.connect(self.beamer_show_requested.emit)
        menu = self.menuBar().addMenu("&Tisch")
        menu.addAction(show_action)
        self.display_menu = menu.addMenu("&Bildschirm")
        self._display_group = QActionGroup(self)
        self._display_group.setExclusive(True)
        self._display_group.triggered.connect(
            lambda action: self.beamer_display_chosen.emit(str(action.data()))
        )

        self._rotation_group = QActionGroup(self)
        self._rotation_group.setExclusive(True)
        rotation_menu = menu.addMenu("Bild &drehen")
        for degrees in ROTATIONS:
            action = QAction(f"{degrees}°" if degrees else "Nicht gedreht", self)
            action.setCheckable(True)
            action.setData(degrees)
            action.setChecked(degrees == 0)
            self._rotation_group.addAction(action)
            rotation_menu.addAction(action)
        self._rotation_group.triggered.connect(
            lambda action: self.rotation_chosen.emit(int(action.data()))
        )

        keystone_action = QAction("&Ecken anpassen …", self)
        keystone_action.setToolTip("Schräg stehenden Beamer entzerren")
        keystone_action.triggered.connect(self.keystone_requested.emit)
        menu.addAction(keystone_action)
        margins_action = QAction("&Rand …", self)
        margins_action.setToolTip("Schwarzer Rand, z. B. unter dem Tischrahmen")
        margins_action.triggered.connect(self.margins_requested.emit)
        menu.addAction(margins_action)
        menu.addSeparator()
        # Dieselbe Aktion wie in der Fläche "Raster": Einrichten steht hier beisammen.
        menu.addAction(self.grid_panel.calibrate_action)

    def ask_margins(
        self, margins_cm: tuple[float, ...], on_change: Callable[[tuple[float, ...]], None]
    ) -> tuple[float, ...] | None:
        """Lässt den DM den Rand je Seite einstellen (cm), mit Vorschau auf dem Tisch.

        Returns:
            Die neuen Ränder oder ``None``, wenn abgebrochen wurde.
        """
        dialog = MarginDialog(margins_cm, self._units, self)
        dialog.changed.connect(on_change)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        chosen = dialog.margins_cm()
        dialog.deleteLater()
        return chosen if accepted else None

    def ask_keystone(
        self, keystone: Keystone, on_change: Callable[[Keystone], None]
    ) -> Keystone | None:
        """Lässt den DM die Ecken anpassen.

        Args:
            keystone: Jetzige Lage.
            on_change: Erfährt jede Änderung sofort (Vorschau auf dem Tisch).

        Returns:
            Die neue Lage oder ``None``, wenn abgebrochen wurde.
        """
        dialog = KeystoneDialog(keystone, self)
        dialog.changed.connect(on_change)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        result = dialog.keystone
        dialog.deleteLater()
        return result if accepted else None

    def show_rotation(self, degrees: int) -> None:
        """Hakt die Drehung im Menü ab, ohne sie zurückzumelden."""
        for action in self._rotation_group.actions():
            action.setChecked(action.data() == degrees)

    def show_displays(self, displays: Sequence[Display], chosen: str | None) -> None:
        """Füllt *Tisch → Bildschirm* neu und hakt die Wahl ab.

        Args:
            displays: Alle angeschlossenen Bildschirme.
            chosen: Gewählter Name oder ``None`` für "automatisch". Ein gerade
                nicht angeschlossener Bildschirm bleibt als Eintrag sichtbar.
        """
        for action in self._display_group.actions():
            self._display_group.removeAction(action)
            action.deleteLater()
        self.display_menu.clear()
        entries = [("Automatisch", "")]
        for display in displays:
            # Ohne Namen lässt sich ein Bildschirm nicht wiederfinden.
            if not display.name:
                continue
            text = f"{display.name} ({display.width} x {display.height})"
            if display.is_primary:
                text += ", Hauptbildschirm"
            entries.append((text, display.name))
        if chosen is not None and chosen not in {name for _text, name in entries}:
            entries.append((f"{chosen} (nicht angeschlossen)", chosen))
        for text, name in entries:
            # "&" im Namen wäre sonst eine Tastenmarkierung.
            action = QAction(text.replace("&", "&&"), self)
            action.setCheckable(True)
            action.setData(name)
            action.setChecked(name == (chosen or ""))
            self._display_group.addAction(action)
            self.display_menu.addAction(action)

    def _create_help_menu(self, *, check_for_updates: bool) -> None:
        """Legt "Hilfe" mit Update-Suche und "Über MapCaster" an."""
        check_action = QAction("Nach &Updates suchen …", self)
        check_action.triggered.connect(self.update_check_requested.emit)

        auto_action = QAction("Beim &Start nach Updates suchen", self)
        auto_action.setCheckable(True)
        auto_action.setChecked(check_for_updates)
        auto_action.toggled.connect(self.auto_update_toggled.emit)

        about_action = QAction("Ü&ber MapCaster", self)
        about_action.triggered.connect(self._show_about)

        help_menu = self.menuBar().addMenu("&Hilfe")
        help_menu.addAction(check_action)
        help_menu.addAction(auto_action)
        help_menu.addSeparator()
        help_menu.addAction(about_action)

    def _show_about(self) -> None:
        """Zeigt Version und Lizenz."""
        QMessageBox.about(
            self,
            "Über MapCaster",
            f"<b>MapCaster {__version__}</b><br>"
            "Battlemaps per Beamer auf den Spieltisch.<br><br>"
            "© 2026 Joshua Blum<br>"
            "Kostenlos für private, nicht-kommerzielle Nutzung "
            "(PolyForm Noncommercial 1.0.0).<br>"
            '<a href="https://github.com/Sawashiroxx/MapCaster">'
            "github.com/Sawashiroxx/MapCaster</a>",
        )

    def ask_yes_no(self, title: str, text: str, details: str = "") -> bool:
        """Stellt dem Nutzer eine Ja/Nein-Frage.

        Args:
            title: Fenstertitel.
            text: Die Frage.
            details: Optionaler Zusatztext (aufklappbar).

        Returns:
            ``True`` bei "Ja".
        """
        box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=self)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.Yes)
        if details:
            box.setDetailedText(details)
        return box.exec() == QMessageBox.StandardButton.Yes

    def show_info(self, message: str) -> None:
        """Zeigt dem Nutzer einen Hinweis.

        Args:
            message: Der Text.
        """
        QMessageBox.information(self, "MapCaster", message)

    def _on_theme_action(self, action: QAction) -> None:
        """Leitet die Theme-Wahl als Signal weiter."""
        self.theme_selected.emit(str(action.data()))

    def add_close_guard(self, guard: Callable[[], bool]) -> None:
        """Wird vor dem Schließen gefragt; ``False`` hält MapCaster offen.

        Damit kann z. B. der Baukasten vor ungespeicherten Änderungen warnen.
        """
        self._close_guards.append(guard)

    def bring_to_front(self) -> None:
        """Holt das Fenster nach vorn, auch wenn es minimiert ist."""
        self.setWindowState(
            (self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive
        )
        self.show()
        self.raise_()
        self.activateWindow()

    def may_close(self) -> bool:
        """Fragt alle Wächter, ob MapCaster sich beenden darf."""
        return all(guard() for guard in self._close_guards)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Name ist von Qt vorgegeben
        """Fragt die Wächter, meldet das Schließen per Signal und schließt dann normal."""
        if not self.may_close():
            event.ignore()
            return
        self.closed.emit()
        super().closeEvent(event)


def _add_hint(menu: QMenu, text: str) -> None:
    """Grauer Hinweis in einem leeren Menü, damit klar ist, wie es sich füllt."""
    hint = QAction(text, menu)
    hint.setEnabled(False)
    menu.addAction(hint)
