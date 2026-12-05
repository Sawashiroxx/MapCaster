"""Fläche "Tisch" in der Seitenleiste: was der Tisch gerade zeigt.

Überblick, Schwarzbild, Helligkeit und Dunkelheit. Die Fläche entscheidet nichts selbst,
sie meldet per Signal.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QWidget

from mapcaster.application.display_profile import MAX_BRIGHTNESS, MIN_BRIGHTNESS
from mapcaster.domain.scene import MAX_DARKNESS
from mapcaster.ui.card import Card

OVERVIEW_SHORTCUT = "U"
BLACKOUT_SHORTCUT = "B"
SCALE_HINT_TEXT = (
    "Überblick (U) und Verschieben mit der rechten Maustaste wirken erst im "
    "echten Maßstab (M). Jetzt passt die ganze Karte auf den Tisch."
)
LIGHT_HINT_TEXT = "Licht siehst du erst bei Dunkelheit: Regler nach rechts."


class TablePanel(Card):
    """Überblick, Schwarzbild, Helligkeit, Dunkelheit.

    Signals:
        overview_toggled: Ganze Karte zeigen (``True``) oder wieder der Ausschnitt.
        blackout_toggled: Tisch schwarz (``True``) oder wieder die Karte.
        brightness_changed: Neue Helligkeit in Prozent (auch beim Ziehen).
        brightness_chosen: Endgültige Helligkeit (zum Speichern).
        darkness_changed: Dunkelheit auf der Karte in Prozent.
    """

    overview_toggled = Signal(bool)
    blackout_toggled = Signal(bool)
    brightness_changed = Signal(int)
    brightness_chosen = Signal(int)
    darkness_changed = Signal(int)
    handout_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; der Tisch zeigt die Karte in voller Helligkeit."""
        super().__init__("Tisch", parent)
        self.overview_action = QAction("Überblick", self)
        self.overview_action.setCheckable(True)
        self.overview_action.setShortcut(QKeySequence(OVERVIEW_SHORTCUT))
        self.overview_action.setToolTip(
            "Ganze Karte zeigen, Nebel bleibt. Der Rahmen zeigt, wo die Gruppe ist "
            f"(Taste {OVERVIEW_SHORTCUT})"
        )
        self.overview_action.toggled.connect(self.overview_toggled.emit)
        self.blackout_action = QAction("Schwarz", self)
        self.blackout_action.setCheckable(True)
        self.blackout_action.setShortcut(QKeySequence(BLACKOUT_SHORTCUT))
        self.blackout_action.setToolTip(f"Tisch sofort schwarz (Taste {BLACKOUT_SHORTCUT})")
        self.blackout_action.toggled.connect(self.blackout_toggled.emit)
        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        buttons.addWidget(self.button_for(self.overview_action))
        buttons.addWidget(self.button_for(self.blackout_action))
        self.body.addLayout(buttons)
        self.handout_action = QAction("Handout zeigen …", self)
        self.handout_action.setCheckable(True)
        self.handout_action.setToolTip(
            "Ein Bild groß auf den Tisch: Brief, Porträt, gefundene Karte. Nochmal: weg"
        )
        self.handout_action.toggled.connect(self.handout_toggled.emit)
        self.body.addWidget(self.button_for(self.handout_action))

        row = QHBoxLayout()
        row.addWidget(QLabel("Helligkeit"))
        row.addStretch()
        self.brightness_value = QLabel()
        self.brightness_value.setObjectName("cardValue")
        row.addWidget(self.brightness_value)
        self.body.addLayout(row)
        self.brightness_slider = QSlider(Qt.Orientation.Horizontal)
        self.brightness_slider.setObjectName("table_brightness")
        self.brightness_slider.setRange(MIN_BRIGHTNESS, MAX_BRIGHTNESS)
        self.brightness_slider.setValue(MAX_BRIGHTNESS)
        self.brightness_slider.valueChanged.connect(self._on_brightness)
        self.brightness_slider.sliderReleased.connect(
            lambda: self.brightness_chosen.emit(self.brightness_slider.value())
        )
        self.body.addWidget(self.brightness_slider)
        self._show_value(MAX_BRIGHTNESS)
        self._create_darkness()

    def _create_darkness(self) -> None:
        row = QHBoxLayout()
        row.addWidget(QLabel("Dunkelheit"))
        row.addStretch()
        self.darkness_value = QLabel()
        self.darkness_value.setObjectName("cardValue")
        row.addWidget(self.darkness_value)
        self.body.addLayout(row)
        self.darkness_slider = QSlider(Qt.Orientation.Horizontal)
        self.darkness_slider.setObjectName("table_darkness")
        self.darkness_slider.setRange(0, MAX_DARKNESS)
        self.darkness_slider.setToolTip(
            "Wie dunkel es auf der Karte ist. Figuren mit Licht leuchten, Wände werfen Schatten"
        )
        self.darkness_slider.valueChanged.connect(self.darkness_changed.emit)
        self.body.addWidget(self.darkness_slider)
        self.scale_hint = QLabel(SCALE_HINT_TEXT)
        self.scale_hint.setObjectName("cardHint")
        self.scale_hint.setWordWrap(True)
        self.body.addWidget(self.scale_hint)
        self.light_hint = QLabel(LIGHT_HINT_TEXT)
        self.light_hint.setObjectName("cardHint")
        self.light_hint.setWordWrap(True)
        self.light_hint.setVisible(False)
        self.body.addWidget(self.light_hint)
        self.show_darkness(0)

    def show_handout(self, shown: bool) -> None:
        """Hakt "Handout" ab oder nicht, ohne es neu zu melden."""
        self.handout_action.blockSignals(True)
        try:
            self.handout_action.setChecked(shown)
        finally:
            self.handout_action.blockSignals(False)

    def show_scale_hint(self, visible: bool) -> None:
        """Hinweis, solange der Tisch die ganze Karte einpasst."""
        self.scale_hint.setVisible(visible)

    def show_light_hint(self, visible: bool) -> None:
        """Hinweis, wenn Figuren Licht tragen, es aber taghell ist."""
        self.light_hint.setVisible(visible)

    def show_darkness(self, percent: int) -> None:
        """Zeigt die Dunkelheit, ohne sie zurückzumelden."""
        self.darkness_slider.blockSignals(True)
        self.darkness_slider.setValue(percent)
        self.darkness_slider.blockSignals(False)
        self.darkness_value.setText(f"{percent} %" if percent else "aus")

    def show_brightness(self, percent: int) -> None:
        """Zeigt einen Wert, der nicht vom Nutzer kam, ohne ihn zurückzumelden."""
        self.brightness_slider.blockSignals(True)
        self.brightness_slider.setValue(percent)
        self.brightness_slider.blockSignals(False)
        self._show_value(percent)

    def _show_value(self, percent: int) -> None:
        self.brightness_value.setText(f"{percent} %")

    def _on_brightness(self, percent: int) -> None:
        self._show_value(percent)
        self.brightness_changed.emit(percent)
        # Beim Ziehen erst am Ende speichern, nicht bei jedem Zwischenwert.
        if not self.brightness_slider.isSliderDown():
            self.brightness_chosen.emit(percent)
