"""Anwendungsfall: Beamer-Bildschirm anhand der Einstellungen festlegen."""

import logging
from collections.abc import Sequence

from mapcaster.application.settings import AppSettings
from mapcaster.domain.display import BeamerPlacement, Display, select_beamer_display

logger = logging.getLogger(__name__)


def plan_beamer_placement(settings: AppSettings, displays: Sequence[Display]) -> BeamerPlacement:
    """Entscheidet, wo das Beamer-Fenster angezeigt wird, und protokolliert das Ergebnis.

    Args:
        settings: Aktuelle Benutzereinstellungen.
        displays: Alle angeschlossenen Bildschirme.

    Returns:
        Die Platzierung für das Beamer-Fenster.

    Raises:
        NoDisplayError: Wenn kein Bildschirm vorhanden ist.
    """
    # Alle Namen ins Log, damit der Nutzer weiß, was er in die Einstellungen schreiben kann.
    logger.info("Gefundene Bildschirme: %s", ", ".join(f"'{d.name}'" for d in displays))

    wanted = settings.beamer_display_name
    placement = select_beamer_display(displays, preferred_name=wanted)

    if wanted is not None and placement.display.name != wanted:
        # Kein Fehler: der Beamer ist evtl. nur gerade nicht eingesteckt.
        logger.warning(
            "Bildschirm '%s' aus der Konfiguration nicht gefunden, nutze '%s'.",
            wanted,
            placement.display.name,
        )
    if not placement.fullscreen:
        logger.info("Nur ein Bildschirm gefunden: Beamer-Fenster startet im Fenstermodus.")

    logger.info(
        "Beamer-Fenster auf '%s' (%dx%d), Vollbild: %s",
        placement.display.name,
        placement.display.width,
        placement.display.height,
        placement.fullscreen,
    )
    return placement
