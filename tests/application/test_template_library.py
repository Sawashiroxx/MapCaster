"""Tests für Vorlagen (eingebaut und eigene)."""

from pathlib import Path

import pytest

from mapcaster.application.template_library import (
    MAX_CUSTOM_TEMPLATES,
    TemplateError,
    TemplateLibrary,
)
from mapcaster.domain.token import TokenKind
from mapcaster.domain.token_template import TokenTemplate


class MemoryRepository:
    def __init__(self, stored: tuple[TokenTemplate, ...] = (), *, broken: bool = False) -> None:
        self.stored = stored
        self.broken = broken
        self.fail_save = False
        self.fail_backup = False
        self.backups = 0

    def load(self) -> tuple[TokenTemplate, ...]:
        if self.broken:
            raise TemplateError("kaputt")
        return self.stored

    def save(self, templates: tuple[TokenTemplate, ...]) -> None:
        if self.fail_save:
            raise TemplateError("Platte voll")
        self.stored = templates

    def back_up_broken_file(self) -> Path | None:
        if self.fail_backup:
            raise OSError("gesperrt")
        self.backups += 1
        return Path("vorlagen.json.kaputt")


def test_broken_file_is_backed_up_before_saving() -> None:
    repository = MemoryRepository(broken=True)
    library = TemplateLibrary(repository)

    library.save_custom(BEHOLDER)

    assert repository.backups == 1
    assert repository.stored == (BEHOLDER,)


def test_no_saving_when_backup_fails() -> None:
    repository = MemoryRepository((BEHOLDER,), broken=True)
    repository.fail_backup = True
    library = TemplateLibrary(repository)

    with pytest.raises(TemplateError, match="nicht überschrieben"):
        library.save_custom(TokenTemplate("Neu", TokenKind.MONSTER))

    assert repository.stored == (BEHOLDER,)
    assert library.custom == ()


BEHOLDER = TokenTemplate("Augenwesen 1", TokenKind.MONSTER, 2.0, "#8e44ad", "Antimagie-Kegel")


def test_templates_per_kind_builtin_first_then_custom() -> None:
    library = TemplateLibrary(MemoryRepository((BEHOLDER,)))

    monsters = library.templates(TokenKind.MONSTER)

    assert monsters[-1] == BEHOLDER
    assert all(t.builtin for t in monsters[:-1])
    assert BEHOLDER not in library.templates(TokenKind.TRAP)


def test_save_custom_replaces_same_name_and_kind() -> None:
    repository = MemoryRepository()
    library = TemplateLibrary(repository)

    library.save_custom(BEHOLDER)
    changed = library.save_custom(
        TokenTemplate(" Augenwesen 1 ", TokenKind.MONSTER, 3.0, "#8e44ad", builtin=True)
    )

    assert library.custom == (changed,)
    assert changed.size == 3.0
    assert not changed.builtin  # eigene Vorlagen sind nie eingebaut
    assert repository.stored == (changed,)


def test_remove_custom() -> None:
    repository = MemoryRepository((BEHOLDER,))
    library = TemplateLibrary(repository)

    assert library.remove_custom(BEHOLDER)
    assert not library.remove_custom(BEHOLDER)
    assert repository.stored == ()


def test_save_error_keeps_old_state() -> None:
    repository = MemoryRepository()
    library = TemplateLibrary(repository)
    repository.fail_save = True

    with pytest.raises(TemplateError, match="Platte voll"):
        library.save_custom(BEHOLDER)

    assert library.custom == ()


def test_limit_of_custom_templates() -> None:
    stored = tuple(
        TokenTemplate(f"Monster {n}", TokenKind.MONSTER) for n in range(MAX_CUSTOM_TEMPLATES)
    )
    library = TemplateLibrary(MemoryRepository(stored))

    with pytest.raises(TemplateError, match=str(MAX_CUSTOM_TEMPLATES)):
        library.save_custom(BEHOLDER)


def test_broken_file_starts_without_custom_templates() -> None:
    library = TemplateLibrary(MemoryRepository(broken=True))

    assert library.custom == ()


def test_without_repository_templates_live_in_memory() -> None:
    library = TemplateLibrary()

    library.save_custom(BEHOLDER)

    assert library.custom == (BEHOLDER,)
