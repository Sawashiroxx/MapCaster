"""Tests für Versionsnummern."""

import pytest

from mapcaster.domain.version import Version


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0.1.0", Version(0, 1, 0)), ("v1.2.3", Version(1, 2, 3)), (" 10.0.7 ", Version(10, 0, 7))],
)
def test_parse(text: str, expected: Version) -> None:
    assert Version.parse(text) == expected


@pytest.mark.parametrize("text", ["0.1", "0.1.0.dev0", "1.2.3-beta", "x.1.0", "", "v", "1..2"])
def test_parse_rejects_invalid(text: str) -> None:
    with pytest.raises(ValueError, match=r"MAJOR\.MINOR\.PATCH"):
        Version.parse(text)


def test_compares_numerically_not_alphabetically() -> None:
    assert Version.parse("0.10.0") > Version.parse("0.9.0")
    assert Version.parse("1.0.0") > Version.parse("0.99.99")
    assert Version.parse("0.1.1") > Version.parse("0.1.0")
    assert Version.parse("0.1.0") == Version.parse("v0.1.0")


def test_str_without_prefix() -> None:
    assert str(Version.parse("v2.0.1")) == "2.0.1"
