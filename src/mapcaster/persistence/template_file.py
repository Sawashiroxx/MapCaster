"""Eigene Vorlagen (Monster, Fallen, Rätsel) als Datei ``vorlagen.json``."""

import json
import logging
from pathlib import Path
from typing import Any

from mapcaster.application.template_library import MAX_CUSTOM_TEMPLATES, TemplateError
from mapcaster.domain.token import TokenIcon, TokenKind
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.persistence.atomic_file import write_text_atomic

logger = logging.getLogger(__name__)

FORMAT_NAME = "mapcaster-vorlagen"
FORMAT_VERSION = 1
# Endung für die Sicherung einer unlesbaren Datei.
BROKEN_SUFFIX = ".kaputt"


class JsonTemplateRepository:
    """Liest und schreibt die eigenen Vorlagen als JSON (UTF-8)."""

    def __init__(self, path: Path) -> None:
        """Merkt sich den Pfad; die Datei entsteht beim ersten Speichern."""
        self.path = path

    def load(self) -> tuple[TokenTemplate, ...]:
        """Lädt die eigenen Vorlagen; fehlt die Datei, gibt es keine.

        Raises:
            TemplateError: Datei kaputt, falsches Format oder ungültige Werte.
        """
        if not self.path.is_file():
            return ()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return _from_dict(data)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
            msg = f"'{self.path.name}' lässt sich nicht lesen: {error}"
            raise TemplateError(msg) from error
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            msg = f"'{self.path.name}' enthält ungültige Vorlagen ({error})."
            raise TemplateError(msg) from error

    def save(self, templates: tuple[TokenTemplate, ...]) -> None:
        """Speichert über eine Zwischendatei, damit ein Absturz die alte heil lässt.

        Raises:
            TemplateError: Wenn nicht geschrieben werden kann.
        """
        data = {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "templates": [
                {
                    "name": t.name,
                    "kind": t.kind.value,
                    "size": t.size,
                    "color": t.color,
                    "notes": t.notes,
                    "hidden": t.hidden,
                    "sight": t.sight,
                    "light": t.light,
                    **({"icon": t.icon.value} if t.icon else {}),
                    **({"hp_max": t.hp_max} if t.hp_max else {}),
                    **({"dc": t.dc} if t.dc else {}),
                    **({"perception": t.perception} if t.perception else {}),
                    **({"length": t.length} if t.length else {}),
                }
                for t in templates
            ],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_text_atomic(self.path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        except OSError as error:
            msg = f"Vorlagen konnten nicht gespeichert werden: {error}"
            raise TemplateError(msg) from error
        logger.info("%d eigene Vorlagen gespeichert: %s", len(templates), self.path)

    def back_up_broken_file(self) -> Path | None:
        """Benennt eine unlesbare Datei in ``<name>.kaputt`` um (bzw. ``.kaputt2`` usw.).

        Ältere Sicherungen bleiben erhalten.

        Returns:
            Pfad der Sicherung oder ``None``, wenn es keine Datei gab.

        Raises:
            OSError: Wenn das Umbenennen scheitert.
        """
        if not self.path.exists():
            return None
        backup = self.path.with_name(self.path.name + BROKEN_SUFFIX)
        number = 2
        while backup.exists():
            backup = self.path.with_name(f"{self.path.name}{BROKEN_SUFFIX}{number}")
            number += 1
        self.path.rename(backup)
        return backup


def _typed[T](value: object, kind: type[T], what: str) -> T:
    # bool ist auch int: Zahlen dürfen keine Wahrheitswerte sein.
    if isinstance(value, bool) and kind is not bool:
        msg = f"{what} hat den falschen Typ: {value!r}"
        raise TypeError(msg)
    if kind is float and isinstance(value, int):
        return float(value)  # type: ignore[return-value]
    if not isinstance(value, kind):
        msg = f"{what} hat den falschen Typ: {value!r}"
        raise TypeError(msg)
    return value


def _from_dict(data: Any) -> tuple[TokenTemplate, ...]:
    if not isinstance(data, dict) or data.get("format") != FORMAT_NAME:
        msg = "Kein MapCaster-Vorlagenformat."
        raise ValueError(msg)
    if data.get("version") != FORMAT_VERSION:
        msg = f"Vorlagen-Version {data.get('version')!r} wird nicht unterstützt."
        raise ValueError(msg)
    items = _typed(data["templates"], list, "Vorlagen")
    if len(items) > MAX_CUSTOM_TEMPLATES:
        msg = f"Mehr als {MAX_CUSTOM_TEMPLATES} Vorlagen."
        raise ValueError(msg)
    return tuple(
        TokenTemplate(
            name=_typed(item["name"], str, "Name"),
            kind=TokenKind(_typed(item["kind"], str, "Art")),
            size=_typed(item["size"], float, "Größe"),
            color=_typed(item["color"], str, "Farbe"),
            notes=_typed(item["notes"], str, "Notizen"),
            hidden=_typed(item["hidden"], bool, "Versteckt"),
            # Seit 0.13.0; ältere Vorlagen haben keine Sichtweite.
            sight=_typed(item.get("sight", 0), int, "Sichtweite"),
            # Seit 0.16.0.
            light=_typed(item.get("light", 0), int, "Leuchtweite"),
            # Seit 0.19.5; Unbekanntes fällt weg.
            icon=_icon(item.get("icon", "")),
            hp_max=_typed(item.get("hp_max", 0), int, "Trefferpunkte"),
            # Seit 0.21.0.
            dc=_typed(item.get("dc", 0), int, "SG"),
            perception=_typed(item.get("perception", 0), int, "Passive Wahrnehmung"),
            length=_typed(item.get("length", 0.0), float, "Länge"),
        )
        for item in items
    )


def _icon(value: object) -> TokenIcon:
    try:
        return TokenIcon(value)  # type: ignore[arg-type]
    except ValueError:
        return TokenIcon.NONE
