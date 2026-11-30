"""Das Fenster, das der Beamer auf den Spieltisch wirft.

Hier sehen die Spieler die Karte (später nur das, was der DM freigibt).
Alles außerhalb der Karte bleibt schwarz: Schwarz projiziert der Beamer als
"aus", der Tisch bleibt dort dunkel. Das gilt unabhängig vom gewählten Theme.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPixmap, QScreen
from PySide6.QtWidgets import QStyle, QStyleOption, QVBoxLayout, QWidget

from mapcaster.ui.map_view import MapView

BACKGROUND_COLOR = QColor("black")
OBJECT_NAME = "beamer"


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

        # Farbe per eigenem Stylesheet (wie die Themes), damit das Theme der
        # Anwendung den Hintergrund nicht überschreibt.
        self.setObjectName(OBJECT_NAME)
        self.setStyleSheet(
            f"QWidget#{OBJECT_NAME} {{ background-color: {BACKGROUND_COLOR.name()}; }}"
        )

        # Die Karte füllt das ganze Fenster, ohne Rand.
        self.map_view = MapView(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.map_view)

    def show_map(self, pixmap: QPixmap) -> None:
        """Projiziert eine Karte.

        Args:
            pixmap: Das Kartenbild.
        """
        self.map_view.set_pixmap(pixmap)

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name ist von Qt vorgegeben
        """Malt den Stylesheet-Hintergrund.

        Laut Qt-Stylesheet-Referenz (Abschnitt QWidget) braucht eine
        QWidget-Unterklasse genau diesen paintEvent, damit das Stylesheet
        sicher gezeichnet wird.
        """
        option = QStyleOption()
        option.initFrom(self)
        painter = QPainter(self)
        self.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget, option, painter, self)
        painter.end()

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
