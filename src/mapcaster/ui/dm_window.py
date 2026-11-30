"""Das Kontrollfenster des Spielleiters (DM).

Von hier aus wird später alles gesteuert: Karte, Fog of War, Token, Szenen.
Im Grundgerüst zeigt es nur einen Hinweistext und ein Menü zum Beenden.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import QLabel, QMainWindow

from mapcaster import __version__

PLACEHOLDER_TEXT = "Noch keine Karte geladen."
QUIT_SHORTCUT = "Ctrl+Q"


class DmWindow(QMainWindow):
    """Hauptfenster für den Spielleiter.

    Signals:
        closed: Wird gesendet, wenn das Fenster geschlossen wurde. Die
            Anwendung beendet sich dann, auch wenn das Beamer-Fenster noch
            offen ist.
    """

    closed = Signal()

    def __init__(self) -> None:
        """Baut Menü und Inhalt des Fensters auf."""
        super().__init__()
        self.setWindowTitle(f"MapCaster {__version__}")
        self.resize(1024, 768)

        placeholder = QLabel(PLACEHOLDER_TEXT)
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCentralWidget(placeholder)

        self._create_menu()

    def _create_menu(self) -> None:
        """Legt das Menü "Datei" mit dem Eintrag "Beenden" an."""
        quit_action = QAction("&Beenden", self)
        # Fest auf Strg+Q statt plattformabhängigem Standard: gleich auf Windows und Linux.
        quit_action.setShortcut(QKeySequence(QUIT_SHORTCUT))
        quit_action.triggered.connect(self.close)

        file_menu = self.menuBar().addMenu("&Datei")
        file_menu.addAction(quit_action)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Name ist von Qt vorgegeben
        """Meldet das Schließen per Signal weiter und schließt dann normal."""
        self.closed.emit()
        super().closeEvent(event)
