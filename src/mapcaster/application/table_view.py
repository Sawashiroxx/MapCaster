"""Was der Beamer auf dem Tisch zeigt: Raster, Maßstab und Ausschnitt.

Ohne Kalibrierung passt der Beamer die ganze Karte ein. Nach der
Kalibrierung kann der DM auf "echten Maßstab" schalten: Dann ist ein
Rasterfeld auf dem Tisch genau 1 Zoll groß. Weil die Karte dabei meist
größer als der Tisch ist, zeigt der Beamer nur einen Ausschnitt; dessen
Mitte (``center``) verschiebt der DM.
"""

import dataclasses
import logging
from collections.abc import Callable
from dataclasses import dataclass

from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec, check_pixels_per_inch, pixels_per_inch
from mapcaster.domain.scene import check_darkness

logger = logging.getLogger(__name__)

# Startwert für die Feldgröße, bis der DM die echte Größe der Karte einstellt.
DEFAULT_CELL_PX = 100.0


class NotCalibratedError(Exception):
    """Echter Maßstab geht erst, wenn der Beamer kalibriert ist."""


@dataclass(frozen=True, slots=True)
class TableState:
    """Momentaufnahme der Tischansicht.

    Attributes:
        grid: Raster der Karte (in Kartenpixeln).
        show_grid: Ob das Raster eingeblendet wird.
        true_scale: Ob der Beamer im echten Maßstab zeigt (1 Feld = 1 Zoll).
        center: Kartenpunkt in der Mitte des Beamerbilds (nur bei echtem Maßstab).
        pixels_per_inch: Kalibrierung, ``None`` = noch nicht kalibriert.
        darkness: Dunkelheit in Prozent; 0 = taghell.
    """

    grid: GridSpec
    show_grid: bool
    true_scale: bool
    center: tuple[float, float]
    pixels_per_inch: float | None
    darkness: int = 0

    @property
    def beamer_scale(self) -> float | None:
        """Beamerpixel pro Kartenpixel im echten Maßstab, sonst ``None`` (= einpassen)."""
        if not self.true_scale or self.pixels_per_inch is None:
            return None
        return self.pixels_per_inch / self.grid.cell_px


TableListener = Callable[[TableState], None]


