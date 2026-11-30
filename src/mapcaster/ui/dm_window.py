"""Das Kontrollfenster des Spielleiters (DM).

Von hier aus wird später alles gesteuert: Karte, Fog of War, Token, Szenen.
Es zeigt die geladene Karte (oder einen Hinweis, solange keine geladen ist),
das Menü "Datei" zum Öffnen einer Karte und zum Beenden sowie das Menü
"Ansicht" zur Theme-Auswahl.
"""

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSlider,
    QStackedWidget,
    QToolBar,
)

from mapcaster import __version__
from mapcaster.application.fog_tools import (
    DEFAULT_BRUSH_RADIUS,
    MAX_BRUSH_RADIUS,
    MIN_BRUSH_RADIUS,
    FogTool,
)
from mapcaster.application.themes import Theme
from mapcaster.domain.battle_map import SUPPORTED_MAP_SUFFIXES
from mapcaster.ui.grid_toolbar import GridToolbar
from mapcaster.ui.map_view import MapView

PLACEHOLDER_TEXT = "Noch keine Karte geladen."
QUIT_SHORTCUT = "Ctrl+Q"

# Werkzeug, kurze Beschriftung, Erklärung (Tooltip), Tastenkürzel
FOG_TOOLS: tuple[tuple[FogTool, str, str, str], ...] = (
    (FogTool.REVEAL_BRUSH, "Pinsel auf", "Mit dem Pinsel aufdecken", "1"),
    (FogTool.HIDE_BRUSH, "Pinsel zu", "Mit dem Pinsel verdecken", "2"),
    (FogTool.REVEAL_RECT, "Rechteck auf", "Rechteck aufziehen und aufdecken", "3"),
    (FogTool.HIDE_RECT, "Rechteck zu", "Rechteck aufziehen und verdecken", "4"),
)
# [ und ] ändern den Pinsel um diesen Faktor.
BRUSH_STEP = 1.25
OPEN_MAP_SHORTCUT = "Ctrl+O"
CALIBRATION_QUESTION = (
    "Auf dem Tisch ist jetzt eine weiße Linie zu sehen.\n"
    "Miss sie mit einem Lineal von Ende zu Ende\n"
    "und trag die Länge in Zentimetern ein:"
)
CALIBRATION_DEFAULT_CM = 30.0
CALIBRATION_MAX_CM = 1000.0
MAP_FILE_FILTER = "Kartenbilder ({})".format(
    " ".join(f"*.{suffix}" for suffix in sorted(SUPPORTED_MAP_SUFFIXES))
)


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
    """

    closed = Signal()
    theme_selected = Signal(str)
    map_file_chosen = Signal(str)
    update_check_requested = Signal()
    auto_update_toggled = Signal(bool)
    fog_tool_selected = Signal(str)
    brush_radius_changed = Signal(int)
    reveal_all_requested = Signal()
    hide_all_requested = Signal()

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
        self.setCentralWidget(self._pages)

        self._theme_actions: dict[str, QAction] = {}
        self._create_file_menu()
        self._create_view_menu(themes)
        self._create_help_menu(check_for_updates=check_for_updates)
        self._create_fog_toolbar()
        # Raster in eine eigene Zeile, sonst wird die Leiste zu breit.
        self.addToolBarBreak()
        self.grid_toolbar = GridToolbar(self)
        self.addToolBar(self.grid_toolbar)
        self.set_current_theme(current_theme_id)

    def show_map(self, pixmap: QPixmap) -> None:
        """Zeigt eine Karte an Stelle des Hinweistexts und schaltet die Nebel-Werkzeuge frei.

        Args:
            pixmap: Das Kartenbild.
        """
        self.map_view.set_pixmap(pixmap)
        self._pages.setCurrentWidget(self.map_view)
        self.fog_toolbar.setEnabled(True)

    def _create_fog_toolbar(self) -> None:
        """Werkzeugleiste "Nebel": Werkzeuge, Pinselgröße, alles auf/zu."""
        toolbar = QToolBar("Nebel", self)
        toolbar.setObjectName("fog_toolbar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        self.fog_toolbar = toolbar

        group = QActionGroup(self)
        group.setExclusive(True)
        for tool, text, tooltip, shortcut in FOG_TOOLS:
            action = QAction(text, self)
            action.setCheckable(True)
            action.setData(tool.value)
            action.setShortcut(QKeySequence(shortcut))
            action.setToolTip(f"{tooltip} (Taste {shortcut})")
            group.addAction(action)
            toolbar.addAction(action)
        group.actions()[0].setChecked(True)
        group.triggered.connect(self._on_fog_tool)
        self._fog_tool_group = group

        toolbar.addSeparator()
        toolbar.addWidget(QLabel(" Pinsel "))
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setObjectName("brush_size")
        slider.setRange(MIN_BRUSH_RADIUS, MAX_BRUSH_RADIUS)
        slider.setValue(DEFAULT_BRUSH_RADIUS)
        slider.setFixedWidth(120)
        slider.setToolTip("Pinselgröße ( [ kleiner, ] größer )")
        slider.valueChanged.connect(self.brush_radius_changed.emit)
        toolbar.addWidget(slider)
        self.brush_slider = slider

        smaller = QAction("Pinsel kleiner", self)
        smaller.setShortcut(QKeySequence("["))
        smaller.triggered.connect(lambda: slider.setValue(round(slider.value() / BRUSH_STEP)))
        bigger = QAction("Pinsel größer", self)
        bigger.setShortcut(QKeySequence("]"))
        bigger.triggered.connect(lambda: slider.setValue(round(slider.value() * BRUSH_STEP)))
        # Nur als Tastenkürzel, ohne eigene Schaltfläche.
        self.addAction(smaller)
        self.addAction(bigger)

        toolbar.addSeparator()
        reveal_all = QAction("Alles auf", self)
        reveal_all.setToolTip("Ganze Karte für die Spieler aufdecken")
        reveal_all.triggered.connect(self._confirm_reveal_all)
        hide_all = QAction("Alles zu", self)
        hide_all.setToolTip("Ganze Karte wieder verdecken")
        hide_all.triggered.connect(self._confirm_hide_all)
        toolbar.addAction(reveal_all)
        toolbar.addAction(hide_all)

        # Ohne Karte gibt es nichts zu bearbeiten.
        toolbar.setEnabled(False)

    def _on_fog_tool(self, action: QAction) -> None:
        tool = FogTool(str(action.data()))
        self.map_view.set_brush_mode(brush=tool.is_brush)
        self.fog_tool_selected.emit(tool.value)

    def _confirm_reveal_all(self) -> None:
        # Bestätigen: Die Spieler sehen sonst sofort die ganze Karte.
        if self.ask_yes_no("Alles aufdecken", "Die ganze Karte für die Spieler aufdecken?"):
            self.reveal_all_requested.emit()

    def _confirm_hide_all(self) -> None:
        if self.ask_yes_no("Alles verdecken", "Die ganze Karte wieder verdecken?"):
            self.hide_all_requested.emit()

    def ask_calibration_cm(self) -> float | None:
        """Fragt die gemessene Länge der Kalibrierlinie ab.

        Returns:
            Länge in Zentimetern oder ``None``, wenn abgebrochen wurde.
        """
        value, accepted = QInputDialog.getDouble(
            self,
            "Beamer kalibrieren",
            CALIBRATION_QUESTION,
            CALIBRATION_DEFAULT_CM,
            0.1,
            CALIBRATION_MAX_CM,
            1,
        )
        return value if accepted else None

    def show_error(self, message: str) -> None:
        """Zeigt dem Nutzer eine Fehlermeldung.

        Args:
            message: Verständlicher Text, was schiefging.
        """
        QMessageBox.warning(self, "MapCaster", message)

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

        quit_action = QAction("&Beenden", self)
        # Fest auf Strg+Q statt plattformabhängigem Standard: gleich auf Windows und Linux.
        quit_action.setShortcut(QKeySequence(QUIT_SHORTCUT))
        quit_action.triggered.connect(self.close)

        file_menu = self.menuBar().addMenu("&Datei")
        file_menu.addAction(open_action)
        file_menu.addSeparator()
        file_menu.addAction(quit_action)

    def _ask_for_map_file(self) -> None:
        """Öffnet den Dateidialog und meldet die gewählte Datei per Signal."""
        path, _filter = QFileDialog.getOpenFileName(self, "Karte öffnen", "", MAP_FILE_FILTER)
        # Leerer Pfad = Dialog abgebrochen.
        if path:
            self.map_file_chosen.emit(path)

    def _create_view_menu(self, themes: Sequence[Theme]) -> None:
        """Legt "Ansicht > Theme" mit einem Eintrag pro Theme an."""
        view_menu = self.menuBar().addMenu("&Ansicht")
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
        # triggered kommt nur bei Klicks des Nutzers, nicht bei setChecked().
        group.triggered.connect(self._on_theme_action)

    def _create_help_menu(self, *, check_for_updates: bool) -> None:
        """Legt "Hilfe" mit Update-Suche und "Über MapCaster" an."""
        check_action = QAction("Nach &Updates suchen …", self)
        check_action.triggered.connect(self.update_check_requested.emit)

        auto_action = QAction("Beim &Start nach Updates suchen", self)
        auto_action.setCheckable(True)
        auto_action.setChecked(check_for_updates)
        auto_action.toggled.connect(self.auto_update_toggled.emit)

        self._update_actions = (check_action, auto_action)

        about_action = QAction("Ü&ber MapCaster", self)
        about_action.triggered.connect(self._show_about)

        help_menu = self.menuBar().addMenu("&Hilfe")
        help_menu.addAction(check_action)
        help_menu.addAction(auto_action)
        help_menu.addSeparator()
        help_menu.addAction(about_action)

    def use_store_updates(self) -> None:
        """Store-Version: eigene Update-Suche abschalten, der Store aktualisiert.

        Die Einträge bleiben sichtbar (gesperrt), damit klar ist, warum.
        """
        check_action, auto_action = self._update_actions
        check_action.setText("Updates kommen über den Microsoft Store")
        check_action.setEnabled(False)
        auto_action.setEnabled(False)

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

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Name ist von Qt vorgegeben
        """Meldet das Schließen per Signal weiter und schließt dann normal."""
        self.closed.emit()
        super().closeEvent(event)
