"""Bilder lesen mit Qt (Umsetzung der Schnittstelle aus der Anwendungsschicht)."""

from pathlib import Path

from PySide6.QtGui import QImageReader, QPixmap

from mapcaster.application.map_session import MapLoadError


class QtImageSizeReader:
    """Liest die Bildgröße mit ``QImageReader``, ohne das ganze Bild zu laden."""

    def read_size(self, path: Path) -> tuple[int, int]:
        """Gibt (Breite, Höhe) zurück.

        Args:
            path: Pfad der Bilddatei.

        Returns:
            Breite und Höhe in Pixeln.

        Raises:
            MapLoadError: Wenn Qt die Datei nicht als Bild lesen kann.
        """
        reader = QImageReader(str(path))
        # Fotos mit EXIF-Drehung so behandeln, wie sie angezeigt werden.
        reader.setAutoTransform(True)
        size = reader.size()
        if not reader.canRead() or not size.isValid():
            msg = f"'{path.name}' lässt sich nicht als Bild lesen: {reader.errorString()}"
            raise MapLoadError(msg)
        return size.width(), size.height()


def load_pixmap(path: Path) -> QPixmap:
    """Lädt ein Bild vollständig für die Anzeige.

    Args:
        path: Pfad der Bilddatei.

    Returns:
        Das Bild.

    Raises:
        MapLoadError: Wenn das Bild nicht geladen werden kann.
    """
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        msg = f"'{path.name}' konnte nicht geladen werden: {reader.errorString()}"
        raise MapLoadError(msg)
    return QPixmap.fromImage(image)
