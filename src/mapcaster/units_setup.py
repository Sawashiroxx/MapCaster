"""Maßeinheiten umschalten (Teil der Composition Root wie ``app.py``)."""

from mapcaster.application.settings_service import SettingsService
from mapcaster.domain.units import Units
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow


def connect_units(
    dm_window: DmWindow, beamer_window: BeamerWindow, service: SettingsService
) -> None:
    """Zeigt beide Fenster in den gespeicherten Einheiten und reagiert auf das Menü."""

    def show(units: Units) -> None:
        dm_window.set_units(units)
        beamer_window.map_view.set_units(units)

    def choose(value: str) -> None:
        units = Units(value)
        service.set_units(units)
        show(units)

    dm_window.units_chosen.connect(choose)
    show(Units(service.current.units))
