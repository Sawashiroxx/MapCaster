"""Die Farbthemen der Oberfläche als reine Daten.

Hier stehen nur Namen und Farben, kein Qt. Wie ein Theme auf die Fenster
angewendet wird, entscheidet :mod:`mapcaster.ui.theming`.

Das Beamer-Bild ist von den Themes ausgenommen: Es bleibt immer schwarz,
weil Schwarz beim Beamer "kein Licht" bedeutet.
"""

import re
from dataclasses import dataclass, fields

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


class UnknownThemeError(ValueError):
    """Ein Theme mit dieser Kennung gibt es nicht."""


@dataclass(frozen=True, slots=True)
class Theme:
    """Ein Farbthema.

    Attributes:
        theme_id: Kennung für die Einstellungsdatei, z. B. ``"drachenhort"``.
        display_name: Name im Menü.
        background: Fensterhintergrund.
        surface: Flächen wie Menüs und Leisten.
        text: Haupttextfarbe.
        muted_text: Zweitrangiger Text, z. B. Hinweise.
        accent: Akzentfarbe für Hervorhebungen und Rahmen.
        selection: Hintergrund für ausgewählte Einträge.
        selection_text: Textfarbe auf ``selection``.
    """

    theme_id: str
    display_name: str
    background: str
    surface: str
    text: str
    muted_text: str
    accent: str
    selection: str
    selection_text: str

    def __post_init__(self) -> None:
        """Prüft, dass alle Farben im Format ``#rrggbb`` angegeben sind."""
        for field in fields(self):
            if field.name in {"theme_id", "display_name"}:
                continue
            value = getattr(self, field.name)
            if not _HEX_COLOR.match(value):
                msg = f"Theme '{self.theme_id}': {field.name}='{value}' ist keine Farbe #rrggbb."
                raise ValueError(msg)


DRACHENHORT = Theme(
    theme_id="drachenhort",
    display_name="Drachenhort (dunkel)",
    background="#14111f",
    surface="#1f1a30",
    text="#ece4d0",
    muted_text="#a99f8a",
    accent="#d4a24c",
    selection="#8e1f35",
    selection_text="#fff4dd",
)

MITTERNACHT = Theme(
    theme_id="mitternacht",
    display_name="Mitternacht (dunkel)",
    background="#0f141c",
    surface="#18202c",
    text="#e3e8ef",
    muted_text="#93a0b2",
    accent="#4fb3a9",
    selection="#245f66",
    selection_text="#f2fbfa",
)

PERGAMENT = Theme(
    theme_id="pergament",
    display_name="Pergament (hell)",
    background="#f2e8d3",
    surface="#e6d8b8",
    text="#2a1f14",
    muted_text="#5e4d38",
    accent="#8a2b2b",
    selection="#8a2b2b",
    selection_text="#fff8ea",
)

DRACHENBLUT = Theme(
    theme_id="drachenblut",
    display_name="Drachenblut (schwarz-rot)",
    background="#0a0708",
    surface="#170c0f",
    text="#f1e4e4",
    muted_text="#a8898c",
    accent="#d11f35",
    selection="#7d0f1e",
    selection_text="#ffecec",
)

# Reihenfolge = Reihenfolge im Menü. Das erste Theme ist der Standard.
THEMES: tuple[Theme, ...] = (DRACHENHORT, DRACHENBLUT, MITTERNACHT, PERGAMENT)
DEFAULT_THEME_ID = THEMES[0].theme_id


def theme_ids() -> frozenset[str]:
    """Alle gültigen Theme-Kennungen."""
    return frozenset(theme.theme_id for theme in THEMES)


def get_theme(theme_id: str) -> Theme:
    """Sucht ein Theme anhand seiner Kennung.

    Args:
        theme_id: Kennung, z. B. ``"drachenhort"``.

    Returns:
        Das passende Theme.

    Raises:
        UnknownThemeError: Wenn es kein Theme mit dieser Kennung gibt.
    """
    for theme in THEMES:
        if theme.theme_id == theme_id:
            return theme
    msg = f"Unbekanntes Theme '{theme_id}'."
    raise UnknownThemeError(msg)