class TableView:
    """Hält die Tischansicht und meldet jede Änderung an die Zuhörer."""

    def __init__(self, pixels_per_inch: float | None = None) -> None:
        """Startet mit Raster aus, Einpassen und ohne Karte.

        Args:
            pixels_per_inch: Gespeicherte Kalibrierung oder ``None``.
        """
        if pixels_per_inch is not None:
            check_pixels_per_inch(pixels_per_inch)
        self._state = TableState(
            grid=GridSpec(DEFAULT_CELL_PX),
            show_grid=False,
            true_scale=False,
            center=(0.0, 0.0),
            pixels_per_inch=pixels_per_inch,
        )
        self._map_size: tuple[int, int] | None = None
        self._listeners: list[TableListener] = []

    @property
    def state(self) -> TableState:
        """Der aktuelle Zustand."""
        return self._state

    def add_listener(self, listener: TableListener) -> None:
        """Meldet künftig jede Änderung an ``listener``."""
        self._listeners.append(listener)

    def start_new_map(self, battle_map: BattleMap) -> None:
        """Neue Karte: Ausschnitt in die Kartenmitte, taghell. Raster und Maßstab bleiben.

        Karten aus derselben Quelle haben oft dieselbe Feldgröße, deshalb wird
        das Raster nicht zurückgesetzt.
        """
        self._map_size = (battle_map.width, battle_map.height)
        self._set(
            dataclasses.replace(
                self._state,
                center=(battle_map.width / 2, battle_map.height / 2),
                darkness=0,
            )
        )

    def set_grid(self, cell_px: float, offset_x: float, offset_y: float) -> None:
        """Stellt das Raster ein.

        Raises:
            ValueError: Ungültige Werte (siehe :class:`GridSpec`). Dann ändert sich nichts.
        """
        self._set(dataclasses.replace(self._state, grid=GridSpec(cell_px, offset_x, offset_y)))

    def set_show_grid(self, visible: bool) -> None:
        """Raster ein- oder ausblenden."""
        self._set(dataclasses.replace(self._state, show_grid=visible))

    def set_darkness(self, percent: int) -> None:
        """Stellt die Dunkelheit ein (0 = taghell, 100 = schwarz).

        Raises:
            ValueError: Außerhalb von 0 bis 100. Dann ändert sich nichts.
        """
        check_darkness(percent)
        self._set(dataclasses.replace(self._state, darkness=percent))

    def set_true_scale(self, enabled: bool) -> None:
        """Schaltet zwischen echtem Maßstab und Einpassen um.

        Raises:
            NotCalibratedError: Einschalten ohne Kalibrierung. Dann ändert sich nichts.
        """
        if enabled and self._state.pixels_per_inch is None:
            msg = "Der Beamer ist noch nicht kalibriert."
            raise NotCalibratedError(msg)
        self._set(dataclasses.replace(self._state, true_scale=enabled))

    def set_pixels_per_inch(self, value: float | None) -> None:
        """Übernimmt die Kalibrierung des aktuellen Geräts.

        Bei ``None`` (nicht kalibriert) zeigt der Tisch die ganze Karte. Der
        Wunsch "echter Maßstab" bleibt gemerkt, z. B. wenn das Kabel nur kurz ab ist.

        Raises:
            ValueError: Wert unplausibel. Dann ändert sich nichts.
        """
        if value is not None:
            check_pixels_per_inch(value)
        self._set(dataclasses.replace(self._state, pixels_per_inch=value))

    def calibrate(self, line_px: float, measured_cm: float) -> float:
        """Übernimmt die Lineal-Messung der Kalibrierlinie.

        Args:
            line_px: Länge der projizierten Linie in Beamerpixeln.
            measured_cm: Gemessene Länge auf dem Tisch in Zentimetern.

        Returns:
            Die neue Kalibrierung in Beamerpixeln pro Zoll.

        Raises:
            ValueError: Messung unplausibel. Dann ändert sich nichts.
        """
        value = pixels_per_inch(line_px, measured_cm)
        self.set_pixels_per_inch(value)
        logger.info(
            "Beamer kalibriert: %.0f px = %.1f cm -> %.2f px/Zoll", line_px, measured_cm, value
        )
        return value

    def restore(
        self, grid: GridSpec, *, show_grid: bool, true_scale: bool, center: tuple[float, float]
    ) -> None:
        """Übernimmt Raster und Ausschnitt aus einer Szene.

        Die Kalibrierung bleibt die des Beamers. Ohne Kalibrierung wird
        "echter Maßstab" nicht eingeschaltet.
        """
        calibrated = self._state.pixels_per_inch is not None
        self._set(
            dataclasses.replace(
                self._state,
                grid=grid,
                show_grid=show_grid,
                true_scale=true_scale and calibrated,
                center=self._clamp(*center),
            )
        )

    def move_center(self, dx: float, dy: float) -> None:
        """Verschiebt den Beamer-Ausschnitt um (``dx``, ``dy``) Kartenpixel.

        Die Mitte bleibt auf der Karte, sonst wäre der Tisch irgendwann leer.
        """
        x, y = self._state.center
        self._set(dataclasses.replace(self._state, center=self._clamp(x + dx, y + dy)))

    def _clamp(self, x: float, y: float) -> tuple[float, float]:
        if self._map_size is None:
            return x, y
        width, height = self._map_size
        return min(max(x, 0.0), float(width)), min(max(y, 0.0), float(height))

    def _set(self, state: TableState) -> None:
        self._state = state
        logger.debug("Tischansicht: %s", self._state)
        for listener in self._listeners:
            listener(self._state)
