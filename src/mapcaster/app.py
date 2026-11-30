"""Startpunkt der Anwendung ("Composition Root").

Hier - und nur hier - werden die Schichten zusammengesteckt: Pfade ermitteln,
Logging einrichten, Einstellungen laden, Fenster erzeugen und anzeigen.
"""

import logging
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from mapcaster import __version__
from mapcaster.application.beamer_setup import plan_beamer_placement
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import THEMES
from mapcaster.application.updates import ReleaseFeed
from mapcaster.domain.battle_map import BattleMap
from mapcaster.infrastructure.github_releases import GitHubReleaseFeed
from mapcaster.logging_setup import configure_logging
from mapcaster.persistence.app_paths import APP_NAME, AppPaths
from mapcaster.persistence.settings_repository import JsonSettingsRepository, SettingsFileError
from mapcaster.ui.app_icon import load_app_icon
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_displays import current_displays, find_screen
from mapcaster.ui.qt_images import QtImageSizeReader, load_pixmap
from mapcaster.ui.theming import apply_theme, init_style
from mapcaster.ui.update_controller import UpdateController

logger = logging.getLogger(__name__)


def load_settings(repository: JsonSettingsRepository) -> AppSettings:
    """Lädt die Einstellungen; bei einer kaputten Datei gelten die Standardwerte.

    Der Fehler wird geloggt (nicht verschluckt), das Programm startet aber
    trotzdem, damit der DM am Spieltisch nicht ohne Werkzeug dasteht.

    Args:
        repository: Quelle der Einstellungen.

    Returns:
        Die geladenen Einstellungen oder die Standardwerte.
    """
    try:
        return repository.load()
    except SettingsFileError:
        logger.exception("Einstellungen konnten nicht geladen werden, nutze Standardwerte.")
        return AppSettings()


# Kurz warten, damit die Fenster schon stehen, bevor im Hintergrund geprüft wird.
AUTO_UPDATE_DELAY_MS = 1500


def start_ui(
    app: QApplication,
    service: SettingsService,
    session: MapSession,
    feed: ReleaseFeed,
) -> tuple[DmWindow, BeamerWindow]:
    """Wendet das Theme an, erzeugt beide Fenster, verbindet sie und zeigt sie an.

    Args:
        app: Die laufende Qt-Anwendung.
        service: Hält die aktuellen Einstellungen und speichert Änderungen.
        session: Hält die aktuelle Karte.
        feed: Quelle für Update-Infos.

    Returns:
        DM-Fenster und Beamer-Fenster. Der Aufrufer muss die Referenzen
        halten, solange die Fenster offen sein sollen.
    """
    settings = service.current
    apply_theme(app, service.current_theme)

    dm_window = DmWindow(THEMES, settings.theme, check_for_updates=settings.check_for_updates)
    beamer_window = BeamerWindow()

    def on_theme_selected(theme_id: str) -> None:
        # Erst speichern (Service), dann anzeigen (UI).
        apply_theme(app, service.change_theme(theme_id))

    dm_window.theme_selected.connect(on_theme_selected)

    def on_map_file_chosen(path_text: str) -> None:
        try:
            session.load_map(Path(path_text))
        except MapLoadError as error:
            # Kein Absturz: Meldung an den DM, alte Karte bleibt.
            logger.warning("Karte nicht geladen: %s", error)
            dm_window.show_error(str(error))

    def on_map_loaded(battle_map: BattleMap) -> None:
        # Einmal laden, beide Fenster teilen sich das Bild.
        pixmap = load_pixmap(battle_map.source)
        dm_window.show_map(pixmap)
        beamer_window.show_map(pixmap)

    dm_window.map_file_chosen.connect(on_map_file_chosen)
    session.add_listener(on_map_loaded)
    # Schließt der DM sein Fenster, ist das Spiel vorbei: Beamer zu, Anwendung beenden.
    dm_window.closed.connect(beamer_window.close)
    dm_window.closed.connect(app.quit)

    placement = plan_beamer_placement(settings, current_displays())
    screen = find_screen(placement.display)
    if screen is None:
        # Kann nur passieren, wenn der Bildschirm genau beim Start abgesteckt wird.
        logger.error("Bildschirm '%s' ist verschwunden.", placement.display.name)
    else:
        beamer_window.show_on(screen, fullscreen=placement.fullscreen)

    # Updates: Menü "Hilfe" und (falls eingeschaltet) automatisch nach dem Start.
    # Der Controller hängt am DM-Fenster und lebt so lange wie dieses.
    updates = UpdateController(dm_window, feed, __version__, quit_app=app.quit)
    dm_window.update_check_requested.connect(lambda: updates.check(manual=True))
    dm_window.auto_update_toggled.connect(service.set_check_for_updates)
    if settings.check_for_updates:
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS, lambda: updates.check(manual=False))

    dm_window.show()
    return dm_window, beamer_window


def main() -> int:
    """Startet MapCaster.

    Returns:
        Exit-Code der Qt-Ereignisschleife (0 = normal beendet).
    """
    paths = AppPaths.for_current_user()
    # Zuerst mit Standardstufe loggen, damit auch Fehler beim Laden der
    # Einstellungen schon in der Logdatei landen.
    configure_logging(AppSettings().log_level, paths.log_file)

    repository = JsonSettingsRepository(paths.settings_file)
    settings = load_settings(repository)
    configure_logging(settings.log_level, paths.log_file)
    logger.info("MapCaster %s startet. Einstellungen: %s", __version__, paths.settings_file)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    # Gilt für alle Fenster, die kein eigenes Icon setzen.
    app.setWindowIcon(load_app_icon())
    init_style(app)

    # Referenzen halten, sonst räumt Python die Fenster sofort wieder weg.
    _windows = start_ui(
        app,
        SettingsService(settings, repository),
        MapSession(QtImageSizeReader()),
        GitHubReleaseFeed(),
    )
    exit_code = app.exec()
    logger.info("MapCaster beendet (Exit-Code %d).", exit_code)
    return exit_code
