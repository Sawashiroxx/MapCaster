"""Steckt die Beamer-Verwaltung zusammen (Composition Root wie ``app.py``).

- Beim Start kommt das Beamer-Fenster auf den passenden Bildschirm.
- *Beamer → Bildschirm* wählt den Bildschirm, die Wahl wird gespeichert.
- *Beamer → Beamer-Fenster zeigen* holt ein geschlossenes Fenster zurück.
- Wird ein Bildschirm an- oder abgesteckt, wandert das Beamer-Fenster mit.
"""

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication

from mapcaster.application.beamer_setup import plan_beamer_placement
from mapcaster.application.settings_service import SettingsService
from mapcaster.domain.display import BeamerPlacement, NoDisplayError
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_displays import current_displays, find_screen

logger = logging.getLogger(__name__)

# Beim An- und Abstecken meldet Windows mehrere Änderungen kurz hintereinander.
SCREEN_CHANGE_DELAY_MS = 500
COVER_QUESTION = (
    "Dieses Fenster liegt auf dem gewählten Bildschirm, das Beamer-Bild würde es verdecken.\n"
    "Mit Alt+F4 schließt du das Beamer-Bild wieder. Trotzdem wählen?"
)


class ScreenController(QObject):
    """Hält das Beamer-Fenster auf dem richtigen Bildschirm.

    Signals:
        placed: Das Beamer-Fenster liegt jetzt dort (:class:`BeamerPlacement`).
    """

    placed = Signal(object)

    def __init__(
        self,
        app: QApplication,
        dm_window: DmWindow,
        beamer_window: BeamerWindow,
        service: SettingsService,
    ) -> None:
        """Verbindet Menü und Bildschirm-Meldungen. Platziert wird mit :meth:`place`."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._beamer = beamer_window
        self._service = service
        self._placement: BeamerPlacement | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SCREEN_CHANGE_DELAY_MS)
        self._timer.timeout.connect(self.on_screens_changed)
        app.screenAdded.connect(self._schedule)
        app.screenRemoved.connect(self._schedule)
        app.primaryScreenChanged.connect(self._schedule)
        dm_window.beamer_show_requested.connect(self.place)
        dm_window.beamer_display_chosen.connect(self.choose)

    def place(self) -> None:
        """Bringt das Beamer-Fenster auf den passenden Bildschirm und zeigt es."""
        placement = self._plan()
        self._refresh_menu()
        if placement is not None:
            self._show(placement)

    def choose(self, name: str) -> None:
        """Der DM hat einen Bildschirm gewählt (leer = automatisch)."""
        if name and self._would_cover_dm(name):
            accepted = self._dm.ask_yes_no("Beamer", COVER_QUESTION)
            if not accepted:
                self._refresh_menu()
                return
        self._service.set_beamer_display_name(name or None)
        self.place()

    def on_screens_changed(self) -> None:
        """Nach dem An- oder Abstecken: Menü erneuern, bei Bedarf umziehen.

        Ändert sich am Platz nichts, bleibt das Fenster, wie es ist. So taucht
        ein absichtlich geschlossenes Beamer-Fenster nicht ungefragt wieder auf.
        """
        self._refresh_menu()
        placement = self._plan()
        if placement is not None and placement != self._placement:
            self._show(placement)

    def _schedule(self, *_screen: object) -> None:
        self._timer.start()

    def _plan(self) -> BeamerPlacement | None:
        try:
            return plan_beamer_placement(self._service.current, current_displays())
        except (NoDisplayError, ValueError) as error:
            # Kurz ohne Bildschirm, z. B. beim Umstecken oder im Standby.
            logger.warning("Beamer-Fenster nicht platziert: %s", error)
            return None

    def _show(self, placement: BeamerPlacement) -> None:
        screen = find_screen(placement.display)
        if screen is None:
            # Kann nur passieren, wenn der Bildschirm genau jetzt abgesteckt wird.
            logger.error("Bildschirm '%s' ist verschwunden.", placement.display.name)
            return
        self._placement = placement
        self._beamer.show_on(screen, fullscreen=placement.fullscreen)
        self.placed.emit(placement)
        if self._dm.isVisible():
            # Tasten sollen weiter beim DM landen, nicht beim Beamer-Fenster.
            self._dm.activateWindow()

    def _refresh_menu(self) -> None:
        try:
            displays = current_displays()
        except ValueError as error:
            logger.warning("Bildschirme nicht lesbar: %s", error)
            return
        self._dm.show_displays(displays, self._service.current.beamer_display_name)

    def _would_cover_dm(self, name: str) -> bool:
        return len(current_displays()) > 1 and self._dm.screen().name() == name


def connect_screens(
    app: QApplication,
    dm_window: DmWindow,
    beamer_window: BeamerWindow,
    service: SettingsService,
    on_placed: Callable[[BeamerPlacement], None],
) -> ScreenController:
    """Richtet die Beamer-Verwaltung ein und platziert das Beamer-Fenster.

    Args:
        app: Die laufende Qt-Anwendung.
        dm_window: Menü und Rückfragen.
        beamer_window: Das Fenster für den Tisch.
        service: Einstellungen.
        on_placed: Erfährt jeden neuen Platz, auch den ersten.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    controller = ScreenController(app, dm_window, beamer_window, service)
    controller.placed.connect(on_placed)
    controller.place()
    return controller
