"""Bereitet den Ordner für das Store-Paket (MSIX) vor.

Aufruf (macht packaging/build-msix.ps1):

    python packaging/msix_package.py <Paketordner>

Schreibt ``AppxManifest.xml`` (aus der Vorlage, store-identity.json und der
Version aus pyproject.toml) und kopiert die Store-Logos in den Ordner. Das
eigentliche Packen macht danach ``makeappx`` aus dem Windows SDK.
"""

import json
import re
import shutil
import sys
import tomllib
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parents[1]
MSIX_DIR = ROOT / "packaging" / "msix"
IDENTITY_KEYS = ("name", "publisher", "publisher_display_name")
# Paketname laut Manifest-Schema: 3 bis 50 Zeichen aus Buchstaben, Ziffern, Punkt, Minus.
_NAME = re.compile(r"[A-Za-z0-9.\-]{3,50}")
_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def msix_version(version: str) -> str:
    """Macht aus ``0.5.0`` die vierteilige Paketversion ``0.5.0.0``.

    Der Store verlangt, dass der vierte Teil 0 ist.

    Raises:
        ValueError: Keine Version der Form ``a.b.c`` (z. B. ``0.5.0.dev0``).
    """
    match = _VERSION.fullmatch(version)
    if match is None:
        msg = f"Version '{version}' passt nicht ins Paket (erwartet a.b.c)."
        raise ValueError(msg)
    return f"{version}.0"


def load_identity(path: Path) -> dict[str, str]:
    """Liest Name und Herausgeber aus store-identity.json und prüft sie.

    Raises:
        ValueError: Wert fehlt oder Name ist ungültig.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    identity: dict[str, str] = {}
    for key in IDENTITY_KEYS:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            msg = f"'{key}' fehlt in {path.name}."
            raise ValueError(msg)
        identity[key] = value
    if _NAME.fullmatch(identity["name"]) is None:
        msg = f"Paketname '{identity['name']}' ist ungültig (3-50 Zeichen: A-Z, 0-9, Punkt, Minus)."
        raise ValueError(msg)
    if not identity["publisher"].startswith("CN="):
        msg = "publisher muss mit 'CN=' beginnen (steht so in Partner Center)."
        raise ValueError(msg)
    return identity


def render_manifest(template: str, identity: dict[str, str], version: str) -> str:
    """Setzt Identität und Version in die Vorlage ein (XML-sicher)."""
    values = {**identity, "version": msix_version(version)}
    # quoteattr liefert den Wert samt Anführungszeichen; die stehen schon in der Vorlage.
    escaped = {key: quoteattr(value)[1:-1] for key, value in values.items()}
    return template.format(**escaped)


def project_version(pyproject: Path) -> str:
    """Version aus pyproject.toml."""
    with pyproject.open("rb") as file:
        return str(tomllib.load(file)["project"]["version"])


def prepare(layout: Path) -> Path:
    """Schreibt Manifest und Logos in den Paketordner.

    Returns:
        Pfad des geschriebenen Manifests.
    """
    template = (MSIX_DIR / "AppxManifest.template.xml").read_text(encoding="utf-8")
    identity = load_identity(MSIX_DIR / "store-identity.json")
    manifest = layout / "AppxManifest.xml"
    manifest.write_text(
        render_manifest(template, identity, project_version(ROOT / "pyproject.toml")),
        encoding="utf-8",
    )
    shutil.copytree(MSIX_DIR / "Assets", layout / "Assets", dirs_exist_ok=True)
    return manifest


def main(argv: list[str]) -> int:
    """Kommandozeile: ein Argument, der Paketordner."""
    if len(argv) != 1:
        sys.stderr.write("Aufruf: python packaging/msix_package.py <Paketordner>\n")
        return 2
    manifest = prepare(Path(argv[0]))
    sys.stdout.write(f"Manifest geschrieben: {manifest}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
