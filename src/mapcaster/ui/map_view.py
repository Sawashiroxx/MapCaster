"""Zeichenfläche für die Karte, genutzt im DM-Fenster und im Beamer-Fenster."""

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QWidget

from mapcaster.domain.battle_map import Rect, fit_into


class MapView(QWidget):
    """Zeigt ein Kartenbild seitenverhältnistreu eingepasst und mittig an.

    Der Hintergrund kommt vom umgebenden Fenster (Theme bzw. Schwarz beim Beamer).
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Startet ohne Bild.

        Args:
            parent: Übergeordnetes Widget.
        """
        super().__init__(parent)
        self._pixmap: QPixmap | None = None

    @property
    def has_map(self) -> bool:
        """Ob gerade ein Bild angezeigt wird."""
        return self._pixmap is not None

    def set_pixmap(self, pixmap: QPixmap) -> None:
        """Setzt das anzuzeigende Bild und zeichnet neu.

        Args:
            pixmap: Das Kartenbild.
        """
        self._pixmap = pixmap
        self.update()

    def map_rect(self) -> Rect | None:
        """Wo die Karte gerade im Widget liegt (in Widget-Pixeln).

        Returns:
            Das Zielrechteck oder ``None`` ohne Bild bzw. ohne Fläche.
        """
        if self._pixmap is None or self.width() <= 0 or self.height() <= 0:
            return None
        return fit_into(
            self._pixmap.width(),
            self._pixmap.height(),
            Rect(0, 0, self.width(), self.height()),
        )

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name ist von Qt vorgegeben
        """Zeichnet das Bild in das eingepasste Rechteck."""
        target = self.map_rect()
        if target is None or self._pixmap is None:
            return
        painter = QPainter(self)
        # Glatte Skalierung, damit die Karte beim Verkleinern nicht pixelig wird.
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, on=True)
        painter.drawPixmap(
            QRectF(target.x, target.y, target.width, target.height),
            self._pixmap,
            QRectF(self._pixmap.rect()),
        )
        painter.end()
