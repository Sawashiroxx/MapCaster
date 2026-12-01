"""Was zu einem einzelnen Tisch-Bildschirm gehört (Beamer oder Fernseher im Tisch)."""

from dataclasses import dataclass

from mapcaster.domain.grid import check_pixels_per_inch

ROTATIONS: tuple[int, ...] = (0, 90, 180, 270)
MIN_BRIGHTNESS = 10
MAX_BRIGHTNESS = 100


@dataclass(frozen=True, slots=True)
class DisplayProfile:
    """Einstellungen eines Geräts.

    Attributes:
        pixels_per_inch: Kalibrierung, ``None`` = noch nicht kalibriert.
        rotation: Drehung des Bilds im Uhrzeigersinn in Grad.
        brightness: Helligkeit in Prozent.
    """

    pixels_per_inch: float | None = None
    rotation: int = 0
    brightness: int = MAX_BRIGHTNESS

    def __post_init__(self) -> None:
        """Prüft die Werte (sie können aus einer bearbeiteten Datei kommen).

        Raises:
            TypeError: Falscher Typ.
            ValueError: Wert außerhalb des erlaubten Bereichs.
        """
        ppi = self.pixels_per_inch
        if ppi is not None:
            if isinstance(ppi, bool) or not isinstance(ppi, int | float):
                msg = "pixels_per_inch muss eine Zahl oder null sein."
                raise TypeError(msg)
            check_pixels_per_inch(ppi)
        for name, value in (("rotation", self.rotation), ("brightness", self.brightness)):
            if isinstance(value, bool) or not isinstance(value, int):
                msg = f"{name} muss eine ganze Zahl sein."
                raise TypeError(msg)
        if self.rotation not in ROTATIONS:
            msg = f"rotation muss einer von {ROTATIONS} sein."
            raise ValueError(msg)
        if not MIN_BRIGHTNESS <= self.brightness <= MAX_BRIGHTNESS:
            msg = f"brightness muss zwischen {MIN_BRIGHTNESS} und {MAX_BRIGHTNESS} liegen."
            raise ValueError(msg)
