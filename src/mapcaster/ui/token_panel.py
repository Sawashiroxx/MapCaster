"""Fläche "Figuren & Objekte" in der Seitenleiste des DM-Fensters.

Figuren, Monster, Fallen und Rätsel anlegen, aus Vorlagen oder frei. Eigene
Vorlagen speichern und löschen. Das ausgewählte Objekt verstecken, seine
Notizen bearbeiten oder es entfernen. Verschoben wird direkt auf der Karte.
Die Fläche entscheidet nichts selbst, sie meldet per Signal.
"""

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QWidget,
)

from mapcaster.domain.token import (
    MAX_HP,
    MAX_NAME_LENGTH,
    MAX_NOTES_LENGTH,
    MAX_SIGHT,
    Token,
    TokenIcon,
    TokenKind,
    next_name,
)
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.domain.units import Units
from mapcaster.ui.card import Card

# (Anzeige, Felder) in der Reihenfolge der D&D-Größenklassen.
TOKEN_SIZE_CHOICES: tuple[tuple[str, float], ...] = (
    ("Winzig (½ Feld)", 0.5),
    ("Mittel (1 Feld)", 1.0),
    ("Groß (2 x 2)", 2.0),
    ("Riesig (3 x 3)", 3.0),
    ("Gigantisch (4 x 4)", 4.0),
)
# Kräftige Farben, die auf dunklen und hellen Karten auffallen.
TOKEN_COLOR_CHOICES: tuple[tuple[str, str], ...] = (
    ("Rot", "#c0392b"),
    ("Blau", "#2e6fd8"),
    ("Grün", "#1e9e57"),
    ("Gelb", "#d4a017"),
    ("Lila", "#8e44ad"),
    ("Grau", "#6b7280"),
)
DEFAULT_TOKEN_NAME = "Held 1"
FREE_TEMPLATE_TEXT = "(frei)"
CUSTOM_MARK = "★ "
REMOVE_SHORTCUT = "Del"
HIDE_SHORTCUT = "H"
EDIT_SHORTCUT = "F2"
CONDITIONS_SHORTCUT = "C"
DAMAGE_SHORTCUT = "P"
SEARCH_SHORTCUT = "R"
NO_HP_TEXT = chr(0x2013)  # Gedankenstrich: ohne TP
HP_TOOLTIP = "Trefferpunkte; siehst nur du. 0 = ohne TP"
NO_SELECTION_TEXT = "Nichts ausgewählt. Klicke ein Objekt auf der Karte an."
NOTES_HEIGHT = 54

TemplateSource = Callable[[TokenKind], Sequence[TokenTemplate]]


def color_icon(color: str) -> QIcon:
    """Kleines Farbfeld für Auswahllisten."""
    pixmap = QPixmap(14, 14)
    pixmap.fill(QColor(color))
    return QIcon(pixmap)


SIGHT_TOOLTIP = "So weit lichtet sich der Nebel, wenn die Sicht der Figuren an ist"
LIGHT_TOOLTIP = "So weit leuchtet es, wenn es auf der Karte dunkel ist"


class ReachBox(QSpinBox):
    """Eingabe einer Weite in Feldern; daneben steht die Entfernung im Spiel."""

    def __init__(self, value: int, units: Units, tooltip: str) -> None:
        """Startet mit einem Wert."""
        super().__init__()
        self._units = units
        self.setRange(0, MAX_SIGHT)
        self.setSpecialValueText("keine")
        self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        # Nur per Klick, sonst landen Tastenkürzel als Ziffern im Feld.
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setToolTip(tooltip)
        self.valueChanged.connect(self._update_suffix)
        self.setValue(value)
        self._update_suffix()

    def set_units(self, units: Units) -> None:
        """Zeigt die Entfernung in anderen Maßeinheiten."""
        self._units = units
        self._update_suffix()

    def _update_suffix(self) -> None:
        self.setSuffix(f" Felder ({self._units.distance(self.value())})")


