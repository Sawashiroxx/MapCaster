"""Wendet ein :class:`~mapcaster.application.themes.Theme` auf die Qt-Oberfläche an.

Vorgehen nach Qt-Doku:

* Als Grundstil wird ``Fusion`` gesetzt. Er sieht auf Windows und Linux gleich
  aus und zeichnet alles selbst, statt das native Aussehen des Systems zu nutzen.
* Die Farben kommen ausschließlich über ein Stylesheet. Die Qt-Doku rät davon
  ab, ``QApplication.setPalette`` zusammen mit Stylesheets zu verwenden.
"""

from PySide6.QtWidgets import QApplication

from mapcaster.application.themes import Theme

BASE_STYLE = "Fusion"


def build_stylesheet(theme: Theme) -> str:
    """Erzeugt das Qt-Stylesheet für ein Theme.

    Args:
        theme: Das Farbthema.

    Returns:
        Stylesheet-Text für ``QApplication.setStyleSheet``.
    """
    return f"""
QMainWindow, QDialog {{
    background-color: {theme.background};
    color: {theme.text};
}}
QWidget {{
    color: {theme.text};
    font-size: 10pt;
}}
QLabel#placeholder {{
    color: {theme.muted_text};
    font-size: 14pt;
}}
QMenuBar {{
    background-color: {theme.surface};
    border-bottom: 1px solid {theme.accent};
    padding: 2px 4px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 4px 10px;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background-color: {theme.selection};
    color: {theme.selection_text};
}}
QMenu {{
    background-color: {theme.surface};
    border: 1px solid {theme.accent};
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px 6px 24px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {theme.selection};
    color: {theme.selection_text};
}}
QMenu::separator {{
    height: 1px;
    background: {theme.accent};
    margin: 4px 8px;
}}
"""


def init_style(app: QApplication) -> None:
    """Setzt einmalig beim Start den Grundstil ``Fusion``.

    Args:
        app: Die laufende Qt-Anwendung.
    """
    app.setStyle(BASE_STYLE)


def apply_theme(app: QApplication, theme: Theme) -> None:
    """Setzt das Stylesheet des Themes für die ganze Anwendung.

    Kann beliebig oft aufgerufen werden, z. B. beim Theme-Wechsel im Menü.

    Args:
        app: Die laufende Qt-Anwendung.
        theme: Das anzuwendende Theme.
    """
    app.setStyleSheet(build_stylesheet(theme))
