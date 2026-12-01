"""Tests für die Vorbereitung des Store-Pakets (packaging/msix_package.py)."""

import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
NS = {
    "m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
    "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
    "uap10": "http://schemas.microsoft.com/appx/manifest/uap/windows10/10",
    "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities",
}


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "msix_package", ROOT / "packaging" / "msix_package.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


msix = _load()
IDENTITY = {
    "name": "12345Joshua.MapCaster",
    "publisher": "CN=ABCDEF01-2345-6789-ABCD-EF0123456789",
    "publisher_display_name": "Joshua & Co",
}


@pytest.mark.parametrize(("version", "expected"), [("0.5.0", "0.5.0.0"), ("12.3.45", "12.3.45.0")])
def test_msix_version(version: str, expected: str) -> None:
    assert msix.msix_version(version) == expected


@pytest.mark.parametrize("version", ["0.5", "0.5.0.dev0", "v0.5.0", "0.5.0.1"])
def test_msix_version_rejects_other_forms(version: str) -> None:
    with pytest.raises(ValueError, match="passt nicht"):
        msix.msix_version(version)


def _manifest(tmp_path: Path, identity: dict[str, str] = IDENTITY) -> ET.Element:
    template = (ROOT / "packaging" / "msix" / "AppxManifest.template.xml").read_text("utf-8")
    text = msix.render_manifest(template, identity, "0.5.0")
    path = tmp_path / "AppxManifest.xml"
    path.write_text(text, encoding="utf-8")
    return ET.parse(path).getroot()


def test_manifest_has_identity_version_and_full_trust(tmp_path: Path) -> None:
    root = _manifest(tmp_path)

    ident = root.find("m:Identity", NS)
    assert ident is not None
    assert ident.get("Name") == IDENTITY["name"]
    assert ident.get("Publisher") == IDENTITY["publisher"]
    assert ident.get("Version") == "0.5.0.0"
    # "&" muss im XML maskiert sein, sonst wäre das Manifest kaputt.
    assert root.findtext("m:Properties/m:PublisherDisplayName", namespaces=NS) == "Joshua & Co"
    caps = root.findall("m:Capabilities/rescap:Capability", NS)
    assert [c.get("Name") for c in caps] == ["runFullTrust"]
    app = root.find("m:Applications/m:Application", NS)
    assert app is not None
    assert app.get("Executable") == "MapCaster.exe"
    assert app.get(f"{{{NS['uap10']}}}RuntimeBehavior") == "packagedClassicApp"


def test_manifest_logos_exist(tmp_path: Path) -> None:
    root = _manifest(tmp_path)
    visual = root.find("m:Applications/m:Application/uap:VisualElements", NS)
    assert visual is not None
    logos = [
        root.findtext("m:Properties/m:Logo", namespaces=NS),
        visual.get("Square150x150Logo"),
        visual.get("Square44x44Logo"),
    ]
    for logo in logos:
        assert logo is not None
        assert (ROOT / "packaging" / "msix" / logo.replace("\\", "/")).is_file(), logo


def _identity_file(tmp_path: Path, **changes: object) -> Path:
    path = tmp_path / "store-identity.json"
    path.write_text(json.dumps({**IDENTITY, **changes}), encoding="utf-8")
    return path


def test_load_identity_accepts_valid_file(tmp_path: Path) -> None:
    assert msix.load_identity(_identity_file(tmp_path)) == IDENTITY


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"name": ""}, "fehlt"),
        ({"publisher": 5}, "fehlt"),
        ({"name": "ab"}, "ungültig"),
        ({"name": "Map Caster"}, "ungültig"),
        ({"publisher": "Joshua"}, "CN="),
    ],
)
def test_load_identity_rejects_bad_values(
    tmp_path: Path, changes: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        msix.load_identity(_identity_file(tmp_path, **changes))


def test_committed_identity_file_is_valid() -> None:
    msix.load_identity(ROOT / "packaging" / "msix" / "store-identity.json")


def test_prepare_writes_manifest_and_assets(tmp_path: Path) -> None:
    manifest = msix.prepare(tmp_path)

    assert manifest == tmp_path / "AppxManifest.xml"
    assert ET.parse(manifest).getroot().tag == f"{{{NS['m']}}}Package"
    assert (tmp_path / "Assets" / "Square44x44Logo.png").is_file()


def test_main_usage_and_success(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert msix.main([]) == 2
    assert msix.main([str(tmp_path)]) == 0
    assert "Manifest geschrieben" in capsys.readouterr().out
