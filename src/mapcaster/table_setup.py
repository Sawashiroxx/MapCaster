"""Steckt zusammen, was der Tisch zeigt (Composition Root wie ``app.py``).

- Überblick: die ganze Karte statt des Ausschnitts, der Nebel bleibt.
- Schwarzbild.
- Geräteprofile: Kalibrierung, Drehung und Helligkeit je Beamer oder Fernseher.
"""

import dataclasses
import logging
from pathlib import Path

from PySide6.QtCore import QObject

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.map_session import MapLoadError
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.domain.display import BeamerPlacement
from mapcaster.domain.units import CM_PER_INCH
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_images import load_pixmap

logger = logging.getLogger(__name__)

NEED_CALIBRATION_TEXT = (
    "Den Rand stellst du in Zentimetern ein. Dafür muss der Tisch erst kalibriert sein "
    "(Fläche Raster, „Tisch kalibrieren …“)."
)


class TableController(QObject):
    """Überblick, Schwarzbild und das Profil des aktuellen Tisch-Bildschirms."""

    def __init__(
        self,
        dm_window: DmWindow,
        beamer_window: BeamerWindow,
        table: TableView,
        service: SettingsService,
    ) -> None:
        """Verbindet Fläche, Menü und Beamer-Fenster."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._beamer = beamer_window
        self._table = table
        self._service = service
        self._key: str | None = None
        panel = dm_window.table_panel
        panel.overview_toggled.connect(self.set_overview)
        panel.blackout_toggled.connect(beamer_window.set_blackout)
        panel.brightness_changed.connect(beamer_window.map_view.set_brightness)
        panel.brightness_chosen.connect(lambda value: self._save(brightness=value))
        dm_window.rotation_chosen.connect(self.set_rotation)
        dm_window.keystone_requested.connect(self.adjust_corners)
        dm_window.margins_requested.connect(self.adjust_margins)
        panel.handout_toggled.connect(self.toggle_handout)
        beamer_window.map_view.resized.connect(self.refresh_outline)

    def use_display(self, placement: BeamerPlacement) -> None:
        """Das Beamer-Fenster liegt jetzt auf diesem Gerät: dessen Profil übernehmen."""
        first = self._key is None
        self._key = placement.display.profile_key
        if placement.fullscreen:
            # Kalibrierung aus der Zeit vor den Profilen gehört zum ersten echten Tisch-Gerät.
            self._service.adopt_calibration(self._key)
        profile = self._service.profile(self._key)
        ppi = profile.pixels_per_inch
        if ppi is None and not placement.fullscreen:
            ppi = self._service.current.beamer_pixels_per_inch
        if ppi is not None or not first:
            self._table.set_pixels_per_inch(ppi)
            self._dm.grid_panel.set_calibration(ppi)
        self._show(profile)
        logger.info("Tisch-Gerät %s: %s", self._key, profile)

    def save_calibration(self, pixels_per_inch: float) -> None:
        """Merkt sich die neue Kalibrierung für das aktuelle Gerät."""
        self._save(pixels_per_inch=pixels_per_inch)
        if self._key is not None:
            # Erst mit Kalibrierung lassen sich Zentimeter in Pixel umrechnen.
            self._apply_margins(self._service.profile(self._key))

    def toggle_handout(self, wanted: bool) -> None:
        """Zeigt ein Bild für die Spieler oder blendet es wieder aus."""
        panel = self._dm.table_panel
        if not wanted:
            self._beamer.hide_handout()
            return
        path = self._dm.ask_handout_file()
        if path is None:
            panel.show_handout(False)
            return
        try:
            pixmap = load_pixmap(Path(path))
        except MapLoadError as error:
            panel.show_handout(False)
            self._dm.show_error(str(error))
            return
        self._beamer.show_handout(pixmap)
        logger.info("Handout am Tisch: %s", path)

    def adjust_margins(self) -> None:
        """Lässt den DM den schwarzen Rand einstellen; auf dem Tisch ist ein Rahmen zu sehen."""
        if self._key is None:
            return
        profile = self._service.profile(self._key)
        if profile.pixels_per_inch is None:
            self._dm.show_info(NEED_CALIBRATION_TEXT)
            return
        view = self._beamer.map_view
        view.show_margin_frame(True)
        try:
            chosen = self._dm.ask_margins(
                profile.margins_cm,
                lambda margins: self._apply_margins(
                    dataclasses.replace(profile, margins_cm=margins)
                ),
            )
        finally:
            view.show_margin_frame(False)
            self._apply_margins(profile)
        if chosen is None or chosen == profile.margins_cm:
            return
        changed = dataclasses.replace(profile, margins_cm=chosen)
        self._service.set_profile(self._key, changed)
        self._apply_margins(changed)

    def _apply_margins(self, profile: DisplayProfile) -> None:
        """Rechnet den Rand des Profils in Fensterpixel um und zeigt ihn."""
        ppi = profile.pixels_per_inch
        if ppi is None:
            # Ohne Kalibrierung keine Umrechnung: lieber kein Rand als ein falscher.
            self._beamer.map_view.set_margins(0, 0, 0, 0)
            return
        top, right, bottom, left = (round(cm / CM_PER_INCH * ppi) for cm in profile.margins_cm)
        self._beamer.map_view.set_margins(top, right, bottom, left)
        self.refresh_outline()

    def set_rotation(self, degrees: int) -> None:
        """Dreht das Bild auf dem Tisch."""
        self._save(rotation=degrees)
        self._beamer.map_view.set_rotation(degrees)
        self.refresh_outline()

    def adjust_corners(self) -> None:
        """Lässt den DM die Ecken anpassen; auf dem Tisch ist dabei ein Gitter zu sehen.

        Eine neue Lage macht die Kalibrierung ungültig: Die Pixel sind auf dem
        Tisch danach anders groß.
        """
        if self._key is None:
            return
        before = self._service.profile(self._key).keystone
        self._beamer.show_keystone_pattern(True)
        try:
            chosen = self._dm.ask_keystone(before, self._beamer.set_keystone)
        finally:
            self._beamer.show_keystone_pattern(False)
            self._beamer.set_keystone(before)
        if chosen is None or chosen == before:
            return
        self._beamer.set_keystone(chosen)
        profile = self._service.profile(self._key)
        self._service.set_profile(
            self._key, dataclasses.replace(profile, corners=chosen.corners, pixels_per_inch=None)
        )
        self._table.set_pixels_per_inch(None)
        self._dm.grid_panel.set_calibration(None)
        self._apply_margins(self._service.profile(self._key))
        self._dm.show_info("Ecken gespeichert. Bitte den Tisch jetzt neu kalibrieren.")

    def set_overview(self, enabled: bool) -> None:
        """Ganze Karte zeigen oder zurück zum Ausschnitt."""
        self._beamer.map_view.set_overview(enabled)
        self.refresh_outline()

    def reset_view(self) -> None:
        """Neue Karte: Überblick aus, damit der Maßstab wieder stimmt."""
        self._dm.table_panel.overview_action.setChecked(False)

    def refresh_outline(self) -> None:
        """Zeigt im DM-Fenster den Ausschnitt des Tischs, im Überblick auch auf dem Tisch."""
        view = self._beamer.map_view
        area = view.section_area()
        self._dm.map_view.set_viewport_outline(area)
        view.set_viewport_outline(area)

    def _show(self, profile: DisplayProfile) -> None:
        view = self._beamer.map_view
        view.set_rotation(profile.rotation)
        view.set_brightness(profile.brightness)
        self._beamer.set_keystone(profile.keystone)
        self._apply_margins(profile)
        self._dm.table_panel.show_brightness(profile.brightness)
        self._dm.show_rotation(profile.rotation)
        self.refresh_outline()

    def _save(self, **changes: float) -> None:
        if self._key is None:
            return
        profile = dataclasses.replace(self._service.profile(self._key), **changes)  # type: ignore[arg-type]
        self._service.set_profile(self._key, profile)


def connect_table_display(
    dm_window: DmWindow, beamer_window: BeamerWindow, table: TableView, service: SettingsService
) -> TableController:
    """Richtet Überblick, Schwarzbild und Geräteprofile ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    return TableController(dm_window, beamer_window, table, service)
