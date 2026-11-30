"""Architektur-Tests: Die Schichtenregeln aus docs/architecture.md werden erzwungen.

Statt sich auf Disziplin zu verlassen, liest dieser Test alle Imports per
``ast`` aus und schlägt fehl, sobald eine Schicht etwas importiert, das sie
nicht darf.
"""

import ast
from pathlib import Path

import pytest

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "src" / "mapcaster"

# Schicht -> verbotene Import-Präfixe (siehe Tabelle in docs/architecture.md)
FORBIDDEN: dict[str, tuple[str, ...]] = {
    "domain": (
        "PySide6",
        "platformdirs",
        "mapcaster.application",
        "mapcaster.persistence",
        "mapcaster.ui",
        "mapcaster.app",
    ),
    "application": ("PySide6", "mapcaster.persistence", "mapcaster.ui", "mapcaster.app"),
    "persistence": ("PySide6", "mapcaster.ui", "mapcaster.app"),
    "ui": ("mapcaster.persistence", "mapcaster.app"),
}


def _imported_modules(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.add(node.module)
    return modules


def _is_forbidden(module: str, prefixes: tuple[str, ...]) -> bool:
    return any(module == prefix or module.startswith(prefix + ".") for prefix in prefixes)


@pytest.mark.parametrize("layer", sorted(FORBIDDEN))
def test_layer_respects_import_rules(layer: str) -> None:
    files = sorted((PACKAGE_DIR / layer).rglob("*.py"))
    assert files, f"Schicht '{layer}' hat keine Dateien"

    violations = [
        f"{file.relative_to(PACKAGE_DIR)} importiert {module}"
        for file in files
        for module in sorted(_imported_modules(file))
        if _is_forbidden(module, FORBIDDEN[layer])
    ]

    assert violations == []


def test_no_print_calls_in_source() -> None:
    # Regel aus CONTRIBUTING.md: logging statt print().
    offenders = [
        f"{file.relative_to(PACKAGE_DIR)}:{node.lineno}"
        for file in sorted(PACKAGE_DIR.rglob("*.py"))
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]

    assert offenders == []
