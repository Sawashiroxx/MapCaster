"""Tests für die Release-Hilfsskripte unter packaging/."""

import importlib.util
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]

SAMPLE = """# Changelog

## [Unreleased]

## [0.2.0] - 2026-12-10

### Hinzugefügt

- Fog of War

## [0.1.0] - 2026-11-30

Erste Version.

- Karte öffnen

[Unreleased]: https://example.org/compare/v0.2.0...HEAD
[0.2.0]: https://example.org/v0.2.0
"""


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "changelog_section", ROOT / "packaging" / "changelog_section.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


script = _load_script()


def test_extracts_middle_section() -> None:
    assert script.extract_section(SAMPLE, "0.2.0") == "### Hinzugefügt\n\n- Fog of War"


def test_extracts_last_section_without_link_list() -> None:
    assert script.extract_section(SAMPLE, "0.1.0") == "Erste Version.\n\n- Karte öffnen"


def test_unknown_version_fails() -> None:
    with pytest.raises(LookupError, match="Kein Abschnitt"):
        script.extract_section(SAMPLE, "9.9.9")


def test_empty_section_fails() -> None:
    with pytest.raises(LookupError, match="leer"):
        script.extract_section(SAMPLE, "Unreleased")


def test_version_prefix_is_not_confused() -> None:
    # "0.1" darf nicht den Abschnitt "0.1.0" treffen.
    with pytest.raises(LookupError):
        script.extract_section(SAMPLE, "0.1")


def test_arch_package_has_the_current_version() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    lines = (ROOT / "packaging" / "arch" / "PKGBUILD").read_text(encoding="utf-8").splitlines()

    assert f"pkgver={version}" in lines


@pytest.mark.parametrize("name", ["build-linux.sh", "arch/build-in-container.sh"])
def test_shell_scripts_stop_on_errors(name: str) -> None:
    assert "set -euo pipefail" in (ROOT / "packaging" / name).read_text(encoding="utf-8")


def test_real_changelog_has_section_for_current_version() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]

    assert script.extract_section((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version)


def test_main_writes_utf8_file(tmp_path: Path) -> None:
    notes = tmp_path / "notes.md"

    assert script.main(["0.1.0", str(notes)]) == 0

    text = notes.read_text(encoding="utf-8")
    # Sonderzeichen, an denen die Windows-Konsole gescheitert ist, kommen heil an.
    assert "→" in text
    assert "Karte öffnen" in text


def test_main_error_codes(tmp_path: Path) -> None:
    assert script.main([]) == 2
    assert script.main(["0.1.0"]) == 2
    assert script.main(["9.9.9", str(tmp_path / "x.md")]) == 1
    assert not (tmp_path / "x.md").exists()
