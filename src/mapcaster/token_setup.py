"""Steckt Figuren, Monster, Fallen und Rätsel zusammen (Composition Root wie ``app.py``).

Verbindet die Fläche "Figuren & Objekte" und die Kartenansichten mit dem
:class:`TokenBoard` und den Vorlagen.
"""

from typing import TYPE_CHECKING

from mapcaster.application.template_library import TemplateError
from mapcaster.application.token_board import TokenError, TokenState
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace

INVALID_VALUES_TEXT = "Die Werte sind ungültig (Name leer oder Notizen zu lang)."


class TokenController:
    """Objekte anlegen, ziehen, einrasten, verstecken, Notizen, Vorlagen, entfernen."""

    def __init__(self, dm_window: DmWindow, beamer_window: BeamerWindow, tools: Workspace) -> None:
        """Verbindet Fläche, Kartenansichten, Brett und Vorlagen."""
        self._dm = dm_window
        self._beamer = beamer_window
        self._board = tools.tokens
        self._table = tools.table
        self._library = tools.templates
        panel = dm_window.token_panel
        panel.set_template_source(self._library.templates)
        self._board.add_listener(self._refresh)
        # Neue Feldgröße: Objekte wachsen mit.
        self._table.add_listener(lambda _state: self._refresh(self._board.state))
        panel.add_requested.connect(self.add)
        panel.save_template_requested.connect(self.save_template)
        panel.delete_template_requested.connect(self.delete_template)
        panel.edit_notes_requested.connect(self.edit_notes)
        panel.edit_requested.connect(self.edit_selected)
        panel.conditions_requested.connect(self.edit_conditions)
        panel.hide_toggled.connect(self.hide_selected)
        panel.remove_requested.connect(self.remove_selected)
        panel.damage_requested.connect(self.damage_selected)
        view = dm_window.map_view
        view.token_pressed.connect(
            lambda token_id: self._board.select(token_id if token_id >= 0 else None)
        )
        view.token_dragged.connect(self._board.move)
        view.token_dropped.connect(self.drop)

    def _snap_grid(self) -> GridSpec | None:
        # Einrasten nur, wenn das Raster zu sehen ist; sonst frei setzen.
        state = self._table.state
        return state.grid if state.show_grid else None

    def _refresh(self, state: TokenState) -> None:
        grid = self._table.state.grid
        self._dm.map_view.set_tokens(state.tokens, grid, state.selected)
        self._beamer.map_view.set_tokens(state.tokens, grid)
        self._dm.token_panel.show_selection(self._board.selected)

    def add(self, template: TokenTemplate | None) -> None:
        """Setzt ein Objekt in die Mitte dessen, was der Beamer gerade zeigt."""
        if template is None:
            self._dm.show_error(INVALID_VALUES_TEXT)
            return
        area = self._beamer.map_view.visible_map_area()
        if area is None:
            return
        # Nicht auf ein anderes Objekt: nächstes freie Feld um die Mitte.
        x, y = self._board.free_spot(
            area.x + area.width / 2, area.y + area.height / 2, template, self._table.state.grid
        )
        try:
            token = self._board.place(template, x, y)
        except TokenError as error:
            self._dm.show_error(str(error))
            return
        self._settle(token.token_id, token.x, token.y)

    def drop(self, token_id: int, x: float, y: float) -> None:
        """Lässt ein Objekt los; mit eingeblendetem Raster rastet es ein."""
        self._board.drop(token_id, x, y, self._snap_grid())

    def _settle(self, token_id: int, x: float, y: float) -> None:
        """Rastet nach dem Setzen oder Ändern ein; gehört zum selben Schritt."""
        self._board.drop(token_id, x, y, self._snap_grid(), new_step=False)

    def save_template(self, template: TokenTemplate | None) -> None:
        """Speichert die eingestellten Werte als eigene Vorlage."""
        if template is None:
            self._dm.show_error(INVALID_VALUES_TEXT)
            return
        try:
            saved = self._library.save_custom(template)
        except TemplateError as error:
            self._dm.show_error(str(error))
            return
        self._dm.token_panel.refresh_templates(select=saved)
        self._dm.show_info(f'Vorlage "{saved.name}" gespeichert ({saved.kind.label}).')

    def delete_template(self, template: TokenTemplate) -> None:
        """Löscht eine eigene Vorlage nach Rückfrage."""
        if not self._dm.ask_yes_no("Vorlage", f'Eigene Vorlage "{template.name}" löschen?'):
            return
        try:
            self._library.remove_custom(template)
        except TemplateError as error:
            self._dm.show_error(str(error))
            return
        self._dm.token_panel.refresh_templates()

    def edit_notes(self) -> None:
        """Notizen des ausgewählten Objekts bearbeiten."""
        selected = self._board.selected
        if selected is None:
            return
        text: str | None = selected.notes
        while True:
            text = self._dm.ask_text("Notizen", f"Notizen zu {selected.name}:", text or "")
            if text is None:
                return
            try:
                self._board.set_notes(selected.token_id, text)
            except TokenError as error:
                # Noch einmal fragen, damit der getippte Text nicht verloren geht.
                self._dm.show_error(str(error))
            else:
                return

    def edit_selected(self) -> None:
        """Name, Größe und Farbe des ausgewählten Objekts ändern."""
        selected = self._board.selected
        if selected is None:
            return
        values = self._dm.ask_token_values(selected)
        if values is None:
            return
        try:
            self._board.edit(
                selected.token_id,
                name=values.name,
                size=values.size,
                color=values.color,
                sight=values.sight,
                light=values.light,
                icon=values.icon,
                hp=values.hp,
                hp_max=values.hp_max,
                dc=values.dc,
                perception=values.perception,
                length=values.length,
            )
        except TokenError as error:
            self._dm.show_error(str(error))
            return
        if (values.size, values.length) != (selected.size, selected.length):
            # Andere Größen rasten an anderen Stellen ein.
            self._settle(selected.token_id, selected.x, selected.y)

    def edit_conditions(self) -> None:
        """Zustände des ausgewählten Objekts ändern."""
        selected = self._board.selected
        if selected is None:
            return
        conditions = self._dm.ask_conditions(selected)
        if conditions is not None:
            self._board.set_conditions(selected.token_id, conditions)

    def damage_selected(self) -> None:
        """Schaden oder Heilung für das ausgewählte Objekt (nur mit TP)."""
        selected = self._board.selected
        if selected is None or selected.hp_max == 0:
            return
        amount = self._dm.ask_damage(selected)
        if amount:
            self._board.damage(selected.token_id, amount)

    def hide_selected(self, hidden: bool) -> None:
        """Ausgewähltes vor den Spielern verstecken oder zeigen."""
        if self._board.selected is not None:
            self._board.set_hidden(self._board.selected.token_id, hidden)

    def remove_selected(self) -> None:
        """Ausgewähltes von der Karte nehmen."""
        if self._board.selected is not None:
            self._board.remove(self._board.selected.token_id)


def connect_tokens(
    dm_window: DmWindow, beamer_window: BeamerWindow, tools: Workspace
) -> TokenController:
    """Richtet Objekte ein.

    Der Controller lebt so lange wie das DM-Fenster: Dessen Signale halten
    die verbundenen Funktionen (und damit den Controller) fest.
    """
    return TokenController(dm_window, beamer_window, tools)
