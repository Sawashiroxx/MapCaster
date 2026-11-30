"""Das Programm-Icon für Fenster und Taskleiste.

Die Bilddatei liegt als Paketdaten unter ``mapcaster/ui/assets``. Die Quelle
(SVG) und die ``.ico`` für die Windows-.exe liegen in ``packaging/icon``.
"""

from importlib.resources import as_file, files

from PySide6.QtGui import QIcon, QPixmap

ICON_FILE = "mapcaster.png"


def load_app_icon() -> QIcon:
    """Lädt das MapCaster-Icon.

    Returns:
        Das Icon. Fehlt die Datei, ist es leer (``isNull()``); Qt zeigt dann
        das Standard-Icon, das Programm läuft weiter.

    Note:
        Braucht eine laufende ``QGuiApplication`` (wegen ``QPixmap``).
    """
    resource = files("mapcaster.ui").joinpath("assets", ICON_FILE)
    # as_file liefert einen echten Dateipfad, auch wenn das Paket gepackt ist.
    # Das Bild wird innerhalb des with-Blocks geladen, solange die Datei sicher da ist.
    with as_file(resource) as path:
        return QIcon(QPixmap(str(path)))
