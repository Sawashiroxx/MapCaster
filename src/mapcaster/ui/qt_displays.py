"""Übersetzung zwischen Qt-Bildschirmen (``QScreen``) und der Domäne (``Display``).

Das ist die einzige Stelle, an der ``QScreen`` und ``Display`` aufeinandertreffen.
"""

from PySide6.QtGui import QGuiApplication, QScreen

from mapcaster.domain.display import Display


def to_display(screen: QScreen, *, is_primary: bool) -> Display:
    """Wandelt einen Qt-Bildschirm in ein Domänen-``Display`` um.

    Args:
        screen: Der Qt-Bildschirm.
        is_primary: Ob es der Hauptbildschirm ist.

    Returns:
        Die Qt-freie Beschreibung des Bildschirms.
    """
    geometry = screen.geometry()
    parts = (screen.manufacturer(), screen.model(), screen.serialNumber())
    return Display(
        name=screen.name(),
        x=geometry.x(),
        y=geometry.y(),
        width=geometry.width(),
        height=geometry.height(),
        is_primary=is_primary,
        device=" ".join(part.strip() for part in parts if part.strip()),
    )


def current_displays() -> list[Display]:
    """Liefert alle Bildschirme, die Qt gerade kennt.

    Returns:
        Liste der Bildschirme in der Reihenfolge, die Qt meldet.
    """
    primary = QGuiApplication.primaryScreen()
    return [
        to_display(screen, is_primary=screen is primary) for screen in QGuiApplication.screens()
    ]


def find_screen(display: Display) -> QScreen | None:
    """Sucht den Qt-Bildschirm zu einem Domänen-``Display``.

    Args:
        display: Der gesuchte Bildschirm.

    Returns:
        Den passenden ``QScreen`` oder ``None``, falls er inzwischen
        abgesteckt wurde.
    """
    for screen in QGuiApplication.screens():
        if screen.name() == display.name:
            return screen
    return None
