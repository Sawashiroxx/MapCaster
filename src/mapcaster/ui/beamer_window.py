"""Das Fenster für den Tisch (Beamer von oben oder Fernseher im Tisch).

Hier sehen die Spieler nur das, was der DM freigibt.
Alles außerhalb der Karte bleibt schwarz: Schwarz projiziert der Beamer als
"aus", der Tisch bleibt dort dunkel. Das gilt unabhängig vom gewählten Theme.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPixmap, QScreen
from PySide6.QtWidgets import QStackedWidget, QStyle, QStyleOption, QVBoxLayout, QWidget

from mapcaster.domain.keystone import Keystone
from mapcaster.ui.calibration_pattern import CalibrationPattern
from mapcaster.ui.keystone_pattern import KeystonePattern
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

        # Karte bzw. Kalibrierbild füllen das ganze Fenster, ohne Rand.
        self.map_view = MapView()
        self.calibration = CalibrationPattern()
        self._pages = QStackedWidget()
        self._pages.addWidget(self.map_view)
        self._pages.addWidget(self.calibration)
        self.keystone_pattern = KeystonePattern()
        self._pages.addWidget(self.keystone_pattern)
        self._blackout_page = QWidget()
        self._blackout_page.setObjectName(OBJECT_NAME)
        self._blackout_page.setAutoFillBackground(True)
        self._pages.addWidget(self._blackout_page)
        # Handout: ein Bild für die Spieler (Brief, Porträt, gefundene Karte).
        self.handout_view = MapView()
        self._pages.addWidget(self.handout_view)
        # Drehen, Rand, Helligkeit ... gelten auch, während ein Handout zu sehen ist.
        self.map_view.display_changed.connect(
            lambda: self.handout_view.copy_display_from(self.map_view)
        )
        self._handout = False
        self._blackout = False
        self._calibrating = False
        self._adjusting = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._pages)

    def show_map(self, pixmap: QPixmap) -> None:
        """Projiziert eine Karte.

        Args:
            pixmap: Das Kartenbild.
        """
        self.map_view.set_pixmap(pixmap)

    def show_calibration(self) -> int:
        """Zeigt statt der Karte die Messlinie.

        Returns:
            Länge der Linie in Beamerpixeln.
        """
        self._calibrating = True
        self._show_page()
        return self.calibration.start()

    def hide_calibration(self) -> None:
        """Zurück zur Karte (oder zum Schwarzbild)."""
        self._calibrating = False
        self._show_page()

    def set_blackout(self, enabled: bool) -> None:
        """Tisch schwarz (``True``) oder wieder die Karte. Die Messlinie geht vor."""
        self._blackout = enabled
        self._show_page()

    def show_handout(self, pixmap: QPixmap) -> None:
        """Zeigt ein Bild statt der Karte; gedreht, entzerrt und mit Rand wie die Karte."""
        self.handout_view.copy_display_from(self.map_view)
        self.handout_view.set_pixmap(pixmap)
        self._handout = True
        self._show_page()

    def hide_handout(self) -> None:
        """Zurück zur Karte."""
        self._handout = False
        self._show_page()

    @property
    def is_showing_handout(self) -> bool:
        """Ob gerade ein Handout zu sehen ist (nicht Schwarz, nicht Kalibrieren)."""
        return self._pages.currentWidget() is self.handout_view

    def set_keystone(self, keystone: Keystone) -> None:
        """Entzerrt alles, was auf dem Tisch zu sehen ist."""
        self.map_view.set_keystone(keystone)
        self.calibration.set_keystone(keystone)
        self.keystone_pattern.set_keystone(keystone)

    def show_keystone_pattern(self, visible: bool) -> None:
        """Zeigt statt der Karte das Gitter zum Anpassen der Ecken (``True``)."""
        self._adjusting = visible
        self._show_page()

    def _show_page(self) -> None:
        page: QWidget
        if self._adjusting:
            page = self.keystone_pattern
        elif self._calibrating:
            page = self.calibration
        elif self._blackout:
            page = self._blackout_page
        else:
            page = self.handout_view if self._handout else self.map_view
        self._pages.setCurrentWidget(page)

    @property
    def is_blackout(self) -> bool:
        """Ob der Tisch gerade schwarz ist."""
        return self._pages.currentWidget() is self._blackout_page

    @property
    def is_calibrating(self) -> bool:
        """Ob gerade die Messlinie gezeigt wird."""
        return self._pages.currentWidget() is self.calibration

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
        # Aus dem Vollbild heraus lässt sich das Fenster nicht auf einen anderen
        # Bildschirm schieben, deshalb erst zurück ins normale Fenster.
        self.setWindowState(Qt.WindowState.WindowNoState)
        self.setScreen(screen)
        self.move(screen.geometry().topLeft())
        if fullscreen:
            self.showFullScreen()
        else:
            # Halbe Bildschirmgröße, damit es neben dem DM-Fenster Platz hat.
            size = screen.availableGeometry().size() / 2
            self.resize(size)
            self.show()
