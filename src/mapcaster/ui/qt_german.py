"""Deutsche Texte für das, was Qt selbst beschriftet.

MapCaster ist deutsch, aber ohne Übersetzung zeigt Qt seine eigenen Teile
englisch: "Yes"/"No" in Rückfragen, "Ctrl+S" in den Menüs, "Cancel" in
Eingabedialogen. Die Übersetzung ``qtbase_de`` liegt bei PySide6 bei (auch in
der .exe); sie muss nur geladen werden.
"""

import logging

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

logger = logging.getLogger(__name__)

GERMAN = QLocale(QLocale.Language.German, QLocale.Country.Germany)


def install_german_qt(app: QCoreApplication) -> QTranslator | None:
    """Lädt Qts eigene deutsche Texte.

    Returns:
        Der Übersetzer (muss am Leben bleiben, solange die App läuft) oder
        ``None``, wenn die Übersetzung fehlt; dann bleibt es englisch.
    """
    translator = QTranslator(app)
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if not translator.load(GERMAN, "qtbase", "_", folder):
        logger.warning("Qt-Übersetzung qtbase_de nicht gefunden (%s).", folder)
        return None
    app.installTranslator(translator)
    return translator
