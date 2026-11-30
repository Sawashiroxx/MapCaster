"""Bilder lesen mit Qt (Umsetzung der Schnittstelle aus der Anwendungsschicht)."""

from pathlib import Path

from PySide6.QtGui import QImageReader, QPixmap

from mapcaster.application.map_session import MapLoadError

# Qt lehnt Bilder über 256 MB Speicher ab (Standard von QImageReader). Große
# Battlemaps (z. B. 10000 x 10000 px = 400 MB) liegen darüber. 1024 MB reicht
# für etwa 16000 x 16000 px. Qt rechnet mit mindestens 4 Byte pro Pixel.
MAX_IMAGE_MB = 1024
_BYTES_PER_PIXEL = 4
_MB = 1024 * 1024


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
        # effectiveSize() berücksichtigt die Drehung, size() nicht (Qt-Doku).
        # Sonst passt der Nebel bei gedrehten Handyfotos nicht zum Bild.
        size = reader.effectiveSize()
        if not reader.canRead() or not size.isValid():
            msg = f"'{path.name}' lässt sich nicht als Bild lesen: {reader.errorString()}"
            raise MapLoadError(msg)
        needed_mb = size.width() * size.height() * _BYTES_PER_PIXEL / _MB
        if needed_mb > MAX_IMAGE_MB:
            msg = (
                f"'{path.name}' ist zu groß ({size.width()} x {size.height()} Pixel, "
                f"braucht {needed_mb:.0f} MB). MapCaster schafft bis {MAX_IMAGE_MB} MB, "
                "etwa 16000 x 16000 Pixel. Bitte das Bild verkleinern."
            )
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
    # Grenze gilt für alle Leser im Programm (statische Einstellung von Qt).
    QImageReader.setAllocationLimit(MAX_IMAGE_MB)
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        msg = f"'{path.name}' konnte nicht geladen werden: {reader.errorString()}"
        raise MapLoadError(msg)
    return QPixmap.fromImage(image)