class TokenPanel(Card):
    """Objekte anlegen, Vorlagen verwalten, Ausgewähltes bearbeiten.

    Signals:
        add_requested: Neues Objekt nach diesen Werten (:class:`TokenTemplate`).
        save_template_requested: Aktuelle Werte als eigene Vorlage (:class:`TokenTemplate`).
        delete_template_requested: Diese eigene Vorlage löschen (:class:`TokenTemplate`).
        hide_toggled: Ausgewähltes vor den Spielern verstecken (``True``) oder zeigen.
        edit_notes_requested: Notizen des Ausgewählten bearbeiten.
        edit_requested: Name, Größe, Farbe und Sicht des Ausgewählten ändern.
        conditions_requested: Zustände des Ausgewählten ändern.
        remove_requested: Ausgewähltes entfernen.
    """

    add_requested = Signal(object)
    save_template_requested = Signal(object)
    delete_template_requested = Signal(object)
    hide_toggled = Signal(bool)
    edit_notes_requested = Signal()
    edit_requested = Signal()
    conditions_requested = Signal()
    remove_requested = Signal()
    damage_requested = Signal()
    search_requested = Signal()
    notice_reveal_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; Vorlagen kommen über :meth:`set_template_source`."""
        super().__init__("Figuren & Objekte", parent)
        self._templates: TemplateSource = lambda _kind: ()
        self._create_form()
        self._create_buttons()
        self._create_selection()
        self._on_kind_changed()
        self.show_selection(None)

    # --- Aufbau ------------------------------------------------------------------

    def _create_form(self) -> None:
        form = QFormLayout()
        form.setSpacing(6)
        self.kind_box = QComboBox()
        self.kind_box.setObjectName("token_kind")
        for kind in TokenKind:
            self.kind_box.addItem(kind.label, kind)
        self.kind_box.currentIndexChanged.connect(self._on_kind_changed)
        form.addRow("Art", self.kind_box)

        self.template_box = QComboBox()
        self.template_box.setObjectName("token_template")
        self.template_box.setToolTip("Fertige Werte übernehmen; ★ = eigene Vorlage")
        self.template_box.activated.connect(self._on_template_chosen)
        form.addRow("Vorlage", self.template_box)

        self.name_edit = QLineEdit(DEFAULT_TOKEN_NAME)
        self.name_edit.setObjectName("token_name")
        self.name_edit.setMaxLength(MAX_NAME_LENGTH)
        self.name_edit.setPlaceholderText("z. B. Goblin 1")
        # Enter im Namensfeld setzt das Objekt; danach gehen Tasten wieder an die Karte.
        self.name_edit.returnPressed.connect(self._request_add)
        form.addRow("Name", self.name_edit)

        self.size_box = QComboBox()
        self.size_box.setObjectName("token_size")
        for text, size in TOKEN_SIZE_CHOICES:
            self.size_box.addItem(text, size)
        self.size_box.setCurrentIndex(1)
        form.addRow("Größe", self.size_box)

        self.color_box = QComboBox()
        self.color_box.setObjectName("token_color")
        for text, color in TOKEN_COLOR_CHOICES:
            self.color_box.addItem(color_icon(color), text, color)
        form.addRow("Farbe", self.color_box)

        self.sight_box = ReachBox(0, Units.METRIC, SIGHT_TOOLTIP)
        self.sight_box.setObjectName("token_sight")
        self.sight_box.editingFinished.connect(self.sight_box.clearFocus)
        form.addRow("Sicht", self.sight_box)
        self.light_box = ReachBox(0, Units.METRIC, LIGHT_TOOLTIP)
        self.light_box.setObjectName("token_light")
        self.light_box.editingFinished.connect(self.light_box.clearFocus)
        form.addRow("Licht", self.light_box)
        self.hp_box = hp_box(0)
        self.hp_box.setObjectName("token_hp")
        form.addRow("TP", self.hp_box)

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setObjectName("token_notes")
        self.notes_edit.setPlaceholderText("Notizen nur für dich (Werte, Lösung …)")
        self.notes_edit.setFixedHeight(NOTES_HEIGHT)
        self.notes_edit.setTabChangesFocus(True)
        form.addRow("Notizen", self.notes_edit)

        self.hidden_check = QCheckBox("Versteckt setzen")
        self.hidden_check.setToolTip("Spieler sehen das Objekt erst, wenn du es zeigst")
        form.addRow("", self.hidden_check)
        self.body.addLayout(form)

    def _create_buttons(self) -> None:
        self.add_action = QAction("Setzen", self)
        self.add_action.setToolTip("Setzt das Objekt in die Mitte des Beamer-Bilds")
        self.add_action.triggered.connect(self._request_add)
        self.save_template_action = QAction("Als Vorlage", self)
        self.save_template_action.setToolTip("Aktuelle Werte als eigene Vorlage speichern")
        self.save_template_action.triggered.connect(
            lambda: self.save_template_requested.emit(self.current_template())
        )
        self.delete_template_action = QAction("Vorlage löschen", self)
        self.delete_template_action.setToolTip("Gewählte eigene Vorlage löschen")
        self.delete_template_action.triggered.connect(self._request_delete_template)
        grid = QGridLayout()
        grid.setSpacing(6)
        grid.addWidget(self.button_for(self.add_action), 0, 0, 1, 2)
        grid.addWidget(self.button_for(self.save_template_action), 1, 0)
        grid.addWidget(self.button_for(self.delete_template_action), 1, 1)
        self.body.addLayout(grid)

    def _create_selection(self) -> None:
        self.selection_label = QLabel(NO_SELECTION_TEXT)
        self.selection_label.setObjectName("cardHint")
        self.selection_label.setWordWrap(True)
        self.body.addWidget(self.selection_label)

        self.hide_action = QAction("Vor Spielern verstecken", self)
        self.hide_action.setCheckable(True)
        self.hide_action.setShortcut(QKeySequence(HIDE_SHORTCUT))
        self.hide_action.setToolTip(f"Spieler sehen es nicht (Taste {HIDE_SHORTCUT})")
        self.hide_action.toggled.connect(self.hide_toggled.emit)
        self.notes_action = QAction("Notizen …", self)
        self.notes_action.setToolTip("Notizen des ausgewählten Objekts bearbeiten")
        self.notes_action.triggered.connect(self.edit_notes_requested.emit)
        self.edit_action = QAction("Ändern …", self)
        self.edit_action.setShortcut(QKeySequence(EDIT_SHORTCUT))
        self.edit_action.setToolTip(
            f"Name, Größe, Farbe, Sicht und Licht ändern (Taste {EDIT_SHORTCUT})"
        )
        self.edit_action.triggered.connect(self.edit_requested.emit)
        self.conditions_action = QAction("Zustände …", self)
        self.conditions_action.setShortcut(QKeySequence(CONDITIONS_SHORTCUT))
        self.conditions_action.setToolTip(
            f"Vergiftet, liegend, tot … (Taste {CONDITIONS_SHORTCUT})"
        )
        self.conditions_action.triggered.connect(self.conditions_requested.emit)
        self.damage_action = QAction("Schaden …", self)
        self.damage_action.setShortcut(QKeySequence(DAMAGE_SHORTCUT))
        self.damage_action.setToolTip(
            f"Schaden abziehen oder heilen; bei 0 TP tot bzw. bewusstlos (Taste {DAMAGE_SHORTCUT})"
        )
        self.damage_action.triggered.connect(self.damage_requested.emit)
        self.search_action = QAction("Suchen …", self)
        self.search_action.setShortcut(QKeySequence(SEARCH_SHORTCUT))
        self.search_action.setToolTip(
            f"Wurf eingeben: Welche versteckten Fallen und Rätsel in der Nähe "
            f"findet die Figur? (Taste {SEARCH_SHORTCUT})"
        )
        self.search_action.triggered.connect(self.search_requested.emit)
        self.remove_action = QAction("Entfernen", self)
        self.remove_action.setShortcut(QKeySequence(REMOVE_SHORTCUT))
        self.remove_action.setToolTip("Von der Karte nehmen (Entf)")
        self.remove_action.triggered.connect(self.remove_requested.emit)
        grid = QGridLayout()
        grid.setSpacing(6)
        grid.addWidget(self.button_for(self.hide_action), 0, 0, 1, 2)
        grid.addWidget(self.button_for(self.edit_action), 1, 0)
        grid.addWidget(self.button_for(self.notes_action), 1, 1)
        grid.addWidget(self.button_for(self.conditions_action), 2, 0)
        grid.addWidget(self.button_for(self.remove_action), 2, 1)
        grid.addWidget(self.button_for(self.damage_action), 3, 0)
        grid.addWidget(self.button_for(self.search_action), 3, 1)
        self.body.addLayout(grid)
        self._create_notice()

    def _create_notice(self) -> None:
        """Hinweis der passiven Wahrnehmung: nur am Laptop, aufdecken entscheidest du."""
        self.notice_label = QLabel()
        self.notice_label.setObjectName("cardHint")
        self.notice_label.setWordWrap(True)
        self.notice_reveal_action = QAction("Aufdecken", self)
        self.notice_reveal_action.setToolTip("Die bemerkten Objekte den Spielern zeigen")
        self.notice_reveal_action.triggered.connect(self.notice_reveal_requested.emit)
        self.notice_dismiss_action = QAction("Ignorieren", self)
        self.notice_dismiss_action.setToolTip("Hinweis ausblenden, nichts aufdecken")
        self.notice_dismiss_action.triggered.connect(lambda: self.show_notice(None))
        notice_row = QGridLayout()
        notice_row.setSpacing(6)
        self._notice_buttons = (
            self.button_for(self.notice_reveal_action),
            self.button_for(self.notice_dismiss_action),
        )
        notice_row.addWidget(self._notice_buttons[0], 0, 0)
        notice_row.addWidget(self._notice_buttons[1], 0, 1)
        self.body.addWidget(self.notice_label)
        self.body.addLayout(notice_row)
        self.show_notice(None)

    # --- Vorlagen ----------------------------------------------------------------

    def set_template_source(self, source: TemplateSource) -> None:
        """Woher die Vorlagen einer Art kommen; die erste Vorlage wird gleich übernommen."""
        self._templates = source
        self._on_kind_changed()

    @property
    def current_kind(self) -> TokenKind:
        """Gewählte Art."""
        return TokenKind(self.kind_box.currentData())

    def refresh_templates(self, select: TokenTemplate | None = None) -> None:
        """Füllt die Vorlagen der gewählten Art neu (z. B. nach dem Speichern)."""
        self.template_box.clear()
        self.template_box.addItem(FREE_TEMPLATE_TEXT, None)
        for template in self._templates(self.current_kind):
            prefix = "" if template.builtin else CUSTOM_MARK
            self.template_box.addItem(prefix + template.name, template)
        if select is not None:
            for index in range(self.template_box.count()):
                if self.template_box.itemData(index) == select:
                    self.template_box.setCurrentIndex(index)
        self._update_template_buttons()

    def _chosen_template(self) -> TokenTemplate | None:
        data = self.template_box.currentData()
        return data if isinstance(data, TokenTemplate) else None

    def _update_template_buttons(self) -> None:
        chosen = self._chosen_template()
        self.delete_template_action.setEnabled(chosen is not None and not chosen.builtin)

    def _on_kind_changed(self) -> None:
        kind = self.current_kind
        self.hidden_check.setChecked(kind.hidden_by_default)
        self.refresh_templates()
        first = self.template_box.itemData(1) if self.template_box.count() > 1 else None
        if isinstance(first, TokenTemplate):
            self.template_box.setCurrentIndex(1)
            self._apply(first)

    def _on_template_chosen(self, _index: int) -> None:
        chosen = self._chosen_template()
        if chosen is not None:
            self._apply(chosen)
        self._update_template_buttons()

    def _apply(self, template: TokenTemplate) -> None:
        self.name_edit.setText(template.name)
        self.size_box.setCurrentIndex(self.size_box.findData(template.size))
        color = self.color_box.findData(template.color)
        if color < 0:
            # Eigene Farbe aus einer Vorlagendatei: als zusätzlicher Eintrag.
            self.color_box.addItem(color_icon(template.color), template.color, template.color)
            color = self.color_box.count() - 1
        self.color_box.setCurrentIndex(color)
        self.notes_edit.setPlainText(template.notes)
        self.hidden_check.setChecked(template.hidden)
        self.sight_box.setValue(template.sight)
        self.light_box.setValue(template.light)
        self.hp_box.setValue(template.hp_max)

    def current_template(self) -> TokenTemplate | None:
        """Die eingestellten Werte als Vorlage, oder ``None`` bei ungültigen Werten."""
        name = self.name_edit.text().strip() or DEFAULT_TOKEN_NAME
        notes = self.notes_edit.toPlainText()[:MAX_NOTES_LENGTH]
        try:
            return TokenTemplate(
                name,
                self.current_kind,
                float(self.size_box.currentData()),
                str(self.color_box.currentData()),
                notes,
                self.hidden_check.isChecked(),
                sight=self.sight_box.value(),
                light=self.light_box.value(),
                icon=self._template_icon(),
                hp_max=self.hp_box.value(),
                dc=self._chosen_value("dc"),
                perception=self._chosen_value("perception"),
            )
        except ValueError:
            return None

    def _chosen_value(self, field: str) -> int:
        """SG oder passive Wahrnehmung der gewählten Vorlage (die Fläche hat kein Feld dafür)."""
        chosen = self._chosen_template()
        if chosen is None or chosen.kind is not self.current_kind:
            return 0
        return int(getattr(chosen, field))

    def _template_icon(self) -> TokenIcon:
        """Bild der gewählten Vorlage; die Fläche selbst hat kein Feld dafür."""
        chosen = self._chosen_template()
        if chosen is None or chosen.kind is not self.current_kind:
            return TokenIcon.NONE
        return chosen.icon

    def _request_add(self) -> None:
        template = self.current_template()
        self.add_requested.emit(template)
        if template is not None:
            # Für das nächste gleich weiterzählen: "Goblin 1" -> "Goblin 2".
            self.name_edit.setText(next_name(template.name))
        self.name_edit.clearFocus()

    def _request_delete_template(self) -> None:
        chosen = self._chosen_template()
        if chosen is not None and not chosen.builtin:
            self.delete_template_requested.emit(chosen)

    # --- Auswahl -----------------------------------------------------------------

    def show_notice(self, text: str | None) -> None:
        """Zeigt einen Hinweis der passiven Wahrnehmung oder blendet ihn aus."""
        shown = text is not None
        self.notice_label.setText(text or "")
        self.notice_label.setVisible(shown)
        _set_shown(self._notice_buttons, shown)
        self.notice_reveal_action.setEnabled(shown)
        self.notice_dismiss_action.setEnabled(shown)

    @property
    def notice_shown(self) -> bool:
        """Ob gerade ein Hinweis zu sehen ist."""
        return self.notice_reveal_action.isEnabled()

    def show_selection(self, token: Token | None) -> None:
        """Zeigt das ausgewählte Objekt, ohne dabei Signale auszulösen."""
        self.hide_action.blockSignals(True)
        try:
            self.hide_action.setChecked(token is not None and token.hidden)
        finally:
            self.hide_action.blockSignals(False)
        for action in (
            self.hide_action,
            self.edit_action,
            self.notes_action,
            self.conditions_action,
            self.remove_action,
        ):
            action.setEnabled(token is not None)
        self.damage_action.setEnabled(token is not None and token.hp_max > 0)
        self.search_action.setEnabled(
            token is not None and token.kind in {TokenKind.FIGURE, TokenKind.MONSTER}
        )
        if token is None:
            self.selection_label.setText(NO_SELECTION_TEXT)
            return
        state = "versteckt" if token.hidden else "für Spieler sichtbar"
        text = f"Ausgewählt: {token.name} ({token.kind.label}, {state})"
        if token.hp_max:
            text += f"\nTP {token.hp} / {token.hp_max}"
        if token.dc:
            text += f"\nSG {token.dc} zum Entdecken"
        if token.perception:
            text += f"\nPassive Wahrnehmung {token.perception}"
        if token.conditions:
            text += "\n" + ", ".join(condition.label for condition in token.conditions)
        if token.notes:
            text += f"\n{token.notes}"
        self.selection_label.setText(text)


def _set_shown(widgets: tuple[QWidget, ...], shown: bool) -> None:
    for widget in widgets:
        widget.setVisible(shown)


def hp_box(value: int) -> QSpinBox:
    """Eingabe für Trefferpunkte; 0 zeigt einen Strich (ohne TP)."""
    box = QSpinBox()
    box.setRange(0, MAX_HP)
    box.setSpecialValueText(NO_HP_TEXT)
    box.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
    box.setToolTip(HP_TOOLTIP)
    box.setValue(value)
    return box
