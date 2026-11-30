"""Das Kontrollfenster des Spielleiters (DM).

Von hier aus wird später alles gesteuert: Karte, Fog of War, Token, Szenen.
Es zeigt die geladene Karte (oder einen Hinweis, solange keine geladen ist),
das Menü "Datei" zum Öffnen einer Karte und zum Beenden sowie das Menü
"Ansicht" zur Theme-Auswahl.
"""

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence, QPixmap
from PySide6.QtWidgets import QFileDialog, QLabel, QMainWindow, QMessageBox, QStackedWidget

from mapcaster import __version__
from mapcaster.application.themes import Theme
from mapcaster.domain.battle_map import SUPPORTED_MAP_SUFFIXES
from mapcaster.ui.map_view import MapView

PLACEHOLDER_TEXT = "Noch keine Karte geladen."
QUIT_SHORTCUT = "Ctrl+Q"
OPEN_MAP_SHORTCUT = "Ctrl+O"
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
    """

    closed = Signal()
    theme_selected = Signal(str)
    map_file_chosen = Signal(str)

    def __init__(self, themes: Sequence[Theme], current_theme_id: str) -> None:
        """Baut Menü und Inhalt des Fensters auf.

        Args:
            themes: Alle wählbaren Themes, in Menü-Reihenfolge.
            current_theme_id: Kennung des aktiven Themes (wird im Menü abgehakt).
        """
        super().__init__()
        self.setWindowTitle(f"MapCaster {__version__}")
        self.resize(1024, 768)

        placeholder = QLabel(PLACEHOLDER_TEXT)
        placeholder.setObjectName("placeholder")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.map_view = MapView()

        # Seite 0: Hinweis ohne Karte, Seite 1: Karte.
        self._pages = QStackedWidget()
        self._pages.addWidget(placeholder)
        self._pages.addWidget(self.map_view)
        self.setCentralWidget(self._pages)

        self._theme_actions: dict[str, QAction] = {}
        self._create_file_menu()
        self._create_view_menu(themes)
        self.set_current_theme(current_theme_id)

    def show_map(self, pixmap: QPixmap) -> None:
        """Zeigt eine Karte an Stelle des Hinweistexts.

        Args:
            pixmap: Das Kartenbild.
        """
        self.map_view.set_pixmap(pixmap)
        self._pages.setCurrentWidget(self.map_view)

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

    def _on_theme_action(self, action: QAction) -> None:
        """Leitet die Theme-Wahl als Signal weiter."""
        self.theme_selected.emit(str(action.data()))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Name ist von Qt vorgegeben
        """Meldet das Schließen per Signal weiter und schließt dann normal."""
        self.closed.emit()
        super().closeEvent(event)
