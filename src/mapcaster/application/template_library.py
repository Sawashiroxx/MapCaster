"""Anwendungsfall: Vorlagen für Monster, Fallen und Rätsel verwalten.

Eingebaute Vorlagen sind fest. Eigene Vorlagen legt der DM an; sie werden
über ein :class:`TemplateRepository` gespeichert (Datei in der
Persistenzschicht). Eine eigene Vorlage mit gleichem Namen und gleicher Art
ersetzt die alte.
"""

import logging
from pathlib import Path
from typing import Protocol

from mapcaster.domain.token import TokenKind
from mapcaster.domain.token_template import BUILTIN_TEMPLATES, TokenTemplate

logger = logging.getLogger(__name__)

# Mehr eigene Vorlagen sind unübersichtlich und deuten auf eine kaputte Datei.
MAX_CUSTOM_TEMPLATES = 200


class TemplateError(Exception):
    """Vorlagen ließen sich nicht lesen oder speichern. Meldung für den Nutzer."""


class TemplateRepository(Protocol):
    """Speicherort der eigenen Vorlagen."""

    def load(self) -> tuple[TokenTemplate, ...]:
        """Lädt die eigenen Vorlagen (leer, wenn es noch keine gibt).

        Raises:
            TemplateError: Datei kaputt oder nicht lesbar.
        """
        ...

    def save(self, templates: tuple[TokenTemplate, ...]) -> None:
        """Speichert die eigenen Vorlagen.

        Raises:
            TemplateError: Datei nicht schreibbar.
        """
        ...

    def back_up_broken_file(self) -> Path | None:
        """Legt eine unlesbare Datei zur Seite, damit Speichern sie nicht überschreibt.

        Returns:
            Pfad der Sicherung oder ``None``, wenn es keine Datei gab.

        Raises:
            OSError: Wenn das Umbenennen scheitert.
        """
        ...


class TemplateLibrary:
    """Eingebaute und eigene Vorlagen."""

    def __init__(self, repository: TemplateRepository | None = None) -> None:
        """Lädt die eigenen Vorlagen. Ist die Datei kaputt, gibt es vorerst keine.

        Args:
            repository: Speicherort; ``None`` = eigene Vorlagen nur im Speicher.
        """
        self._repository = repository
        self._custom: list[TokenTemplate] = []
        # Gesperrt, solange eine unlesbare Datei nicht gesichert werden konnte.
        self._save_blocked = False
        self._unreadable = False
        if repository is not None:
            try:
                self._custom = list(repository.load())
            except TemplateError:
                logger.exception("Eigene Vorlagen nicht lesbar, starte ohne.")
                self._unreadable = True
                self._back_up(repository)

    @property
    def unreadable(self) -> bool:
        """Ob die eigenen Vorlagen beim Start nicht zu lesen waren."""
        return self._unreadable

    def templates(self, kind: TokenKind) -> tuple[TokenTemplate, ...]:
        """Alle Vorlagen einer Art: eingebaute zuerst, dann eigene."""
        return tuple(t for t in (*BUILTIN_TEMPLATES, *self._custom) if t.kind is kind)

    @property
    def custom(self) -> tuple[TokenTemplate, ...]:
        """Nur die eigenen Vorlagen."""
        return tuple(self._custom)

    def save_custom(self, template: TokenTemplate) -> TokenTemplate:
        """Legt eine eigene Vorlage an oder ersetzt die gleichnamige derselben Art.

        Raises:
            TemplateError: Zu viele Vorlagen oder Speichern fehlgeschlagen.
                Dann bleibt der alte Stand.
        """
        own = TokenTemplate(
            template.name.strip(),
            template.kind,
            template.size,
            template.color,
            template.notes,
            template.hidden,
            builtin=False,
            sight=template.sight,
            light=template.light,
        )
        updated = [t for t in self._custom if (t.name, t.kind) != (own.name, own.kind)]
        if len(updated) >= MAX_CUSTOM_TEMPLATES:
            msg = f"Mehr als {MAX_CUSTOM_TEMPLATES} eigene Vorlagen gehen nicht."
            raise TemplateError(msg)
        updated.append(own)
        self._store(updated)
        logger.info("Eigene Vorlage gespeichert: %s (%s)", own.name, own.kind.label)
        return own

    def remove_custom(self, template: TokenTemplate) -> bool:
        """Löscht eine eigene Vorlage. Eingebaute bleiben.

        Returns:
            ``True``, wenn etwas gelöscht wurde.

        Raises:
            TemplateError: Speichern fehlgeschlagen. Dann bleibt der alte Stand.
        """
        updated = [t for t in self._custom if (t.name, t.kind) != (template.name, template.kind)]
        if len(updated) == len(self._custom):
            return False
        self._store(updated)
        return True

    def _back_up(self, repository: TemplateRepository) -> None:
        try:
            backup = repository.back_up_broken_file()
        except OSError:
            logger.exception("Unlesbare Vorlagen konnten nicht gesichert werden.")
            self._save_blocked = True
        else:
            logger.warning("Unlesbare Vorlagen gesichert als %s", backup)

    def _store(self, updated: list[TokenTemplate]) -> None:
        if self._save_blocked:
            msg = (
                "Die vorhandene Vorlagendatei ist nicht lesbar und ließ sich nicht sichern. "
                "Damit nichts verloren geht, wird sie nicht überschrieben."
            )
            raise TemplateError(msg)
        if self._repository is not None:
            self._repository.save(tuple(updated))
        self._custom = updated
