"""Tests für Token-Arten und Vorlagen."""

import pytest

from mapcaster.domain.token import MAX_NOTES_LENGTH, Token, TokenIcon, TokenKind
from mapcaster.domain.token_template import BUILTIN_TEMPLATES, TokenTemplate


def test_kinds_have_labels_and_defaults() -> None:
    assert [kind.label for kind in TokenKind] == ["Figur", "Monster", "Falle", "Rätsel"]
    assert TokenKind.TRAP.hidden_by_default
    assert TokenKind.PUZZLE.hidden_by_default
    assert not TokenKind.MONSTER.hidden_by_default


def test_token_rejects_bad_kind_and_long_notes() -> None:
    with pytest.raises(ValueError, match="Art"):
        Token(1, "X", 0, 0, kind="drache")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Notizen"):
        Token(1, "X", 0, 0, notes="x" * (MAX_NOTES_LENGTH + 1))


def test_every_kind_has_builtin_templates_and_they_are_valid() -> None:
    for kind in TokenKind:
        assert any(t.kind is kind for t in BUILTIN_TEMPLATES)
    assert all(t.builtin for t in BUILTIN_TEMPLATES)
    traps = [t for t in BUILTIN_TEMPLATES if t.kind is TokenKind.TRAP]
    assert all(t.hidden and t.notes for t in traps)


def test_template_validates_like_a_token() -> None:
    with pytest.raises(ValueError, match="Name"):
        TokenTemplate("", TokenKind.MONSTER)
    with pytest.raises(ValueError, match="Farbe"):
        TokenTemplate("Ork", TokenKind.MONSTER, color="rot")


def test_to_token_copies_everything_and_trims_name() -> None:
    template = TokenTemplate(" Oger 1 ", TokenKind.MONSTER, 2.0, "#c0392b", "Stark", hidden=True)

    token = template.to_token(7, 100, 200)

    assert token == Token(7, "Oger 1", 100, 200, 2.0, "#c0392b", True, TokenKind.MONSTER, "Stark")


def test_puzzle_names_do_not_clash_with_the_wall_tool() -> None:
    # "Geheimtür" ist das Werkzeug auf der Fläche Wände (S), keine Vorlage.
    names = {t.name for t in BUILTIN_TEMPLATES}
    assert "Geheimtür" not in names
    assert "Geheimer Mechanismus" in names


def test_every_trap_and_puzzle_brings_its_own_icon() -> None:
    marks = [t for t in BUILTIN_TEMPLATES if t.kind in {TokenKind.TRAP, TokenKind.PUZZLE}]
    icons = [t.icon for t in marks]
    assert TokenIcon.NONE not in icons
    assert len(set(icons)) == len(icons)
    assert all(t.to_token(1, 0, 0).icon is t.icon for t in marks)
    assert all(t.icon is TokenIcon.NONE for t in BUILTIN_TEMPLATES if t not in marks)


def test_token_rejects_unknown_icon() -> None:
    with pytest.raises(ValueError, match="Bild"):
        Token(1, "Falle", 0, 0, icon="grube")  # type: ignore[arg-type]
    assert TokenIcon.PIT.label == "Grube"
