"""Das Fenster, das der Beamer auf den Spieltisch wirft.

Hier sehen die Spieler später nur, was der DM freigibt. Im Grundgerüst ist
es eine schwarze Fläche: Schwarz projiziert der Beamer als "aus", der Tisch
bleibt also dunkel.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette, QScreen
from PySide6.QtWidgets import QWidget

BACKGROUND_COLOR = QColor("black")


class BeamerWindow(QWidget):
    """Randloses Ausgabefenster für den Beamer."""

    def __init__(self) -> None:
        """Erzeugt das Fenster schwarz und ohne Fensterrahmen."""
        super().__init__()
        self.setWindowTitle("MapCaster - Beamer")
        # Kein Rahmen und keine Titelleiste, sonst würden sie mitprojiziert.
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, on=True)
        # Mauszeiger ausblenden, damit er nicht auf dem Tisch herumfliegt.
        self.setCursor(Qt.CursorShape.BlankCursor)

        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, BACKGROUND_COLOR)
        self.setPalette(palette)
        self.setAutoFillBackground(True)

    def show_on(self, screen: QScreen, *, fullscreen: bool) -> None:
        """Zeigt das Fenster auf dem angegebenen Bildschirm an.

        Vorgehen laut Qt-Doku zu ``QWidget.setScreen``: Bei mehreren
        Bildschirmen in einem virtuellen Desktop wandert das Fenster nicht
        von allein, deshalb wird es zusätzlich an die linke obere Ecke des
        Bildschirms verschoben.

        Args:
            screen: Ziel-Bildschirm.
            fullscreen: ``True`` für Vollbild, ``False`` für ein normales Fenster.
        """
        self.setScreen(screen)
        self.move(screen.geometry().topLeft())
        if fullscreen:
            self.showFullScreen()
        else:
            # Halbe Bildschirmgröße, damit es neben dem DM-Fenster Platz hat.
            size = screen.availableGeometry().size() / 2
            self.resize(size)
            self.show()
