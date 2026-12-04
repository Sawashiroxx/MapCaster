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
QScrollArea#sidebarScroll, QWidget#sidebar {{
    background: transparent;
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
QFrame#card {{
    background-color: {theme.surface};
    border: 1px solid {theme.muted_text};
    border-radius: 12px;
}}
QLabel#cardTitle {{
    color: {theme.accent};
    font-weight: bold;
}}
QLabel#cardValue, QLabel#cardHint {{
    color: {theme.muted_text};
}}
QToolButton#cardButton {{
    background-color: {theme.background};
    border: 1px solid {theme.muted_text};
    border-radius: 8px;
    padding: 7px 8px;
}}
QToolButton#cardButton:hover {{
    border-color: {theme.accent};
}}
QToolButton#cardButton:checked {{
    background-color: {theme.selection};
    border-color: {theme.selection};
    color: {theme.selection_text};
}}
QToolButton {{
    color: {theme.text};
    background: transparent;
    padding: 4px 8px;
    border: 1px solid transparent;
    border-radius: 4px;
}}
QToolButton:hover {{
    border-color: {theme.accent};
}}
QToolButton:checked {{
    background-color: {theme.selection};
    color: {theme.selection_text};
}}
QToolButton:disabled, QLabel:disabled {{
    color: {theme.muted_text};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {theme.background};
    border: 1px solid {theme.muted_text};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px;
    margin: -6px 0;
    background: {theme.accent};
    border-radius: 7px;
}}
QAbstractSpinBox, QLineEdit, QComboBox, QPlainTextEdit, QListWidget {{
    color: {theme.text};
    background-color: {theme.background};
    selection-color: {theme.selection_text};
    selection-background-color: {theme.selection};
    border: 1px solid {theme.muted_text};
    border-radius: 3px;
    padding: 2px 4px;
}}
/* Die Felder haben keine Pfeile (NoButtons). Ohne diese Regel reserviert das
   Stylesheet trotzdem Platz dafür und das Textfeld wird 1 px schmal. */
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border;
    width: 0px;
}}
QAbstractSpinBox:focus, QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus,
QListWidget:focus {{
    border-color: {theme.accent};
}}
QAbstractSpinBox:disabled, QLineEdit:disabled, QComboBox:disabled, QPlainTextEdit:disabled,
QListWidget:disabled {{
    color: {theme.muted_text};
}}
QComboBox QAbstractItemView {{
    color: {theme.text};
    background-color: {theme.surface};
    selection-color: {theme.selection_text};
    selection-background-color: {theme.selection};
    border: 1px solid {theme.accent};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {theme.muted_text};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QToolTip {{
    color: {theme.text};
    background-color: {theme.surface};
    border: 1px solid {theme.accent};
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
